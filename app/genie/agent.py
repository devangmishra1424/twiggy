"""How Genie answers one message.

Code reads it first and deals with everything that has a single clear meaning. A model gets what is
left, and works with the same MCP tools as any other assistant. If no model answers, the plain
rules in plain.py take over.
"""

import logging
from collections.abc import Iterable
from contextlib import suppress

from app import db
from app.core import cart, diet, hindi, menus, recommend, together, weather, wording
from app.core.match import similar_places
from app.core.wishes import describe, tokens
from app.genie import (
    about,
    commands,
    contents,
    listen,
    loop,
    meals,
    memory,
    models,
    phrases,
    placed,
    plain,
    speak,
    words,
)
from app.genie.group import names_a_dish
from app.genie.memory import ChatLine, Situation, Waiting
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
            for_friends=await together.for_friends(session, user),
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
            reason = wording.for_person(refusal.message)
            turn.say(reason or "That didn't work. Could you say it another way?")
            if turn.cart_changed:  # by an earlier step, and a changed cart is always shown
                with suppress(Refused):
                    await turn.show_order()
            elif refusal.code == "NO_ORDERS":
                await commands.go_back(turn)
    turn.remember_whose_idea()
    return turn


async def _answer(turn: Turn) -> None:
    waiting = turn.waiting
    if turn.waits_for("allergen"):
        _settle(turn, waiting.foods)
    elif turn.waits_for("choice"):
        if option := phrases.chosen(turn.said, waiting.options):
            turn.said = option  # as if they had tapped it
            turn.read(option)
    elif waiting and not waiting.is_open:
        if listen.says_yes(turn.said, waiting.kind):
            if await commands.yes(turn, waiting):
                return
        elif listen.says_no(turn.said, waiting.kind):
            commands.no(turn, waiting)
            return
    command = commands.find(turn)
    if command and command.kind == "thanks" and turn.leaves_out:
        command = None  # "no thanks" was the answer to "do you want egg?"
    if not turn.leaves_out and await meals.choose(turn, command):
        return
    if command and not turn.leaves_out and await commands.run(turn, command):
        return
    if not turn.leaves_out and about.tell(turn):
        nothing_new = turn.names_nothing or (turn.only_looks and not turn.names_something_new)
        # "Cancel it, I want a refund" is still about the order.
        if nothing_new and not listen.MAY_CANCEL.search(turn.said.lower()):
            await commands.go_back(turn)
            return

    if turn.wishes.weather == "now" and not turn.text:  # "what's good for this weather?"
        turn.say(weather.in_words(turn.user.city))
    if (unread := hindi.unread(turn.said)) and not await words.translate(turn):
        turn.say(f"I can't read {speak.listed(unread[:3])}. Could you write it in English letters?")
        return
    if not turn.leaves_out and await contents.tell(turn):
        return
    if turn.just_ordered and not turn.cart["items"]:
        if listen.CHANGES_IT.search(turn.said.lower()):  # "make it jain"
            await placed.ask_to_change(turn)
            return
        if listen.ALSO.search(turn.said.lower()) and turn.names_something_new:
            turn.say("Your last order is placed already, so this is a new one.")
    if _asks_about_nothing(turn):
        turn.say("I'm not sure which dish you mean.")
        await commands.ask_what(turn)
        return
    if turn.wishes.cannot_check:
        await words.recognise(turn)
    only_rules = _note_rules(turn)  # "I'm allergic to nuts", and no word about what they want
    for_a_group = meals.note(turn)
    if turn.planning and not for_a_group and turn.names_something_new:
        turn.leave_the_plan()
    withdrew = await turn.withdraw()
    if command and turn.leaves_out and await commands.run(turn, command):
        return
    if _asks_about_an_allergen(turn) or _asks_which_place(turn):
        return
    if for_a_group:
        await meals.show(turn)
        return
    if only_rules and turn.cart["items"] and not withdrew:
        await turn.show_order()  # this checks the cart against the new rule too
        return
    if turn.may_ask and (not turn.memory.last_request if only_rules else _nothing_to_go_on(turn)):
        await commands.ask_what(turn)
        return

    named = turn.in_cart(turn.said) if turn.waits_for("quantity") else []
    if len(named) == 1:
        await turn.change_cart(named[0]["dish_id"], waiting.quantity, "set")
    elif not await loop.run(turn):
        await plain.answer(turn)
    await turn.finish()


# --- What the words say, before a model sees them ---


def _settle(turn: Turn, foods: list[str]) -> None:
    """Their reply to "Do you want egg, or should I leave it out?".

    A wrong guess could make someone ill. So it stays out unless they clearly want it, or ask for
    a dish that is made with it.
    """
    wishes = turn.wishes
    turn.wants = listen.wanted(turn.said, foods)
    made_with = _tags(word for dish in wishes.dishes if " " in dish for word in dish.split())
    chosen = made_with - _tags(wishes.unsure) - {*wishes.avoid_allergens}
    turn.leaves_out = _tags(foods) - _tags(turn.wants) - chosen
    turn.read(turn.request)
    if turn.leaves_out and not turn.wishes.dishes:
        turn.wishes.unknown = []  # "exclude it" and "my doctor said so" name no food


def _note_rules(turn: Turn) -> bool:
    """Keeps what they can't or won't eat, for the rest of the chat. True if they said nothing
    else."""
    m, wishes, user = turn.memory, turn.wishes, turn.user
    own_words = turn.request == turn.said  # a translation may add rules, but never lift one
    m.limit = turn.new_limit or m.limit
    fine_again = listen.taken_back(turn.said)
    back = _tags(fine_again)
    avoided = {*user.allergens, *m.allergens, *turn.leaves_out}
    wishes.unsure = [w for w in wishes.unsure if not _tags([w]) <= avoided]
    if turn.wants:
        fine_again += turn.wants
        back |= _tags(turn.wants)
        m.last_request = m.last_request or speak.listed(turn.wants)
    liked_again = set(m.dislikes) & set(tokens(" ".join(fine_again)))
    for named in (wishes.dishes, wishes.unknown, wishes.unsure):  # "peanuts are fine"
        named[:] = [w for w in named if not back & _tags([w]) and w not in liked_again]
    _what_the_profile_forbids(turn, fine_again)

    rules = {"avoid_allergens": [], "avoid_words": [], "cannot_check": [], "diet": None}
    rest = wishes.model_copy(update=rules)
    asks_for_food = rest.unknown or describe(rest) or turn.wanted_place.label
    asks_for_food = asks_for_food or (turn.group and turn.group.asks)

    their_diet = _diet_of_speaker(turn)
    if turn.cart["items"] and not asks_for_food and wishes.diet not in (None, "nonveg"):
        their_diet = wishes.diet  # "only veg please" is about the cart
    if their_diet and not own_words:
        their_diet = diet.stricter(their_diet, m.diet)
    if wishes.only_sure_if_jain and not asks_for_food:  # "I don't eat onion or garlic"
        their_diet = "jain"
    # "Jain food, gluten free" does ask for food, unlike "I'm Jain and can't have gluten".
    avoids = wishes.avoid_allergens or wishes.avoid_words or wishes.cannot_check
    only_rules = not asks_for_food and bool(
        their_diet or fine_again or (avoids and not wishes.diet)
    )

    new = m.model_copy()
    if "nonveg" in fine_again:
        new.diet = "nonveg"
    if their_diet and diet.stricter(their_diet, user.diet) != user.diet:  # else the profile has it
        new.diet = their_diet
    new.allergens = sorted({*m.allergens, *wishes.avoid_allergens} - back - set(user.allergens))
    # Who asks for paneer by name wants it after all.
    wanted_words = {*liked_again, *" ".join(wishes.dishes).split()}
    disliked = [w for w in wishes.avoid_words if w not in wishes.only_sure_if_jain]
    new.dislikes = [w for w in m.dislikes if w not in wanted_words]
    if only_rules:  # "dosa without paneer" is about the dosa only
        new.dislikes = list(dict.fromkeys([*new.dislikes, *disliked]))

    if only_rules:  # say so even if the profile has it already
        stick_to = their_diet and diet.stricter(their_diet, user.diet)
        avoid = [*sorted(set(wishes.avoid_allergens) - back), *disliked]
    else:
        stick_to, avoid = None, sorted(set(new.allergens) - set(m.allergens))
    if new.diet != m.diet:
        stick_to = diet.stricter(new.diet, user.diet)
    gone = [*sorted(set(m.allergens) - set(new.allergens)), *sorted(liked_again)]
    if avoid or gone or stick_to:
        turn.say(speak.rules_noted(avoid, gone, stick_to))
    if new != m:
        m.diet, m.allergens, m.dislikes = new.diet, new.allergens, new.dislikes
        turn.rules_changed()

    if unlisted := wishes.cannot_check:
        it = "it" if len(unlisted) == 1 else "them"
        turn.say(f"I can't check for {speak.listed(unlisted)}, as the menus don't list {it}.")
    if wishes.unstated:
        turn.say(speak.nobody_can_tell(wishes.unstated))
    if vegetables := wishes.only_sure_if_jain:
        turn.say(f"Only food marked Jain is sure to have no {speak.listed(vegetables, 'or')}.")
    if not only_rules:
        _keep_request(turn)
    return only_rules


def _diet_of_speaker(turn: Turn) -> str | None:
    if (group := turn.group) is None:
        return listen.diet_of_speaker(turn.request)
    own = group.own or listen.diet_of_speaker(group.text)
    if own and any(diet.strictness(kind) < diet.strictness(own) for kind in group.diets):
        return None  # "I'm vegetarian, my friends eat everything" is no rule for all food
    return own


def _what_the_profile_forbids(turn: Turn, fine_again: list[str]) -> None:
    """ "Peanuts are fine", from someone whose profile says that they are not."""
    user = turn.user
    rules = []
    if locked := sorted(_tags(fine_again) & set(user.allergens)):
        rules.append(f"avoid {diet.in_words(locked)}")
    if "nonveg" in fine_again and user.diet != "nonveg":
        rules.append(f"eat {diet.DIET_NAMES[user.diet]} food")
    if rules:
        turn.say(speak.profile_says(rules))


def _tags(words: Iterable[str]) -> set[str]:
    return {tag for word in words for tag in diet.allergens_named(word)}


def _keep_request(turn: Turn) -> None:
    """ "Under 200 please" after "masala dosa" is still about the dosa."""
    m, wishes, request = turn.memory, turn.wishes, turn.request
    if turn.waits_for("quantity"):  # this answers "2 of what?"
        request += "" if wishes.people else f" for {turn.waiting.quantity} people"
    elif turn.planning and names_a_dish(wishes) and not turn.cart["items"]:
        people = turn.memory.plan.people  # "butter chicken", while they plan a meal for four
        request += "" if wishes.people or not people else f" for {people} people"
    elif turn.names_nothing or (
        # "How spicy is option 6?" asks for nothing, and above all not for six portions.
        (turn.cart["items"] or m.in_view) and listen.asks_about_it(turn.said)
    ):
        return
    if wishes.unsure and not [dish for dish in wishes.dishes if not _tags([dish])]:
        return  # "my doctor warned me about soy"
    refines = m.last_request and not (wishes.dishes or wishes.unknown or wishes.usual)
    m.last_request = f"{request}, {m.last_request}"[:300] if refines else request
    if not refines:
        m.seen = []
    if not refines or wishes.min_spice_level or wishes.max_spice_level is not None:
        m.max_spice = None  # what they say now counts


def _asks_about_an_allergen(turn: Turn) -> bool:
    """A wrong guess here could make someone ill, so neither a model nor the rules may guess."""
    if not (unsure := turn.wishes.unsure):
        return False
    food = speak.listed(unsure)
    question = f"Do you want {food}, or should I leave it out?"
    options = [f"Leave out {food}", f"I want {food}"]
    turn.ask(question, options, Waiting(kind="allergen", foods=unsure))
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


def _asks_about_nothing(turn: Turn) -> bool:
    """ "Is it spicy?", with no dish in sight. That is no wish for something spicy."""
    there = turn.cart["items"] or turn.memory.in_view or turn.just_ordered
    named = turn.wishes.dishes or turn.wishes.unsure or turn.wanted_place.label
    return listen.asks_about_it(turn.said) and not (there or named)


def _nothing_to_go_on(turn: Turn) -> bool:
    """True for "hi" and "something nice" when nothing else has been said yet. For "something
    warm" the menus have no word, but a model knows what is served hot."""
    m = turn.memory
    started = turn.cart["items"] or m.on_screen or m.last_request or turn.just_ordered
    you_choose = listen.YOU_CHOOSE.search(turn.said.lower())
    a_taste = turn.wishes.tastes and models.current().awake()
    return turn.names_nothing and not (started or you_choose or a_taste)
