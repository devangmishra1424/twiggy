"""Messages with one clear meaning, which need no model: a yes, a no, "make it two", "where is my
order"."""

import re

from app.core import catalog, diet, menus
from app.core.recommend import base_name, meal_now
from app.core.views import rupees
from app.core.wishes import JAIN_AVOIDS, Wishes, tokens
from app.genie import (
    cards,
    contents,
    listen,
    loop,
    named,
    phrases,
    placed,
    portions,
    sharing,
    speak,
    steps,
)
from app.genie.memory import Waiting
from app.genie.phrases import Command
from app.genie.swap import swap
from app.genie.turn import Turn

# These are about something that is there already.
_ABOUT_AN_ORDER = steps.CHANGES - {"pick"} | {"how_many", "instead", "change", "several"}
_QUESTIONS = {"ask", "describe", "why"}
_NEEDS_FOOD = {"more", "less", "times", "how_many", "size", "why", "place", "change"}
_HELP = (
    "I find food that suits you, fill your cart, and order once you say yes. I can also plan a "
    "meal for friends, or make a link so that they choose for themselves. And I tell you where "
    "your order is, and cancel it."
)


async def yes(turn: Turn, waiting: Waiting) -> bool:
    """False if there is more to do: what they asked for before Genie's question."""
    match waiting.kind:
        case "order":
            await turn.place(waiting)
        case "over_limit":
            turn.memory.limit = None
            await turn.show_order()
        case "add":
            turn.their_choice = True
            await turn.add_all(waiting.dishes, new_cart=waiting.new_cart)
            await turn.finish(show_order=True)
        case "take_out":
            await turn.take_out(waiting.dishes)
            await turn.finish(show_order=True)
        case "cancel":
            if await placed.cancel(turn, waiting.order_id) and waiting.dishes:
                turn.their_choice = True
                await turn.add_all(waiting.dishes)
                turn.go_on_with(waiting.words)
                return False
        case "share":
            await share(turn)
    return True


def no(turn: Turn, waiting: Waiting) -> None:
    turn.finished = True
    match waiting.kind:
        case "order":
            turn.say("Okay, I won't place it. Your cart stays as it is. What should I change?")
        case "take_out":
            turn.say(
                "Okay, it stays in your cart, but I can't order it like this. If you can have it "
                f"after all, tell me, such as: {diet.in_words(turn.memory.allergens[:1])} is fine."
                if turn.memory.allergens
                else "Okay, it stays in your cart, but it does not fit the diet you named."
            )
        case "over_limit":
            turn.say("Okay. Tell me what to take out, or say: find something cheaper.")
        case "cancel":
            turn.say("Okay, your order stays as it is.")
        case "share":
            turn.say("Okay, then it's just your cart.")
        case _ if waiting.is_open:
            other = "Show my order" if turn.cart["items"] else "Surprise me"
            turn.ask("Okay. What would you like instead?", ["Something else", other])
        case _:
            turn.memory.last_request = ""
            left = "I left your cart as it is" if turn.cart["items"] else "I didn't add it"
            turn.say(f"Okay, {left}. What would you like instead?")


async def not_this_one(turn: Turn) -> None:
    """A no to a preview. "Cancel my order" can also mean an earlier one that is on its way."""
    if not (listen.is_about_an_order(turn.said) and await placed.ask_about_an_earlier_one(turn)):
        no(turn, Waiting(kind="order"))


def find(turn: Turn) -> Command | None:
    if order := re.search(r"\bORD-[0-9A-F]{8}\b", turn.said.upper()):
        return Command("cancel" if "cancel" in turn.said.lower() else "track", words=order[0])
    # The second "yes" of someone who tapped twice comes after the order was placed.
    if turn.just_ordered and listen.says_yes(turn.said):
        return Command("track")
    said, on_screen = turn.said.lower(), [d["name"].lower() for d in turn.memory.on_screen]
    in_cart = {line["name"].lower() for line in turn.cart["items"]}
    if on_screen.count(said) == 1 and not (turn.waits_for("quantity") and said in in_cart):
        return Command("pick", number=1 + on_screen.index(said))
    if about := _about_their_dishes(turn):
        return about
    choosing = turn.waits_for("card", "meal")
    command = phrases.read_command(turn.said, choosing=choosing, ordering=turn.waits_for("order"))
    if command and command.kind == "remove" and not _dishes_only(command.words):
        command = None
    if command is None and steps.read(turn)[0]:
        return Command("several")
    by_name = choosing and (command is None or command.kind == "size")  # "the large one"
    if by_name and (name := phrases.chosen(said, on_screen)):
        return Command("pick", number=1 + on_screen.index(name))
    if command is None and _asks_where_it_is(turn):
        return Command("track")
    return command


def _asks_where_it_is(turn: Turn) -> bool:
    """ "Where is my biryani?" is about the order, and no wish for a biryani."""
    dishes = [{"dish_id": name, "name": name} for name in turn.wishes.dishes]
    said = " ".join(  # without "I'm so hungry"
        part.text
        for part in phrases.parts(turn.said)
        if (wishes := catalog.understand(part.text)).dishes or wishes.unknown
    )
    asked = [meant.sentence.replace("#", "my order") for meant in named.readings(said, dishes)]
    kinds = {command.kind for text in asked if (command := phrases.read_command(text))}
    there = turn.cart["items"] or turn.memory.in_view or turn.just_ordered
    return "track" in kinds and bool(there or not listen.HOW_LONG.search(turn.said.lower()))


def _about_their_dishes(turn: Turn) -> Command | None:
    """ "Take the dal out", or "make the second one two". For an order that is just placed, this
    finds out whether they want to change it."""
    for command in steps.about_dishes(turn, turn.said):
        if command.kind == "name":
            continue
        if command.kind == "remove" and len(command.lines) == len(turn.cart["items"]) > 1:
            return command if command.unclear else command._replace(kind="empty")
        return command
    return None


async def _step_by_step(turn: Turn) -> bool:
    """Does what is clear, and shows the order once, after the last of it. False if the message
    has more in it than that. The rest is their message then."""
    (todo, rest), said = steps.read(turn), turn.said
    for part, command in todo:
        if command.unclear:
            texts = [f"{said[: part.start]}{text}{said[part.stop :]}" for text in command.unclear]
            _ask_which(turn, command._replace(unclear=tuple(texts)))
            return True
    became: dict[str, str] = {}  # "make the dal large and make it two" is about the large one
    for n, (_, command) in enumerate(todo, start=1):
        turn.goes_on = n < len(todo) or bool(rest)
        turn.said = command.said
        turn.read(command.said)
        ids = {became.get(line["dish_id"], line["dish_id"]) for line in command.lines}
        before = {line["dish_id"] for line in turn.cart["items"]}
        there = tuple(line for line in turn.cart["items"] if line["dish_id"] in ids)
        if command.kind == "pick" or there or not ids:
            lines = command.lines if command.kind == "pick" else there
            await run(turn, command._replace(lines=lines))
        after = {line["dish_id"] for line in turn.cart["items"]}
        if len(before - after) == len(after - before) == 1:
            became |= zip(before - after, after - before, strict=True)
    turn.goes_on = False
    if not rest:
        await turn.finish(show_order=True)
    if not rest or turn.finished:
        return True
    turn.go_on_with(rest)
    command = find(turn)
    return command is not None and await run(turn, command)


def _leaves_nothing(turn: Turn, command: Command) -> bool:
    """ "The dal was a mistake, cancel it", if they have ordered nothing but the dal."""
    todo, rest = ([], "") if command.lines else steps.read(turn)
    commands = [step.command for step in todo] or [command]
    gone = {line["dish_id"] for each in commands if each.kind == "remove" for line in each.lines}
    return not rest and gone == {line["dish_id"] for line in steps.dishes_there(turn)}


def _ask_which(turn: Turn, command: Command) -> None:
    """A tap says all of it again, with the full name of the dish."""
    options = [text[:1].upper() + text[1:] for text in command.unclear][:4]
    choosing = turn.waits_for("card") and command.kind == "pick"  # "the second one" is a card
    turn.ask("Which one?", options, turn.waiting if choosing else None)


async def run(turn: Turn, command: Command) -> bool:
    """False if it turns out not to be that simple."""
    lines, waiting = turn.cart["items"], turn.waiting
    match command.kind:
        case "thanks" if waiting and listen.says_no(turn.said):  # "no thanks"
            no(turn, waiting)
        case "thanks":
            turn.say("You're welcome!")
            if turn.waits_for("order"):
                turn.say("Your order is not placed yet.")
                await turn.show_order()
        case "help":
            turn.say(_HELP)
            await go_back(turn)

        # Friends who add to the cart
        case "share":
            await share(turn)
        case "friends":
            await sharing.who_wants_what(turn)
        case "stop_sharing":
            await sharing.stop(turn)
            await go_back(turn)

        # Orders that are placed
        case "track":
            await placed.track(turn, command.words)
        case "last":
            await placed.tell_the_last(turn)
        case "orders":
            if not await placed.list_them(turn):
                await go_back(turn)
        case "again" if turn.last_order or turn.usual:
            await placed.again(turn)
        case "cancel" | "may_cancel" if turn.waits_for("order"):
            await not_this_one(turn)
        case "cancel":
            await placed.cancel(turn, command.words)
        case "may_cancel" if waiting and not (
            turn.waits_for("cancel") or turn.just_ordered or listen.is_about_an_order(turn.said)
        ):
            no(turn, waiting)
        case "may_cancel":
            await placed.ask_to_cancel(turn)

        case kind if kind in _ABOUT_AN_ORDER and turn.just_ordered and not lines:
            if _leaves_nothing(turn, command):
                await placed.ask_to_cancel(turn)
            else:
                await placed.ask_to_change(turn)
        case kind if command.unclear and kind not in _QUESTIONS:
            _ask_which(turn, command)
        case "several":
            return await _step_by_step(turn)
        case "fine":
            await turn.show_order()
        case "ask":
            contents.tell_about(turn, command.lines)
            await go_back(turn, command.lines)
        case "describe":
            if not await loop.run(turn):
                contents.tell_about(turn, command.lines)
                await go_back(turn, command.lines)
            await turn.finish()

        # The cart
        case "order" if lines:
            await turn.show_order()
        case "order":
            await placed.track(turn)
        case kind if kind in _NEEDS_FOOD and not _in_view(turn):
            await cards.ask_what(turn)
        case "cart" if lines:
            turn.say("This is in your cart.")
            await turn.show_order()
        case "change" if lines:
            turn.say("Tell me what to change, such as: make it two, or something cheaper.")
            await turn.show_order()
        case "total" if turn.waits_for("add", "card", "meal"):
            await contents.tell_all(turn)
        case "total" if lines:
            turn.say(f"{rupees(turn.cart['total'])} in all, and nothing comes on top.")
            await turn.show_order()
        case "total" if turn.just_ordered:
            await placed.tell_the_total(turn)
        case "checkout" if lines:
            await turn.show_order()
        case "checkout" if turn.just_ordered:
            turn.say("That order is placed already.")
            await placed.track(turn)
        case "checkout" if turn.memory.on_screen:
            turn.let_them_choose(these="Your cart is still empty.")
        case "cart" | "total" | "checkout" | "empty" if not lines:
            turn.say("Your cart is empty.")
            await cards.ask_what(turn)
        case "empty":
            await turn.take_out(line["dish_id"] for line in lines)
            if turn.for_friends:
                turn.say("Your friends' dishes went, too. Say undo to get everything back.")
            await turn.finish()
        case "others_out" if len(lines) > 1:  # and no word about which one stays
            turn.ask("Which one shall I keep?", [f"Only the {line['name']}" for line in lines[:4]])
        case "remove" | "keep" if command.lines:
            chosen = {line["dish_id"] for line in command.lines}
            in_cart = {line["dish_id"] for line in lines}
            await turn.take_out(chosen if command.kind == "remove" else in_cart - chosen)
            await turn.finish(show_order=True)
        case "remove" if lines:
            names = _dishes_only(command.words)
            found = [line for name in names for line in turn.in_cart(name)]
            missing = [name for name in names if not turn.in_cart(name)]
            await turn.take_out(line["dish_id"] for line in found)
            turn.say(f"I don't see {speak.listed(missing, 'or')} in your cart.")
            await turn.show_order()
        case "quantity" | "more" | "less":
            return await portions.change(turn, command)
        case "times" if lines:
            await portions.times(turn, command.number, command.lines or lines)
        case "how_many" if lines:
            portions.ask_how_many(turn)
        case "size":
            return await portions.resize(turn, command.words, command.lines)
        case "undo":
            if not await portions.undo(turn):
                await go_back(turn)
        case "narrow":
            await cards.narrow_down(turn, command.lines)
        case "swap" if not command.lines and cards.are_meant(turn):
            await cards.narrow_down(turn)
        case "swap" if lines:
            return await swap(turn, command.lines)
        case "instead":
            await _show_a_menu(turn, command.lines)

        # Other dishes
        case "others" if lines or turn.memory.last_request or turn.memory.on_screen:
            await cards.show_others(turn)
        case "pick" if command.lines:
            await cards.pick(turn, command.lines, command.number)
        case "pick" if turn.memory.on_screen:
            shown = turn.memory.on_screen
            if command.number > len(shown):
                turn.say(f"I only showed {len(shown)}. Which one do you mean?")
            else:
                await cards.pick(turn, [shown[command.number - 1 if command.number > 0 else -1]])
        case "best":
            await _recommend(turn)
        case "menu":
            return await _show_a_menu(turn)
        case "place":
            return await _about_the_place(turn)
        case "why":
            return await _say_why_this(turn, command.lines)
        case "open":
            await _who_is_open(turn)
        case _:
            return False
    return True


async def share(turn: Turn) -> None:
    if not await sharing.share(turn):
        await cards.ask_what(turn)


async def go_back(turn: Turn, about: tuple[dict, ...] = ()) -> None:
    """After an answer in between, which can be about a dish, to what they were doing."""
    if turn.waits_for("add", "card") or (turn.waits_for("meal") and turn.memory.plan.meals):
        told = [dish["dish_id"] for dish in about or turn.memory.on_screen]
        dishes = told if about else turn.waiting.dishes or told
        await contents.back_to_the_question(turn, contents.dishes_of(dishes))
    elif turn.cart["items"]:
        await turn.show_order()
    elif turn.just_ordered:
        await placed.track(turn)
    else:
        await cards.ask_what(turn)


def _dishes_only(words: str) -> list[str]:
    """The names in "the dal and the biryani". Nothing if it says more, or if one of them is "the
    egg" or "onions". Someone who wants those out may not be able to eat them, so that is a rule
    for all dishes."""
    names = [name for part in re.split(r"\b(?:and|aur|the|my)\b", words) if (name := part.strip())]
    for name in names:
        dishes = catalog.understand(name).dishes
        known = {word for dish in dishes for word in dish.split()} | phrases.SIZES.keys()
        only_an_ingredient = all(diet.allergens_named(d) or d in JAIN_AVOIDS for d in dishes)
        if only_an_ingredient or not {*tokens(name)} <= known:
            return []
    return names


# --- What to have, and where from ---


async def _recommend(turn: Turn) -> None:
    """ "What do you recommend?", about the cards, the order they have going, or anything."""
    if turn.waits_for("card") and turn.memory.on_screen:
        turn.offer(turn.memory.on_screen[0], "I would take {}. Shall I add it?")
    elif turn.cart["items"]:
        await _show_a_menu(turn)
    else:
        found = await turn.find("search_restaurants", {"query": turn.said, "limit": 6})
        if found["restaurants"]:
            turn.let_them_choose(these=f"Here is what I would have for {meal_now()}.")
        else:
            await cards.ask_what(turn)


def _in_view(turn: Turn) -> list[dict]:
    """The cart, the cards, or the order they have just placed. Each one names its restaurant."""
    if turn.cart["items"]:
        return [turn.cart]
    return turn.memory.in_view or ([turn.last_order] if turn.last_order else [])


async def _show_a_menu(turn: Turn, instead: tuple[dict, ...] = ()) -> bool:
    """What else the kitchen of their order has, or the one on the screen. `instead` are dishes in
    the cart that make room for what they pick."""
    places = {dish["restaurant_id"]: dish["restaurant_name"] for dish in _in_view(turn)}
    if not places:
        await cards.ask_what(turn)
        return True
    if len(places) > 1:
        names = list(places.values())[:4]
        turn.ask("Which menu shall I show?", [f"Show me dishes from {name}" for name in names])
        return True
    [(place, name)] = places.items()
    in_cart = [line["dish_id"] for line in turn.cart["items"]]
    wishes = Wishes() if instead else turn.wishes  # those name the dish that they don't want
    menu = await turn.look_up("get_menu", {"restaurant_id": place}, wishes, skip=in_cart)
    # One of each kind, and not five sizes of the same.
    kinds = {base_name(dish["name"]): dish for dish in reversed(_best_first(menu["dishes"]))}
    for line in instead:
        kinds.pop(base_name(line["name"]), None)
    where = {"restaurant_id": place, "restaurant_name": name}
    if not kinds:
        turn.say(f"{name} has nothing else that fits you.")
        await go_back(turn)
        return True
    turn.show_cards([dish | where for dish in _best_first(kinds.values())])
    turn.let_them_choose({x["dish_id"]: 0 for x in instead}, these=f"Here is more from {name}.")
    return True


def _best_first(dishes) -> list[dict]:
    return sorted(dishes, key=lambda dish: (-dish["rating"], dish["dish_id"]))


async def _about_the_place(turn: Turn) -> bool:
    """ "Is the restaurant good?" """
    ids = list(dict.fromkeys(dish["restaurant_id"] for dish in _in_view(turn)))
    if not ids:
        return False
    for place in map(menus.current().restaurant, ids[:3]):
        turn.say(
            f"{place.name} cooks {place.cuisine} food, is rated {place.rating} of 5 and is open "
            f"{place.open_hours}."
        )
    await go_back(turn)
    return True


async def _say_why_this(turn: Turn, lines: tuple[dict, ...]) -> bool:
    """ "Why this one?" """
    shown = {dish["dish_id"]: dish for dish in turn.memory.on_screen}
    asked = [shown[x["dish_id"]] for x in lines or turn.cart["items"] if x["dish_id"] in shown]
    picked = asked or (not lines and turn.memory.on_screen[:1])
    if picked:
        turn.say(speak.why_picked(picked, picked[0]["restaurant_name"]))
    elif lines:
        contents.tell_about(turn, lines)
    else:
        return False
    await go_back(turn, lines)
    return True


async def _who_is_open(turn: Turn) -> None:
    here = menus.current().in_city(turn.user.city)
    now_open = [place for place in here if place.is_open]
    turn.say(f"{len(now_open)} of {len(here)} restaurants in {turn.user.city} are open now.")
    await go_back(turn)
