"""Answers "are there nuts in it?" from the menu, so that it never rests on a model's word.

Only a message that asks this and says nothing else ends here. "Is it okay? I'm allergic to nuts"
also names a rule, which has to be kept for the rest of the chat.
"""

import re
from collections.abc import Callable, Iterable, Iterator
from typing import NamedTuple

from app.core import diet, menus
from app.core.views import rupees
from app.core.wishes import JAIN_AVOIDS, is_unstated, usual_spelling
from app.genie import listen, named, phrases
from app.genie.speak import listed, nobody_can_tell
from app.genie.turn import Turn, portions_in
from app.models import Dish

# The words that such a question is made of. Any other word could be part of a rule.
_ASKING = frozenset(
    "is are does do has have got there it this that they them these those any some all contain "
    "contains containing made with without in of free from for the a an or and dish dishes food "
    "was were did "
    "what whats which how many much s pure friendly good ok okay kya hai hain me mein isme ismein "
    "usme usmein iss ye yeh".split()
)
_FEW = 5  # names in one sentence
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
# "Is there any paneer dosa without egg?" is about dishes that are not there yet.
_ANOTHER = re.compile(r"\b(?:any|an?|some|there|another|other|more) #")


class Question(NamedTuple):
    allergens: list[str] = []  # in their words: "milk", "nuts"
    diets: list[str] = []
    vegetables: list[str] = []  # that Jains avoid
    unstated: list[str] = []  # such as "halal"
    everything: bool = False


def read(text: str) -> Question | None:
    """None if it says more, or asks for something else."""
    text = text.lower()
    for words, one in _ONE_WORD:
        text = re.sub(words, one, text)
    words = [w for w in re.findall(r"[^\W_]+", text) if w not in _ASKING]
    allergens = [w for w in words if diet.allergens_named(w)]
    unstated = [w for w in dict.fromkeys(words) if is_unstated(w)]
    rest = [usual_spelling(w) for w in words if w not in {*allergens, *unstated}]
    what_is_it = not words and re.match(r"\W*(?:whats?|kya)\b", text)
    asked = Question(
        allergens=[w.replace("treenut", "tree nut") for w in dict.fromkeys(allergens)],
        diets=list(dict.fromkeys(_DIETS[w] for w in rest if w in _DIETS)),
        vegetables=[w for w in dict.fromkeys(rest) if w in JAIN_AVOIDS],
        unstated=unstated,
        everything=bool(what_is_it or _EVERYTHING & {*rest}),
    )
    if {*rest} - {*_DIETS, *JAIN_AVOIDS, *_EVERYTHING} or not any(asked):
        return None
    about_a_dish = listen.asks_about_it(text) or {*rest} & {"allergen", "ingredient"}
    return asked if about_a_dish else None


async def tell(turn: Turn) -> bool:
    """About what Genie has just offered, or the cart, the dishes on the screen, or the order."""
    possible = ((read(said), dishes) for said, dishes in _in_question(turn))
    asked, dishes = next((found for found in possible if found[0]), (None, []))
    if asked is None:
        return False
    order = None
    if listen.LAST_ORDER.search(turn.said) or (turn.just_ordered and not dishes):
        order = await turn.tools.call("track_order")
        dishes = dishes_of(line["dish_id"] for line in order["items"])
    if not dishes:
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
    if order:
        turn.order_is(order)
        if order["can_cancel"]:
            turn.say("You can still cancel the order.")
    await back_to_the_question(turn, dishes)
    return True


async def tell_all(turn: Turn) -> bool:
    """For any other question about a dish, such as "is it spicy?": all that the menu says."""
    said, dishes = next(_in_question(turn))
    if listen.LAST_ORDER.search(turn.said) or (turn.just_ordered and not dishes):
        order = await turn.tools.call("track_order")
        turn.order_is(order)
        dishes = dishes_of(line["dish_id"] for line in order["items"])
    elif turn.waits_for("meal") and said == turn.said:  # each of their many dishes would be a lot
        for meal in turn.memory.plan.meals:
            turn.say(_about_a_meal(meal))
        turn.which_meal()
        return True
    for fact in _facts(dishes):
        turn.say(fact)
    await back_to_the_question(turn, dishes)
    return bool(dishes)


def tell_about(turn: Turn, lines: Iterable[dict]) -> None:
    """ "How much is the dal?": all that the menu says about a dish that they named."""
    for fact in _facts(dishes_of(line["dish_id"] for line in lines)):
        turn.say(fact)


def _in_question(turn: Turn) -> Iterator[tuple[str, list[Dish]]]:
    """The dishes that the question can be about, and the question with "it" for "the dal" or
    "the second one". The most likely ones first."""
    memory, cart = turn.memory, turn.cart["items"]
    if listen.LAST_ORDER.search(turn.said):
        yield listen.LAST_ORDER.sub("it", turn.said), []
        return
    meals = [list(portions_in(meal)) for meal in memory.plan.meals] if turn.planning else []
    place, said = phrases.which_one(turn.said)
    if meals and place and place <= len(meals):
        yield said, dishes_of(meals[place - 1 if place > 0 else -1])
        return
    in_view = [memory.on_screen, cart]
    if len(cart) > 1 and turn.waits_for("order"):  # the order is what they saw last
        in_view.reverse()
    for dishes in in_view:
        for question, lines, *_ in named.readings(turn.said, dishes):
            if not _ANOTHER.search(question):
                yield question.replace("#", "it"), dishes_of(line["dish_id"] for line in lines)
    if turn.waits_for("add"):
        yield turn.said, dishes_of(turn.waiting.dishes)
    elif cart and not turn.waits_for("card", "meal"):
        yield turn.said, dishes_of(line["dish_id"] for line in cart)
    else:
        yield turn.said, dishes_of(dish["dish_id"] for dish in memory.in_view)


def dishes_of(ids: Iterable[str]) -> list[Dish]:
    return [menus.current().dish[dish_id] for dish_id in dict.fromkeys(ids)]


async def back_to_the_question(turn: Turn, dishes: list[Dish]) -> None:
    """After the answer about `dishes`, a yes can still add what Genie offered, or order it."""
    if turn.waits_for("add"):
        offered = turn.waiting.dishes
        same = {dish.id for dish in dishes} <= offered.keys()
        it = "it" if same else listed(dish.name for dish in dishes_of(offered))
        turn.ask(f"Shall I add {it}?", ["Yes, add it", "No, something else"], turn.waiting)
    elif turn.waits_for("card"):
        turn.ask("Which one shall I add?", [], turn.waiting)
    elif turn.waits_for("meal") and turn.memory.plan.meals:
        turn.which_meal()
    elif turn.cart["items"]:
        await turn.show_order()


def _facts(dishes: list[Dish]) -> Iterator[str]:
    for dish in dishes:
        kind = {"veg": "vegetarian", "egg": "with egg", "nonveg": "not vegetarian"}[dish.veg_type]
        inside = sorted(diet.dish_allergens(dish))
        yield (
            f"{dish.name}: {rupees(dish.price)}, rated {dish.rating}, {kind}, spice "
            f"{dish.spice_level} of 5, "
            f"{f'contains {diet.in_words(inside)}' if inside else 'no listed allergens'}."
        )


def _about_a_meal(meal: dict) -> str:
    levels = sorted(dish["spice_level"] for dish in meal["dishes"])
    spice = f"{levels[0]} to {levels[-1]}" if levels[0] < levels[-1] else levels[0]
    inside = sorted({name for dish in meal["dishes"] for name in dish["allergens"]})
    return (
        f"The meal from {meal['restaurant_name']}: {rupees(meal['total'])}, spice {spice} of 5, "
        f"{f'contains {diet.in_words(inside)}' if inside else 'no listed allergens'}, about "
        f"{meal['eta_minutes']} minutes."
    )


def _about_allergens(dishes: list[Dish], words: list[str]) -> Iterator[str]:
    lacking: dict[str, list[Dish]] = {}
    for dish in dishes:
        inside = diet.dish_allergens(dish)
        if found := sorted(inside & {tag for word in words for tag in diet.allergens_named(word)}):
            yield f"{dish.name} contains {diet.in_words(found)}."
        absent = [w.replace("_", " ") for w in words if not inside & {*diet.allergens_named(w)}]
        if absent:
            lacking.setdefault(listed(absent, "or"), []).append(dish)
    for absent, these in lacking.items():
        yield f"The menu lists no {absent} in {_names(these, dishes, len(lacking) == 1)}."


def _about_a_diet(dishes: list[Dish], kind: str) -> Iterator[str]:
    for these, fits in _shorter_first(dishes, lambda dish: diet.fits_diet(kind, dish)):
        are = "is" if len({dish.name for dish in these}) == 1 else "are"
        names = _names(these, dishes)
        yield f"{names[0].upper()}{names[1:]} {are} {'' if fits else 'not '}{_FITS[kind]}."


def _about_vegetables(dishes: list[Dish], words: list[str]) -> Iterator[str]:
    if not words:
        return
    food = listed((word.replace("aloo", "potato") for word in words), "or")
    for these, sure in _shorter_first(dishes, lambda dish: dish.jain_friendly):
        names = _names(these, dishes)
        if sure:
            it = "it" if len({dish.name for dish in these}) == 1 else "them"
            yield f"There is no {food} in {names}, as the menu marks {it} Jain-friendly."
        else:
            yield f"The menu doesn't say if there is {food} in {names}."


def _shorter_first(
    dishes: list[Dish], test: Callable[[Dish], bool]
) -> Iterator[tuple[list[Dish], bool]]:
    """Those that pass a test, and those that don't."""
    groups = [([d for d in dishes if test(d) == passes], passes) for passes in (True, False)]
    return ((these, passes) for these, passes in sorted(groups, key=_length) if these)


def _length(group: tuple[list[Dish], bool]) -> int:
    return len(group[0])


def _names(these: list[Dish], dishes: list[Dish], others_are_named: bool = True) -> str:
    """Three meals have so many dishes that all of their names would fill the screen."""
    names = dict.fromkeys(dish.name for dish in these)
    if len(names) <= _FEW or not others_are_named or len(these) < len(dishes) / 2:
        return listed(names)
    return "these dishes" if len(these) == len(dishes) else "the others"
