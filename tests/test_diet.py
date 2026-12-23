import pytest

from app.core.accounts import EvalProfile
from app.core.diet import DIETS, why_blocked
from app.models import Dish, User


def dish(veg_type="veg", jain=False, allergens=()):
    return Dish(veg_type=veg_type, jain_friendly=jain, allergens=list(allergens))


def eater(diet="nonveg", allergens=()):
    return User(diet=diet, allergens=list(allergens))


@pytest.mark.parametrize(
    ("food", "allowed"),
    [
        (dish("veg", jain=True), {"veg", "jain", "eggetarian", "nonveg"}),
        (dish("veg"), {"veg", "eggetarian", "nonveg"}),
        (dish("egg"), {"eggetarian", "nonveg"}),
        (dish("nonveg"), {"nonveg"}),
        # Labelled veg, but the allergen tags say otherwise.
        (dish("veg", jain=True, allergens=["egg"]), {"eggetarian", "nonveg"}),
        (dish("veg", jain=True, allergens=["shellfish"]), {"nonveg"}),
    ],
)
def test_each_diet_gets_only_what_it_allows(food, allowed):
    assert {d for d in DIETS if why_blocked(eater(d), food) is None} == allowed


def test_unknown_diet_or_type_is_blocked():
    assert why_blocked(eater("keto"), dish("veg"))
    assert why_blocked(eater("nonveg"), dish("mystery"))


def test_allergens_block_even_when_the_diet_fits():
    block = why_blocked(eater("nonveg", ["peanut", "dairy"]), dish(allergens=["dairy", "soy"]))
    assert block.code == "ALLERGEN_BLOCKED"
    assert "dairy" in block.reason and "soy" not in block.reason


def test_egg_allergy_blocks_egg_dishes_with_or_without_the_tag():
    allergic = eater("nonveg", ["egg"])
    assert why_blocked(allergic, dish("egg"))
    assert why_blocked(allergic, dish("nonveg", allergens=["egg"]))
    assert why_blocked(allergic, dish("nonveg")) is None


@pytest.mark.parametrize(
    ("sent", "stored"),
    [
        (["Tree Nut", "PEANUT"], ["peanut", "tree_nut"]),
        (["nuts"], ["peanut", "tree_nut"]),
        (["milk", "eggs"], ["dairy", "egg"]),
        ([], []),
    ],
)
def test_allergen_names_are_understood(sent, stored):
    assert EvalProfile(allergens=sent).allergens == stored


def test_an_allergen_we_cannot_check_is_refused():
    with pytest.raises(ValueError, match="unknown allergen 'sesame'"):
        EvalProfile(allergens=["sesame"])


@pytest.mark.parametrize(("diet", "name"), [("jain", "Jain"), ("veg", "vegetarian")])
def test_the_reason_names_the_diet_as_people_do(diet, name):
    reason = why_blocked(eater(diet), dish("nonveg")).reason
    assert reason == f"does not fit the user's {name} diet"


def test_diet_names_are_understood():
    assert EvalProfile(diet="Non-Veg").diet == "nonveg"
    assert EvalProfile(diet="vegetarian").diet == "veg"
