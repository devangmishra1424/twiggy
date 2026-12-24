"""Messages with one clear meaning, which need no model: a yes, a no, "make it two", "where is my
order"."""

import re
from collections.abc import Iterable, Iterator

from app import db
from app.core import catalog, diet, menus
from app.core.match import named_places
from app.core.recommend import base_name, meal_now
from app.core.views import rupees
from app.core.wishes import JAIN_AVOIDS, Wishes, tokens
from app.genie import contents, listen, loop, named, phrases, placed, portions, sharing, speak
from app.genie.memory import Waiting
from app.genie.phrases import Command
from app.genie.swap import swap
from app.genie.turn import Turn

_HELLO = re.compile(r"^\W*(?:hi+|hello|hey+|namaste|good (?:morning|afternoon|evening))\b")
# These are about something that is there already.
_CHANGES = {"quantity", "more", "less", "times", "size", "swap", "remove", "keep", "fine"}
_ABOUT_AN_ORDER = _CHANGES | {"how_many", "instead", "change", "several"}
_QUESTIONS = {"ask", "describe", "why"}
_NEEDS_FOOD = {"more", "less", "times", "how_many", "size", "why", "place", "change"}
_MOST_PARTS = 12  # of a message, as reading each of them takes time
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
            turn.say("Okay, nothing is ordered. Your cart stays as it is. What should I change?")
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
        case _:
            turn.memory.last_request = ""
            left = "I left your cart as it is" if turn.cart["items"] else "I didn't add it"
            turn.say(f"Okay, {left}. What would you like instead?")


def find(turn: Turn) -> Command | None:
    if order := re.search(r"\bORD-[0-9A-F]{8}\b", turn.said.upper()):
        return Command("cancel" if "cancel" in turn.said.lower() else "track", words=order[0])
    # The second "yes" of someone who tapped twice comes after the order was placed.
    if turn.just_ordered and listen.says_yes(turn.said):
        return Command("track")
    said, on_screen = turn.said.lower(), [d["name"].lower() for d in turn.memory.on_screen]
    in_cart = {line["name"].lower() for line in turn.cart["items"]}
    if said in on_screen and not (turn.waits_for("quantity") and said in in_cart):
        return Command("pick", number=1 + on_screen.index(said))
    choosing = turn.waits_for("card", "meal")
    if about := _about_their_dishes(turn, choosing):
        return about
    command = phrases.read_command(turn.said, choosing=choosing, ordering=turn.waits_for("order"))
    if command and command.kind == "remove" and not _dishes_only(command.words):
        command = None
    if command is None and 1 < len(phrases.parts(turn.said)) <= _MOST_PARTS:
        if _changes_in(turn)[0]:
            return Command("several")
    by_name = choosing and (command is None or command.kind == "size")  # "the large one"
    if by_name and (name := phrases.chosen(said, on_screen)):
        return Command("pick", number=1 + on_screen.index(name))
    return command


def _about_their_dishes(turn: Turn, choosing: bool) -> Command | None:
    """ "Take the dal out", or "make the second one two", with dishes from the cart. For an order
    that is just placed, this finds out whether they want to change it."""
    lines = _their_dishes(turn)
    # "How much is the large dal?" is about a card, if they have one with this name.
    on_cards = choosing and any(named.readings(turn.said, turn.memory.on_screen, by_place=False))
    for command in _about(turn.said, lines, choosing):
        if command.kind == "name" or (on_cards and command.kind not in ("remove", "less")):
            continue
        if command.kind == "keep" and turn.waits_for("quantity", "add"):  # "just the dal"
            continue
        if command.kind == "remove" and len(command.lines) == len(lines) > 1:
            return command if command.unclear else command._replace(kind="empty")
        return command
    return None


def _their_dishes(turn: Turn) -> list[dict]:
    return turn.cart["items"] or (turn.last_order or {}).get("items", [])


def _about(said: str, lines: list[dict], choosing: bool = False) -> Iterator[Command]:
    for meant in named.readings(said, lines, by_place=not choosing):
        if command := phrases.read_about(meant.sentence, meant.is_definite):
            yield command._replace(
                lines=tuple(meant.lines), unclear=tuple(meant.unclear), said=said
            )


def _changes_in(turn: Turn) -> tuple[list[Command], list[str]]:
    """ "Take the dal out and make the paneer two" is two changes to the cart. This returns them,
    and the parts of the message that are something else."""
    lines, choosing = _their_dishes(turn), turn.waits_for("card", "meal")
    parts, changes, rest = [], [], []
    for part in phrases.parts(turn.said):
        if parts and any(command.kind == "name" for command in _about(part, lines, choosing)):
            parts[-1] += f" and {part}"  # "remove the dal and the paneer"
        else:
            parts.append(part)
    for part in parts:
        command = next(_about(part, lines, choosing), None) or phrases.read_command(part)
        # "Make it two" is clear if there is only one dish, and "double it" always is.
        clear = command and (command.lines or command.kind == "times" or len(lines) == 1)
        if clear and command.kind in _CHANGES and not (command.words and command.kind == "remove"):
            changes.append(command._replace(said=part))
        else:
            rest.append(part)
    return changes, rest


async def _one_by_one(turn: Turn) -> bool:
    """Does what is clear, and shows the order once, after the last of it. False if the message
    has more in it than that. The rest is their message then."""
    changes, rest = _changes_in(turn)
    for n, change in enumerate(changes):
        if change.unclear:
            before, after = [x.said for x in changes[:n]], [x.said for x in changes[n + 1 :]]
            _ask_which(turn, [" and ".join([*before, x, *after, *rest]) for x in change.unclear])
            return True
    for n, change in enumerate(changes, start=1):
        ids = {line["dish_id"] for line in change.lines}
        turn.goes_on = n < len(changes) or bool(rest)
        turn.said = change.said
        turn.read(change.said)
        there = tuple(line for line in turn.cart["items"] if line["dish_id"] in ids)
        if there or not ids:
            await run(turn, change._replace(lines=there))
    turn.goes_on = False
    if not rest or turn.finished:
        return True
    turn.go_on_with(" and ".join(rest))
    command = find(turn)
    return command is not None and await run(turn, command)


def _ask_which(turn: Turn, messages: Iterable[str]) -> None:
    """A tap says all of it again, with the full name of the dish."""
    turn.ask("Which one?", [text[:1].upper() + text[1:] for text in messages][:4])


async def run(turn: Turn, command: Command) -> bool:
    """False if it turns out not to be that simple."""
    lines, waiting = turn.cart["items"], turn.waiting
    match command.kind:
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
            no(turn, Waiting(kind="order"))
        case "cancel":
            await placed.cancel(turn, command.words)
        case "may_cancel" if waiting and not (turn.waits_for("cancel") or turn.just_ordered):
            if waiting.is_open:
                turn.ask("Okay. What would you like instead?", ["Something else", "Surprise me"])
            else:
                no(turn, waiting)
        case "may_cancel":
            await placed.ask_to_cancel(turn)

        case kind if kind in _ABOUT_AN_ORDER and turn.just_ordered and not lines:
            await placed.ask_to_change(turn)
        case kind if command.unclear and kind not in _QUESTIONS:
            _ask_which(turn, command.unclear)
        case "several":
            return await _one_by_one(turn)
        case "fine":
            await turn.show_order()
        case "ask":
            contents.tell_about(turn, command.lines)
            await go_back(turn)
        case "describe":
            if not await loop.run(turn):
                contents.tell_about(turn, command.lines)
                await go_back(turn)
            await turn.finish()

        # The cart
        case kind if kind in _NEEDS_FOOD and not _in_view(turn):
            await ask_what(turn)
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
            await ask_what(turn)
        case "empty":
            await turn.take_out(line["dish_id"] for line in lines)
            if turn.for_friends:
                turn.say("Your friends' dishes went, too. Say undo to get everything back.")
            await turn.finish()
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
        case "swap" if lines:
            return await swap(turn, command.lines)
        case "instead":
            await _show_a_menu(turn, command.lines)

        # Other dishes
        case "others" if lines or turn.memory.last_request or turn.memory.on_screen:
            await show_others(turn)
        case "pick" if turn.memory.on_screen:
            await _pick(turn, command.number)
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
        await ask_what(turn)


async def go_back(turn: Turn) -> None:
    """After an answer in between, to what they were doing."""
    if turn.waits_for("add", "card") or (turn.waits_for("meal") and turn.memory.plan.meals):
        dishes = turn.waiting.dishes or [dish["dish_id"] for dish in turn.memory.on_screen]
        await contents.back_to_the_question(turn, contents.dishes_of(dishes))
    elif turn.cart["items"]:
        await turn.show_order()
    elif turn.just_ordered:
        await placed.track(turn)
    else:
        await ask_what(turn)


async def _pick(turn: Turn, number: int) -> None:
    """ "The second one", of the cards on the screen."""
    shown, lines = turn.memory.on_screen, turn.cart["items"]
    if number > len(shown):
        turn.say(f"I only showed {len(shown)}. Which one do you mean?")
        return
    dish = shown[number - 1 if number > 0 else -1]
    count = turn.wanted().portions_of(dish["name"])
    old = [line for line in lines if line["dish_id"] in _replaced_by_a_pick(turn)]
    if old and not turn.only_an_idea:
        await turn.exchange(old[0], dish["dish_id"], turn.wishes.people or 0)
        turn.say(f"I took {old[0]['name']} out.")
    else:
        if turn.only_an_idea:  # they choose for themselves
            await turn.take_out(line["dish_id"] for line in lines)
        await turn.add_all({dish["dish_id"]: count})
    turn.their_choice = True
    await turn.finish(show_order=True)


def _replaced_by_a_pick(turn: Turn) -> dict[str, int]:
    """The dish that they want something else for. "The second one as well" replaces nothing."""
    if not turn.waits_for("card") or listen.ALSO.search(turn.said.lower()):
        return {}
    return turn.waiting.dishes


_SEEN_ALL = "You have seen everything that fits."
_IN_WORDS = {"Desserts": "desserts", "Biryani": "biryanis", "Healthy": "healthy dishes"}


async def show_others(turn: Turn) -> None:
    """ "Something else": the same request, without the dishes they have seen already."""
    seen, request = list(turn.memory.seen), turn.memory.last_request
    lines, instead = turn.cart["items"], _replaced_by_a_pick(turn)
    if turn.waits_for("order") and len(lines) == 1:  # "Shall I place it?" "Something else"
        instead = {lines[0]["dish_id"]: 0}
    these = "Here is what fits best."
    place = named_places(request, menus.current().restaurants)
    here = [r.id for r in place.places if r.city == turn.user.city and r.is_open]
    if here:
        menu = {"restaurant_id": here[0], "query": place.rest}
        found = (await turn.find("get_menu", menu, skip=seen))["dishes"]
    else:
        again = {"query": request, "limit": 20, **_limits_of(turn)}
        found = (await turn.find("search_restaurants", again, skip=seen))["restaurants"]
        # They saw every kadai paneer. If nothing has to stay in the cart, any restaurant will do.
        any_place = turn.only_an_idea or instead or not lines
        if not found and any_place and (kitchen := _kitchen_in_view(turn)):
            kind = catalog.understand(request).diet or "nonveg"
            only = "" if kind == "nonveg" else f", only {diet.DIET_NAMES[kind].lower()}"
            again["query"] = f"{kitchen}{only}"
            found = (await turn.find("search_restaurants", again, skip=seen))["restaurants"]
            these = f"{_SEEN_ALL} Here are other {_IN_WORDS.get(kitchen, kitchen + ' dishes')}."
    if found:
        if turn.only_an_idea:
            instead = None
            await turn.take_out(line["dish_id"] for line in lines)
        turn.let_them_choose(instead, these)
        return
    turn.say(_SEEN_ALL)
    await (turn.show_order() if turn.cart["items"] else ask_what(turn))


def _kitchen_in_view(turn: Turn) -> str | None:
    """The cuisine of what is in the cart or on the screen."""
    for dish in [turn.cart, *turn.memory.on_screen]:
        if dish["restaurant_id"]:
            return menus.current().restaurant(dish["restaurant_id"]).cuisine
    return None


def _limits_of(turn: Turn) -> dict:
    """What a dish may cost and so on. "For 3 under 900" leaves 300 for each."""
    wishes, limit = catalog.understand(turn.memory.last_request), turn.memory.limit
    limits = {
        "max_price": limit // turn.wanted().in_all if limit else wishes.max_price,
        "max_eta_minutes": wishes.max_eta_minutes,
        "min_rating": wishes.min_rating,
        "min_spice_level": wishes.min_spice_level,
        "max_spice_level": turn.most_spice,
    }
    return {name: said for name, said in limits.items() if said is not None}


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


async def ask_what(turn: Turn) -> None:
    if _HELLO.search(turn.said.lower()):
        turn.say("Hi! I find food that suits you, fill your cart and order once you say yes.")
    async with db.transaction() as session:
        cuisines = await catalog.cuisines_for(session, turn.user)
    people = turn.wishes.people or 1  # "dinner for four"
    usual = ["My usual"] if turn.usual and people == 1 else []
    turn.ask(
        "What do you feel like?",
        [
            *usual,
            *cuisines[: 3 - len(usual)],
            "Surprise me" if people == 1 else "A mix for everyone",
        ],
        Waiting(kind="quantity", quantity=people) if people > 1 else None,
    )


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
            await ask_what(turn)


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
        await ask_what(turn)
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
    cards = {dish["dish_id"]: dish for dish in turn.memory.on_screen}
    asked = [cards[x["dish_id"]] for x in lines or turn.cart["items"] if x["dish_id"] in cards]
    picked = asked or (not lines and turn.memory.on_screen[:1])
    if picked:
        turn.say(speak.why_picked(picked, picked[0]["restaurant_name"]))
    elif lines:
        contents.tell_about(turn, lines)
    else:
        return False
    await go_back(turn)
    return True


async def _who_is_open(turn: Turn) -> None:
    here = menus.current().in_city(turn.user.city)
    now_open = [place for place in here if place.is_open]
    turn.say(f"{len(now_open)} of {len(here)} restaurants in {turn.user.city} are open now.")
    await go_back(turn)
