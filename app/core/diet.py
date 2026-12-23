"""Diet and allergen rules.

Every path that can put food in front of a user asks `why_blocked`: menu, search, cart,
preview and order. There is no second copy of these rules.
"""

from typing import NamedTuple, Protocol

DIETS = ("veg", "jain", "eggetarian", "nonveg")
ALLERGENS = ("dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish")

# Everyday words for each allergen, English and Hinglish. "nuts" is ambiguous, so it means both
# kinds. Guessing one of them could hurt someone.
ALLERGEN_WORDS = {
    "dairy": ["dairy"],
    "milk": ["dairy"],
    "lactose": ["dairy"],
    "doodh": ["dairy"],
    "gluten": ["gluten"],
    "wheat": ["gluten"],
    "soy": ["soy"],
    "soya": ["soy"],
    "peanut": ["peanut"],
    "groundnut": ["peanut"],
    "moongfali": ["peanut"],
    "tree nut": ["tree_nut"],
    "cashew": ["tree_nut"],
    "almond": ["tree_nut"],
    "nut": ["peanut", "tree_nut"],
    "egg": ["egg"],
    "anda": ["egg"],
    "shellfish": ["shellfish"],
    "prawn": ["shellfish"],
    "shrimp": ["shellfish"],
    "crab": ["shellfish"],
}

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
    key = words.strip().lower().replace("_", " ").replace("-", " ")
    return ALLERGEN_WORDS.get(key) or ALLERGEN_WORDS.get(key.removesuffix("s"), [])


def dish_allergens(dish: DishFacts) -> set[str]:
    """The dish's tags, plus egg for egg dishes even when the tag is missing."""
    tags = set(dish.allergens)
    if dish.veg_type == "egg":
        tags.add("egg")
    return tags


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
        names = " and ".join(tag.replace("_", " ") for tag in unsafe)
        reason = f"contains {names}, which is on the user's allergy list"
        return Block("ALLERGEN_BLOCKED", reason)
    if not fits_diet(eater.diet, dish):
        return Block("DIET_BLOCKED", f"does not fit the user's {eater.diet} diet")
    return None
