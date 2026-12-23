"""How Genie answers one message.

Code reads it first and deals with everything that has a single clear meaning. A model gets what is
left, and works with the same MCP tools as any other assistant. If no model answers, the plain
rules in plain.py take over.
"""

import logging
from collections.abc import Iterable

from app import db
from app.core import cart, diet, menus, recommend
from app.core.match import similar_places
from app.core.wishes import describe
from app.genie import commands, listen, loop, memory, plain, speak
from app.genie.memory import ChatLine, Situation
from app.genie.tools import Emit, Refused, Tools
from app.genie.turn import Turn
from app.models import User

logger = logging.getLogger(__name__)


async def begin(user: User, said: str) -> Situation:
    """Loads the conversation and keeps the new message, so that a restart can't lose it."""
    async with db.transaction() as session:
        remembered, history = await memory.load(session, user)
        now = Situation(
            user=user,
            memory=remembered,
            history=history,
            cart=(await cart.cart_view(session, user)).model_dump(mode="json"),
            usual=[
                dish for dish, _ in (await recommend.taste_of(session, user)).dishes.most_common(3)
            ],
        )
        await memory.save(session, user, ChatLine(role="user", text=said))
    return now


async def answer(now: Situation, token: str, said: str, emit: Emit) -> Turn:
    async with Tools(token, emit) as tools:
        turn = Turn(now, tools, said, emit)
        try:
            await _answer(turn)
        except Refused as refusal:
            logger.info("Refused: %s", refusal)
            reason = speak.for_person(refusal.message)
            turn.say(reason or "That didn't work. Could you say it another way?")
    turn.remember_whose_idea()
    return turn


async def _answer(turn: Turn) -> None:
    waiting, turn.memory.waiting = turn.memory.waiting, None
    turn.order_was_waiting = waiting is not None and waiting.kind == "order"
    if waiting and waiting.kind != "quantity":
        if listen.says_yes(turn.said):
            await commands.yes(turn, waiting)
            return
        if listen.says_no(turn.said):
            commands.no(turn, waiting)
            return
    if (command := commands.find(turn)) and await commands.run(turn, command):
        return

    earlier = turn.memory.last_request
    only_rules = _note_rules(turn)  # "I'm allergic to nuts", and no word about what they want
    if _asks_about_an_allergen(turn) or _asks_which_place(turn):
        return
    if only_rules and turn.cart["items"]:
        await turn.show_order()  # this checks the cart against the new rule too
        return
    if turn.may_ask and (not earlier if only_rules else _nothing_to_go_on(turn)):
        await commands.ask_what(turn)
        return

    portions = waiting.quantity if waiting and waiting.kind == "quantity" else 0
    named = turn.in_cart(turn.said) if portions else []
    if len(named) == 1:
        await turn.change_cart(named[0]["dish_id"], portions, "set")
    elif not await loop.run(turn, portions):
        await plain.answer(turn, portions)
    await turn.finish()


# --- What the words say, before a model sees them ---


def _note_rules(turn: Turn) -> bool:
    """Keeps an allergy or a diet for the rest of the chat. True if nothing else was said."""
    m, wishes, user = turn.memory, turn.wishes, turn.user
    m.limit = turn.new_limit or m.limit
    fine_again = listen.taken_back(turn.said)
    back = _tags(fine_again)
    avoided = {*user.allergens, *m.allergens}
    wishes.unsure = [w for w in wishes.unsure if not _tags([w]) <= avoided]
    if wanted := [w for w in wishes.unsure if _tags([w]) <= set(m.asked_about)]:
        fine_again += wanted  # "I want soy", after Genie asked
        back |= _tags(wanted)
    for words in (wishes.dishes, wishes.unknown, wishes.unsure):  # "peanuts are fine"
        words[:] = [w for w in words if not back & _tags([w])]

    if locked := sorted(back & set(user.allergens)):
        turn.say(
            f"Your profile says you avoid {diet.in_words(locked)}, so I still leave it out. You "
            "can change that in your profile."
        )
    rules = {"avoid_allergens": [], "avoid_words": [], "cannot_check": [], "diet": None}
    rest = wishes.model_copy(update=rules)
    asks_for_food = rest.unknown or describe(rest) or turn.wanted_place.label

    their_diet = listen.diet_of_speaker(turn.said)
    if turn.cart["items"] and not asks_for_food and wishes.diet not in (None, "nonveg"):
        their_diet = wishes.diet  # "only veg please" is about the cart
    if wishes.only_sure_if_jain and not asks_for_food:  # "I don't eat onion or garlic"
        their_diet = "jain"
    new_diet = "nonveg" if "nonveg" in fine_again else m.diet
    if their_diet and diet.stricter(their_diet, user.diet) != user.diet:  # else the profile has it
        new_diet = their_diet
    allergens = sorted({*m.allergens, *wishes.avoid_allergens} - back - set(user.allergens))
    if (allergens, new_diet) != (m.allergens, m.diet):
        new = sorted(set(allergens) - set(m.allergens))
        gone = sorted(set(m.allergens) - set(allergens))
        turn.say(speak.rules_noted(new, gone, new_diet if new_diet != m.diet else None))
        m.allergens, m.diet = allergens, new_diet
        turn.rules_changed()
    if wishes.cannot_check:
        turn.say(
            f"The menus don't say which dishes contain {speak.listed(wishes.cannot_check)}, so I "
            "can't check that."
        )

    if vegetables := wishes.only_sure_if_jain:
        turn.say(f"Only food marked Jain is sure to have no {speak.listed(vegetables, 'or')}.")

    # "Jain food, gluten free" does ask for food, unlike "I'm Jain and can't have gluten".
    avoids = wishes.avoid_allergens or wishes.avoid_words or wishes.cannot_check
    if not asks_for_food and (their_diet or fine_again or (avoids and not wishes.diet)):
        return True
    _keep_request(turn)
    return False


def _tags(words: Iterable[str]) -> set[str]:
    return {tag for word in words for tag in diet.allergens_named(word)}


def _keep_request(turn: Turn) -> None:
    """ "Under 200 please" after "masala dosa" is still about the dosa."""
    m, wishes = turn.memory, turn.wishes
    if turn.names_nothing or (turn.cart["items"] and listen.asks_about_it(turn.said)):
        return
    if wishes.unsure and not [dish for dish in wishes.dishes if not _tags([dish])]:
        return  # "my doctor warned me about soy"
    refines = m.last_request and not (wishes.dishes or wishes.unknown or wishes.usual)
    m.last_request = f"{turn.said}, {m.last_request}"[:300] if refines else turn.said
    if not refines:
        m.seen = []


def _asks_about_an_allergen(turn: Turn) -> bool:
    """A wrong guess here could make someone ill, so neither a model nor the rules may guess."""
    if not (unsure := turn.wishes.unsure):
        return False
    turn.memory.asked_about += _tags(unsure)
    food = speak.listed(unsure)
    question = f"Do you want {food}, or should I leave it out?"
    turn.ask(question, [f"Leave out {food}", f"I want {food}"])
    turn.memory.asked = False  # this was no open question, so Genie may still ask one
    return True


def _asks_which_place(turn: Turn) -> bool:
    """ "Order from Spice House 7", in a city that has no such place."""
    wanted, city = turn.wanted_place, turn.user.city
    if not (wanted.label and turn.may_ask) or any(r.city == city for r in wanted.places):
        return False
    similar = similar_places(wanted.label, menus.current().in_city(city))
    if not similar:
        return False
    turn.memory.last_request = wanted.rest  # only the food in the request still counts
    turn.memory.on_screen = []
    turn.say(f"There is no {wanted.label} in {city}.")
    options = [f"{r.name} ({r.cuisine})" for r in similar]
    turn.ask("Which place do you mean?", [*options, "Any place is fine"])
    return True


def _nothing_to_go_on(turn: Turn) -> bool:
    """True for "hi" and "something nice" when nothing else has been said yet."""
    m = turn.memory
    started = turn.cart["items"] or m.on_screen or m.last_request
    you_choose = listen.YOU_CHOOSE.search(turn.said.lower())
    return turn.names_nothing and not started and not you_choose
