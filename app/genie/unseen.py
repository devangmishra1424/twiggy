"""Questions about a dish that they have not seen yet, such as "how much is the masala dosa?" or
"does the paneer biryani have nuts?".

The menus know the answer, so it needs no model, and it never rests on a model's word. Who asks has
not ordered anything, so nothing goes into the cart.
"""

import re
from typing import NamedTuple

from app.core import menus
from app.core.recommend import base_name
from app.core.wishes import Wishes, tokens
from app.genie import contents, listen, models, named, phrases
from app.genie.memory import Waiting
from app.genie.turn import Turn, dishes_in_reply
from app.models import Dish

_SIZE = "|".join(phrases.SIZES)
_IN_A_SIZE = re.compile(
    rf"(?:\b(?:the|your|that|this) )?(?:\b(?P<before>{_SIZE}) )?#(?: (?P<after>{_SIZE})\b)?"
)


class Kind(NamedTuple):
    """The same dish at all restaurants near them, as far as it has the same in it."""

    name: str
    veg_type: str
    jain_friendly: bool
    allergens: tuple[str, ...]
    dishes: list[Dish]


async def tell(turn: Turn) -> bool:
    """False if the message asks no such thing, or says more than that."""
    question, kinds = _question_about(turn)
    if not kinds or len(kinds) > contents.FEW:
        return False
    if asked := contents.read(question):
        if asked.everything:
            contents.admit_what_the_menus_lack(turn)
            for kind in kinds:
                turn.say(contents.what_is_in(kind))
        contents.answer(turn, asked, kinds)
    else:
        for kind in kinds:
            turn.say(contents.facts(kind.name, kind.dishes))
    await _let_them_have_it(turn, kinds)
    return True


def _question_about(turn: Turn) -> tuple[str, list[Kind]]:
    """The question with "it" in place of the dish, and the dishes that it can be about."""
    menu = menus.current()
    there: dict[str, list[Dish]] = {}
    for place in menu.in_city(turn.user.city):
        for dish in menu.dishes[place.id] if place.is_open else ():
            there.setdefault(base_name(dish.name), []).append(dish)
    for asked in named.readings(turn.said, [{"dish_id": name, "name": name} for name in there]):
        question = _IN_A_SIZE.sub("#", asked.sentence).replace("#", "it")
        is_one = contents.read(question) or listen.asks_how_it_is(question)
        is_open = listen.asks_what_it_is(question)
        if not (is_one or is_open) or contents.ANOTHER.search(asked.sentence):
            continue
        if is_open and models.current().awake():
            break
        found = _IN_A_SIZE.search(asked.sentence)
        size = phrases.SIZES.get(found["before"] or found["after"] or "", "")
        names = [line["name"] for line in asked.lines]
        return question, [kind for name in names for kind in _kinds(name, there[name], size)]
    return "", []


def _kinds(name: str, dishes: list[Dish], size: str) -> list[Kind]:
    if in_this_size := [dish for dish in dishes if size and size in tokens(dish.name)]:
        name, dishes = f"{name} ({size.capitalize()})", in_this_size
    alike: dict[tuple, list[Dish]] = {}
    for dish in dishes:
        inside = (dish.veg_type, dish.jain_friendly, tuple(sorted(dish.allergens)))
        alike.setdefault(inside, []).append(dish)
    return [
        Kind(name if len(alike) == 1 else same[0].name, *inside, same)
        for inside, same in alike.items()
    ]


async def _let_them_have_it(turn: Turn, kinds: list[Kind]) -> None:
    """The ones that suit them. A question about nuts is no wish for nuts, and no rule either."""
    names = " or ".join(dict.fromkeys(kind.name for kind in kinds))
    found = await turn.look_up("search_restaurants", {"query": names}, Wishes())
    dishes, exact = dishes_in_reply(found)
    if exact and dishes:
        turn.show_cards(dishes)
        turn.memory.last_request = names
        turn.wishes.unknown = []  # "nuts" have had their answer
        if len(dishes) == 1:
            turn.offer(dishes[0], "Shall I add it?")
        else:
            turn.ask("Which one shall I add?", [], Waiting(kind="card"))
    elif turn.cart["items"]:
        await turn.show_order()
    else:
        turn.ask("What would you like instead?", [])
