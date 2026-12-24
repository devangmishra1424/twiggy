"""Diet and allergen rules.

Every path that can put food in front of a user asks `why_blocked`: menu, search, cart,
preview and order. There is no second copy of these rules.
"""

import re
from typing import NamedTuple, Protocol

DIETS = ("veg", "jain", "eggetarian", "nonveg")
ALLERGENS = ("dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish")

# Everyday words for each allergen in English, Hindi and the languages of our cities: Marathi,
# Kannada, Tamil and Telugu. "Nuts" is ambiguous, so it means both kinds. Guessing one of them could
# hurt someone.
_ALLERGEN_WORDS = {
    ("dairy",): "dairy milk lactose doodh dudh dahi curd yogurt yoghurt cheese cream ghee makhan "
    "casein whey paal paalu haalu thayir perugu mosaru neyyi tuppa",
    ("gluten",): "gluten wheat maida atta flour gehu gehun gahu semolina sooji suji barley rye "
    "seitan godhi godhumai godhuma",
    ("soy",): "soy soya soybean soyabean tofu edamame",
    ("peanut",): "peanut groundnut moongfali mungfali moongphali mungphali shengdana shengdane "
    "kadlekai kadalekai verkadalai verusenaga pallilu",
    ("tree_nut",): "treenut cashew kaju almond badam pista pistachio walnut akhrot hazelnut pecan "
    "macadamia godambi mundhiri jeedipappu",
    ("peanut", "tree_nut"): "nut",
    ("egg",): "egg anda ande motte muttai kodiguddu",
    # Seafood is fish, too. The menus have no tag for that, so wishes.py looks for the word.
    ("shellfish",): "shellfish seafood prawn shrimp crab lobster oyster clam mussel squid calamari "
    "scallop jhinga kekda khekda kolambi sigadi eral royyalu",
}
ALLERGEN_WORDS = {w: list(tags) for tags, words in _ALLERGEN_WORDS.items() for w in words.split()}

# Which veg_type values each diet accepts.
_ACCEPTS = {
    "veg": {"veg"},
    "jain": {"veg"},
    "eggetarian": {"veg", "egg"},
    "nonveg": {"veg", "egg", "nonveg"},
}
# A dish can be labelled veg and still list one of these. The stricter reading wins.
_NOT_VEG = {"egg", "shellfish"}
_NOT_EGGETARIAN = {"shellfish"}


class DishFacts(Protocol):
    veg_type: str
    jain_friendly: bool
    allergens: list[str]


class Eater(Protocol):
    diet: str
    allergens: list[str]


class Block(NamedTuple):
    code: str
    reason: str


def allergens_named(words: str) -> list[str]:
    """The tags for one everyday word: "Tree nuts" -> tree_nut. Empty if we don't know it."""
    key = re.sub(r"[\s_-]+", "", words.lower())
    return ALLERGEN_WORDS.get(key) or ALLERGEN_WORDS.get(key.removesuffix("s"), [])


def dish_allergens(dish: DishFacts) -> set[str]:
    """The dish's tags, plus egg for egg dishes even when the tag is missing."""
    tags = set(dish.allergens)
    if dish.veg_type == "egg":
        tags.add("egg")
    return tags


def in_words(tags: list[str]) -> str:
    """ "dairy, soy and tree nut" """
    names = [tag.replace("_", " ") for tag in tags]
    return " and ".join(filter(None, [", ".join(names[:-1]), names[-1]]))


# As in "your Jain diet". Someone who eats everything has none.
DIET_NAMES = {"veg": "vegetarian", "jain": "Jain", "eggetarian": "eggetarian"}


def strictness(diet: str) -> int:
    return ("nonveg", "eggetarian", "veg", "jain").index(diet)


def stricter(one: str, other: str) -> str:
    return max(one, other, key=strictness)


def fits_diet(diet: str, dish: DishFacts) -> bool:
    if dish.veg_type not in _ACCEPTS.get(diet, set()):  # an unknown diet accepts nothing
        return False
    tags = dish_allergens(dish)
    if diet in ("veg", "jain") and tags & _NOT_VEG:
        return False
    if diet == "eggetarian" and tags & _NOT_EGGETARIAN:
        return False
    return dish.jain_friendly if diet == "jain" else True


def why_blocked(eater: Eater, dish: DishFacts) -> Block | None:
    """None if this person can eat the dish, otherwise the reason they can't."""
    unsafe = sorted(dish_allergens(dish) & set(eater.allergens))
    if unsafe:
        reason = f"contains {in_words(unsafe)}, which is on the user's allergy list"
        return Block("ALLERGEN_BLOCKED", reason)
    if not fits_diet(eater.diet, dish):
        name = DIET_NAMES.get(eater.diet, eater.diet)
        return Block("DIET_BLOCKED", f"does not fit the user's {name} diet")
    return None
