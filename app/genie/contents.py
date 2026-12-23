"""Answers "are there nuts in it?" from the menu, so that it never rests on a model's word.

Only a message that asks this and says nothing else ends here. "Is it okay? I'm allergic to nuts"
also names a rule, which has to be kept for the rest of the chat.
"""

import re
from collections.abc import Iterator
from typing import NamedTuple

from app.core import diet, menus
from app.core.views import rupees
from app.core.wishes import JAIN_AVOIDS, is_unstated, tokens, usual_spelling
from app.genie import listen
from app.genie.speak import listed, nobody_can_tell
from app.genie.turn import Turn
from app.models import Dish

# The words that such a question is made of. Any other word could be part of a rule.
_ASKING = frozenset(
    "is are does do has have got there it this that they them these those any some all contain "
    "contains containing made with without in of free from for the a an or and dish dishes food "
    "what whats which how many much s pure friendly good ok okay kya hai hain me mein isme ismein "
    "usme usmein iss ye yeh".split()
)
_EVERYTHING = {"allergen", "ingredient", "inside", "safe"}
_DIETS = {
    "veg": "veg",
    "vegetarian": "veg",
    "nonveg": "veg",
    "jain": "jain",
    "eggetarian": "eggetarian",
}
_FITS = {"veg": "vegetarian", "jain": "marked Jain-friendly", "eggetarian": "okay for eggetarians"}
_ONE_WORD = (
    (r"\btree[ -]nut", "treenut"),
    (r"\bnon[ -]veg", "nonveg"),
    (r"\beggless\b", "egg"),
    (r"\bvegan\b", "veg dairy egg"),
)
# "Is there any peanut chikki?" and "do peanut chikki" (two of them) ask for the dish itself.
_ABOUT_A_NAMED_DISH = re.compile(
    r"^\W*(?:(?:is|are|does|has)\b(?! there\b)|(?:is there|are there|any|kya)\b.*\b(?:in|mein?)\b)"
)


class Question(NamedTuple):
    allergens: list[str] = []  # in their words: "milk", "nuts"
    diets: list[str] = []
    vegetables: list[str] = []  # that Jains avoid
    unstated: list[str] = []  # such as "halal"
    everything: bool = False
    names: set[str] = set()  # words from the name of the dish they mean


def read(text: str, names: set[str]) -> Question | None:
    """None if it says more, or asks for something else. `names` are words of dish names."""
    text = text.lower()
    for words, one in _ONE_WORD:
        text = re.sub(words, one, text)
    words = [w for w in re.findall(r"[^\W_]+", text) if w not in _ASKING]
    allergens = [w for w in words if diet.allergens_named(w)]
    unstated = [w for w in dict.fromkeys(words) if is_unstated(w)]
    rest = [usual_spelling(w) for w in words if w not in {*allergens, *unstated}]
    what_is_it = not words and re.match(r"\W*(?:what|kya)\b", text)
    asked = Question(
        allergens=[w.replace("treenut", "tree nut") for w in dict.fromkeys(allergens)],
        diets=list(dict.fromkeys(_DIETS[w] for w in rest if w in _DIETS)),
        vegetables=[w for w in dict.fromkeys(rest) if w in JAIN_AVOIDS],
        unstated=unstated,
        everything=bool(what_is_it or _EVERYTHING & {*rest}),
        names={w for w in rest if w in names},
    )
    known = {*_DIETS, *JAIN_AVOIDS, *_EVERYTHING, *names}
    if {*rest} - known or not any(asked[:-1]):
        return None
    about_a_dish = _ABOUT_A_NAMED_DISH.match(text) if asked.names else listen.asks_about_it(text)
    return asked if about_a_dish or {*rest} & {"allergen", "ingredient"} else None


async def tell(turn: Turn) -> bool:
    """About what Genie has just offered, or the cart, the dishes on the screen, or the order."""
    dishes, order = _in_question(turn, turn.cart["items"] or turn.memory.on_screen), None
    if not dishes and turn.just_ordered and read(turn.said, set()):
        order = await turn.tools.call("track_order")
        dishes = _in_question(turn, order["items"])
    asked = read(turn.said, {word for dish in dishes for word in tokens(dish.name)})
    if asked:
        dishes = [dish for dish in dishes if asked.names <= {*tokens(dish.name)}]
    if not (asked and dishes):
        return False
    avoided = sorted({*turn.user.allergens, *turn.memory.allergens})
    if "ingredient" in turn.said.lower():
        turn.say("The menus list allergens, but not all ingredients.")
    for answer in [
        *(_facts(dishes) if asked.everything else []),
        *_about_allergens(dishes, asked.allergens or (avoided if asked.everything else [])),
        *(answer for kind in asked.diets for answer in _about_a_diet(dishes, kind)),
        *_about_vegetables(dishes, asked.vegetables),
        *([nobody_can_tell(asked.unstated)] if asked.unstated else []),
    ]:
        turn.say(answer)
    if order and order["can_cancel"]:
        turn.say("You can still cancel the order.")
    await _back_to_the_question(turn)
    return True


async def tell_all(turn: Turn) -> bool:
    """For any other question about a dish, such as "is it spicy?": all that the menu says."""
    dishes = _in_question(turn, turn.cart["items"])
    for fact in _facts(dishes):
        turn.say(fact)
    await _back_to_the_question(turn)
    return bool(dishes)


def _in_question(turn: Turn, shown: list[dict]) -> list[Dish]:
    ids = turn.waiting.dishes if turn.waits_for("add") else [dish["dish_id"] for dish in shown]
    return [menus.current().dish[dish_id] for dish_id in ids]


async def _back_to_the_question(turn: Turn) -> None:
    """After the answer, a yes can still add the dish or order it."""
    if turn.waits_for("add"):
        turn.ask("Shall I add it?", ["Yes, add it", "No, something else"], turn.waiting)
    elif turn.cart["items"]:
        await turn.show_order()


def _facts(dishes: list[Dish]) -> Iterator[str]:
    for dish in dishes:
        kind = {"veg": "vegetarian", "egg": "with egg", "nonveg": "not vegetarian"}[dish.veg_type]
        inside = sorted(diet.dish_allergens(dish))
        yield (
            f"{dish.name}: {rupees(dish.price)}, {kind}, spice {dish.spice_level} of 5, "
            f"{f'contains {diet.in_words(inside)}' if inside else 'no listed allergens'}."
        )


def _about_allergens(dishes: list[Dish], words: list[str]) -> Iterator[str]:
    lacking: dict[str, list[str]] = {}
    for dish in dishes:
        inside = diet.dish_allergens(dish)
        if found := sorted(inside & {tag for word in words for tag in diet.allergens_named(word)}):
            yield f"{dish.name} contains {diet.in_words(found)}."
        absent = [w.replace("_", " ") for w in words if not inside & {*diet.allergens_named(w)}]
        if absent:
            lacking.setdefault(listed(absent, "or"), []).append(dish.name)
    for absent, names in lacking.items():
        yield f"The menu lists no {absent} in {listed(dict.fromkeys(names))}."


def _about_a_diet(dishes: list[Dish], kind: str) -> Iterator[str]:
    for word, fits in (("", True), ("not ", False)):
        if names := dict.fromkeys(d.name for d in dishes if diet.fits_diet(kind, d) == fits):
            yield f"{listed(names)} {'is' if len(names) == 1 else 'are'} {word}{_FITS[kind]}."


def _about_vegetables(dishes: list[Dish], words: list[str]) -> Iterator[str]:
    if not words:
        return
    food = listed((word.replace("aloo", "potato") for word in words), "or")
    if sure := dict.fromkeys(dish.name for dish in dishes if dish.jain_friendly):
        yield f"There is no {food} in {listed(sure)}, as the menu marks it Jain-friendly."
    if unsure := dict.fromkeys(dish.name for dish in dishes if not dish.jain_friendly):
        yield f"The menu doesn't say if there is {food} in {listed(unsure)}."
