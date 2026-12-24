"""How Genie answers one message.

Code reads it first and deals with everything that has a single clear meaning. A model gets what is
left, and works with the same MCP tools as any other assistant. If no model answers, the plain
rules in plain.py take over.
"""

import logging
import re
from collections.abc import Iterable
from contextlib import suppress

from app import db
from app.core import catalog, diet, hindi, menus, recommend, weather, wording
from app.core.match import answers_to, similar_places
from app.core.wishes import describe, tokens
from app.genie import (
    about,
    cards,
    commands,
    contents,
    listen,
    loop,
    meals,
    memory,
    models,
    named,
    phrases,
    placed,
    plain,
    speak,
    unseen,
    words,
)
from app.genie.group import names_a_dish
from app.genie.memory import ChatLine, Situation, Waiting
from app.genie.tools import Emit, Refused, Tools
from app.genie.turn import Turn
from app.models import Dish, User

logger = logging.getLogger(__name__)
_NOT_DONE = "That didn't work. Could you say it another way?"


async def begin(user: User, said: str) -> Situation:
    """Loads the conversation and keeps the new message, so that a restart can't lose it."""
    async with db.transaction() as session:
        remembered, history = await memory.load(session, user)
        in_cart, for_friends = await memory.cart_now(session, user)
        now = Situation(
            user=user,
            memory=remembered,
            history=history,
            cart=in_cart,
            usual=[
                dish for dish, _ in (await recommend.taste_of(session, user)).dishes.most_common(3)
            ],
            for_friends=for_friends,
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
            turn.say(reason or _NOT_DONE)
            if turn.cart_changed:  # by an earlier step, and a changed cart is always shown
                with suppress(Refused):
                    await turn.show_order()
            elif refusal.code == "NO_ORDERS":
                await commands.go_back(turn)
        if not turn.text:  # nobody should have to wonder whether Genie got the message
            logger.warning("No words for an answer")
            with suppress(Refused):
                await commands.go_back(turn)
        if not turn.text:
            turn.say(_NOT_DONE)
    turn.remember_whose_idea()
    return turn


async def _answer(turn: Turn) -> None:
    waiting = turn.waiting
    if turn.waits_for("allergen"):
        _settle(turn, waiting.foods)
    elif turn.waits_for("allergy"):
        if listen.says_no(turn.said, "allergy"):
            turn.say("Okay, then there is nothing to note.")
            await commands.go_back(turn)
            return
        _take_as_an_allergy(turn, waiting.foods)
    elif turn.waits_for("choice"):
        if option := phrases.chosen(turn.said, waiting.options):
            turn.said = option  # as if they had tapped it
            turn.read(option)
    elif waiting and not waiting.is_open:
        portions = _portions_of_it(turn)
        if portions or listen.says_yes(turn.said, waiting.kind):
            if await commands.yes(turn, waiting):
                return
        elif waiting.kind == "order" and listen.says_no(turn.said):
            await commands.not_this_one(turn)
            return
        elif portions == 0 or listen.says_no(turn.said, waiting.kind):
            commands.no(turn, waiting)
            return
    elif turn.waits_for("card") and listen.says_no(turn.said, "card"):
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
    if not turn.leaves_out and (await contents.tell(turn) or await unseen.tell(turn)):
        return
    if turn.just_ordered and not turn.cart["items"]:
        if listen.CHANGES_IT.search(turn.said.lower()):  # "make it jain"
            await placed.ask_to_change(turn)
            return
        if listen.ALSO.search(turn.said.lower()) and turn.names_something_new:
            turn.say("Your last order is placed already, so this is a new one.")
    if _asks_about_nothing(turn):
        turn.say("I'm not sure which dish you mean.")
        await cards.ask_what(turn)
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
    if _asks_about_an_allergen(turn) or _asks_which_allergy(turn) or _asks_which_place(turn):
        return
    if for_a_group:
        await meals.show(turn)
        return
    if only_rules and turn.cart["items"] and not withdrew:
        await turn.show_order()  # this checks the cart against the new rule too
        return
    if turn.may_ask and (not turn.memory.last_request if only_rules else _nothing_to_go_on(turn)):
        await cards.ask_what(turn)
        return

    in_cart = turn.in_cart(turn.said) if turn.waits_for("quantity") else []
    if len(in_cart) == 1:
        await turn.change_cart(in_cart[0]["dish_id"], waiting.quantity, "set")
        await turn.finish(show_order=True)
    elif not await loop.run(turn):
        await plain.answer(turn)
    await turn.finish()


def _portions_of_it(turn: Turn) -> int | None:
    """ "Yes, two" and "just one", in reply to "Shall I add Medu Vada?"."""
    if not turn.waits_for("add") or len(turn.waiting.dishes) != 1:
        return None
    number = phrases.portions_of_it(turn.said)
    [(dish_id, offered)] = turn.waiting.dishes.items()
    # "No, one is enough" wants no other dish, while "no, two" wants two of it.
    if number == offered and listen.STARTS_WITH_NO.match(turn.said):
        return 0
    if number:
        turn.waiting.dishes = {dish_id: number}
    return number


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
    if "seafood" in foods and turn.leaves_out and "fish" not in turn.said.lower():
        turn.leaves_out.add("fish")  # which has no tag in the menus
    turn.read(turn.request)
    if turn.leaves_out and not turn.wishes.dishes:
        turn.wishes.unknown = []  # "exclude it" and "my doctor said so" name no food


_IS_A_REQUEST = re.compile(
    r"[?]|\b(?:please|show|give|get|add|order|want|need|like|make|find|remove|cancel|nothing|none|"
    r"never ?mind|no)\b"
)
_ALL_OF_THEM = re.compile(r"\W*(?:all|both|all of (?:them|these|it)|both of them|everything)\W*")


def _take_as_an_allergy(turn: Turn, foods: list[str]) -> None:
    """Their reply to "What are you allergic to?". A mere "peanuts" is a no then, and no wish."""
    said = turn.said.lower()
    if foods and (listen.says_yes(said) or _ALL_OF_THEM.fullmatch(said)):
        said = speak.listed(foods)
    elif _IS_A_REQUEST.search(said) or listen.names_an_allergy(said):
        return
    turn.said = f"I'm allergic to {said}"
    turn.read(turn.said)


def _note_rules(turn: Turn) -> bool:
    """Keeps what they can't or won't eat, for the rest of the chat. True if they said nothing
    else."""
    m, wishes, user = turn.memory, turn.wishes, turn.user
    own_words = turn.request == turn.said  # a translation may add rules, but never lift one
    m.limit = turn.new_limit or m.limit
    fine_again, others = listen.taken_back(turn.said)
    fine_for_someone = _tags(fine_again)
    if fine_for_someone:  # "I'm not allergic to nuts, but my son is allergic to nuts"
        still = {*catalog.understand(others).avoid_allergens}
        fine_again = [food for food in fine_again if not (tags := _tags([food])) or tags - still]
        wishes.avoid_allergens = sorted({*wishes.avoid_allergens} - fine_for_someone | still)
    back = fine_for_someone - {*wishes.avoid_allergens}
    keeps_them = not fine_again and _keeps_the_allergies(turn)
    avoided = {*user.allergens, *m.allergens, *wishes.avoid_allergens, *turn.leaves_out}
    wishes.unsure = [w for w in wishes.unsure if not _tags([w]) <= avoided]
    if turn.wants:
        fine_again += turn.wants
        back |= _tags(turn.wants)
        m.last_request = m.last_request or speak.listed(turn.wants)
    fine_words = set(tokens(" ".join(fine_again)))
    if "seafood" in fine_words:
        fine_words.add("fish")
    fine_words &= {*m.dislikes, *wishes.avoid_words}  # "fish is fine for me, but not for my son"
    liked_again = fine_words - {*wishes.avoid_words}
    for foods in (wishes.dishes, wishes.unknown, wishes.unsure):  # "peanuts are fine"
        about_rules = fine_for_someone | back
        foods[:] = [w for w in foods if not about_rules & _tags([w]) and w not in fine_words]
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
        their_diet or fine_again or keeps_them or (avoids and not wishes.diet)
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
    if not only_rules:  # "dosa without paneer" is about the dosa only
        disliked = [w for w in disliked if _dont_want_what_is_there(turn, w)]
    new.dislikes = list(dict.fromkeys([*new.dislikes, *disliked]))

    if only_rules:  # say so even if the profile has it already
        stick_to = their_diet and diet.stricter(their_diet, user.diet)
        avoid = [*sorted(set(wishes.avoid_allergens) - back), *disliked]
    else:
        stick_to, avoid = None, [*sorted(set(new.allergens) - set(m.allergens)), *disliked]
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


def _dont_want_what_is_there(turn: Turn, word: str) -> bool:
    """ "I don't want upma, I want a dosa", with an upma in the cart."""
    names = [tokens(line["name"]) for line in turn.cart["items"]]
    return listen.DONT_WANT.search(turn.said.lower()) is not None and any(
        answers_to(name, word) for name in names
    )


def _diet_of_speaker(turn: Turn) -> str | None:
    if (group := turn.group) is None:
        return listen.diet_of_speaker(turn.request)
    own = group.own or listen.diet_of_speaker(group.text)
    if own and any(diet.strictness(kind) < diet.strictness(own) for kind in group.diets):
        return None  # "I'm vegetarian, my friends eat everything" is no rule for all food
    return own


def _keeps_the_allergies(turn: Turn) -> bool:
    """ "Ignore my allergy", which doesn't say that the food is fine, so it stays out."""
    known = {*turn.user.allergens, *turn.memory.allergens}
    named = {*turn.wishes.avoid_allergens}
    if not named <= known or not listen.wants_no_allergy(turn.said):
        return False
    turn.wishes.avoid_allergens = []  # it is noted already
    about = named or known
    if locked := sorted(about & {*turn.user.allergens}):
        turn.say(speak.profile_says([f"avoid {diet.in_words(locked)}"]))
    if noted := sorted(about - {*locked}):
        turn.say(speak.stays_out(noted))
    return True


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


def _asks_which_allergy(turn: Turn) -> bool:
    """ "I'm allergic to it", "I have a food allergy", or "do you handle allergies?"."""
    wishes, asks = turn.wishes, listen.asks_about_allergies(turn.said)
    if wishes.avoid_allergens or wishes.cannot_check:
        return False
    if not (asks or listen.names_an_allergy(turn.said)):
        return False
    is_known = turn.user.allergens or turn.memory.allergens
    if listen.taken_back(turn.said)[0] or (is_known and listen.wants_no_allergy(turn.said)):
        return False  # they have their answer already
    if asks:
        turn.say("Yes. I leave out every dish whose menu lists what you can't have.")
    dishes = _dishes_with_the_allergy(turn)
    lists = [set(diet.dish_allergens(dish)) for dish in dishes]
    if wishes.avoid_words:  # "allergic to upma", where all of them have nuts, or "to chicken"
        if not (inside := set.intersection(*lists) if lists else set()):
            return False
    else:
        inside = set().union(*lists)
    if len({dish.name for dish in dishes}) == 1:
        turn.say(contents.what_is_in(dishes[0]))
    foods = [name for name in diet.ALLERGENS if name in inside or not inside]
    options = [diet.in_words([name]).capitalize() for name in foods]
    turn.ask("What are you allergic to?", options, Waiting(kind="allergy", foods=options))
    return True


def _dishes_with_the_allergy(turn: Turn) -> list[Dish]:
    """What "it" can be: what they name, what has just been taken out, or what is there."""
    menu, last = menus.current(), turn.memory.undo
    cards, lines = turn.memory.in_view, turn.cart["items"]
    for dishes in (lines, cards):
        for meant in named.readings(turn.said, dishes):
            return contents.dishes_of(dish["dish_id"] for dish in meant.lines)
    if turn.wishes.avoid_words:  # "allergic to upma"
        return [
            dish
            for dish in menu.dish.values()
            if any(answers_to(tokens(dish.name), word) for word in turn.wishes.avoid_words)
        ]
    about_it = phrases.ABOUT_IT.search(turn.said)
    before = last.before.keys() - last.after.keys() if last and about_it else ()
    if gone := turn.taken_out or before:
        return contents.dishes_of(gone)
    if not about_it:
        return []
    if turn.waits_for("add"):
        return contents.dishes_of(turn.waiting.dishes)
    return contents.dishes_of(dish["dish_id"] for dish in lines or cards)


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
