"""Messages with one clear meaning, which need no model: a yes, a no, "make it two", "where is my
order"."""

import re

from app import db
from app.core import catalog, diet, menus, orders, wording
from app.core.cart import MAX_QUANTITY
from app.core.match import named_places
from app.core.views import OrderStatus, OrderView, rupees
from app.core.wishes import JAIN_AVOIDS
from app.genie import listen, speak
from app.genie.listen import Command
from app.genie.memory import Waiting
from app.genie.swap import swap
from app.genie.tools import Refused
from app.genie.turn import Turn

_HELLO = re.compile(r"\b(?:hi+|hello|hey+|namaste|help|who are you|what (?:can|do) you do)\b")


async def yes(turn: Turn, waiting: Waiting) -> None:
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
            await _cancel(turn, waiting.order_id)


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
        case _:
            turn.memory.last_request = ""
            left = "I left your cart as it is" if turn.cart["items"] else "I didn't add it"
            turn.say(f"Okay, {left}. What would you like instead?")


def find(turn: Turn) -> Command | None:
    if named := re.search(r"\bORD-[0-9A-F]{8}\b", turn.said.upper()):
        return Command("cancel" if "cancel" in turn.said.lower() else "track", words=named[0])
    # The second "yes" of someone who tapped twice comes after the order was placed.
    if turn.just_ordered and listen.says_yes(turn.said):
        return Command("track")
    said, on_screen = turn.said.lower(), [d["name"].lower() for d in turn.memory.on_screen]
    in_cart = {line["name"].lower() for line in turn.cart["items"]}
    if said in on_screen and not (turn.waits_for("quantity") and said in in_cart):
        return Command("pick", number=1 + on_screen.index(said))
    choosing = turn.waits_for("card", "meal")
    command = listen.read_command(turn.said, choosing=choosing)
    if choosing and not command and (name := listen.chosen(said, on_screen)):
        return Command("pick", number=1 + on_screen.index(name))
    return command


async def run(turn: Turn, command: Command) -> bool:
    """False if it turns out not to be that simple."""
    lines = turn.cart["items"]
    match command.kind:
        case "thanks":
            turn.say("You're welcome!")
            if turn.waits_for("order"):
                turn.say("Your order is not placed yet.")
                await turn.show_order()
        case "track":
            order = await _find_order(turn, command.words)
            turn.order_is(order)
            if re.search(r"\bwhat\b", turn.said.lower()):  # "What was in my last order?"
                dishes = speak.listed(f"{i['quantity']} x {i['name']}" for i in order["items"])
                place, total = order["restaurant_name"], rupees(order["total"])
                turn.say(f"That was {dishes} from {place} for {total}.")
            turn.say(order["message"])
        case "cancel" if turn.waits_for("order"):
            no(turn, Waiting(kind="order"))
        case "cancel":
            await _cancel(turn, command.words)
        case "cart" if lines:
            turn.say(f"Your cart from {turn.cart['restaurant_name']}:")
            await turn.show_order()
        case "checkout" if lines:
            await turn.show_order()
        case "cart" | "checkout" | "empty" if not lines:
            turn.say("Your cart is empty.")
            await ask_what(turn)
        case "empty":
            await turn.take_out(line["dish_id"] for line in lines)
            await turn.finish()
        case "remove" if named := turn.in_cart(command.words):
            if len(named) > 1:
                turn.ask("Which one?", [f"Remove {line['name']}" for line in named[:4]])
                return True
            await turn.take_out([named[0]["dish_id"]])
            await turn.finish(show_order=True)
        case "remove" if lines and _is_a_dish(command.words):
            turn.say(f"I don't see {command.words} in your cart.")
            await turn.show_order()
        case "quantity" | "one_more":
            await _how_many(turn, command)
        case "again" if turn.last_order or turn.usual:
            await _order_again(turn)
        case "swap" if lines:
            return await swap(turn)
        case "others" if turn.memory.last_request or turn.memory.on_screen:
            await show_others(turn)
        case "pick" if turn.memory.on_screen:
            shown = turn.memory.on_screen
            if command.number > len(shown):
                turn.say(f"I only showed {len(shown)}. Which one do you mean?")
                return True
            dish = shown[command.number - 1 if command.number > 0 else -1]
            portions = turn.wanted().portions_of(dish["name"])
            old = [line for line in lines if line["dish_id"] in _replaced_by_a_pick(turn)]
            if turn.only_an_idea:  # they choose for themselves
                await turn.take_out(line["dish_id"] for line in lines)
            elif old:
                portions = turn.wishes.people or old[0]["quantity"]
                await turn.take_out([old[0]["dish_id"]])
                turn.say(f"I took {old[0]['name']} out.")
            turn.their_choice = True
            await turn.add_all({dish["dish_id"]: portions})
            await turn.finish(show_order=True)
        case _:
            return False
    return True


async def _order_again(turn: Turn) -> None:
    """ "The same as last time": every dish of the last order, and as many of each."""
    order = turn.last_order or await _last_that_came(turn)
    if turn.only_an_idea:
        await turn.take_out(line["dish_id"] for line in turn.cart["items"])
    turn.their_choice = True
    refused = []
    for line in order["items"]:
        try:
            await turn.change_cart(line["dish_id"], line["quantity"], "set")
        except Refused as refusal:
            if refusal.code != "DIFFERENT_RESTAURANT":  # that one becomes a question
                refused.append(wording.for_person(refusal.message))
    for reason in dict.fromkeys(refused):
        turn.say(reason)
    if len(refused) == len(order["items"]):
        turn.ask("What would you like instead?", [])
        return
    await turn.finish(show_order=True)


async def _last_that_came(turn: Turn) -> dict:
    async with db.transaction() as session:
        past = await orders.list_orders(session, turn.user)
    came = (order for order in past if order.status is not OrderStatus.CANCELLED)
    return next(came, past[0]).model_dump()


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


def _is_a_dish(words: str) -> bool:
    """Not true for "the egg" or "onions". Someone who wants those out may not be able to eat
    them, so that is a rule for all dishes."""
    return any(
        " " in dish or not (diet.allergens_named(dish) or dish in JAIN_AVOIDS)
        for dish in catalog.understand(words).dishes
    )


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


async def _how_many(turn: Turn, command: Command) -> None:
    lines = turn.cart["items"]
    if len(lines) != 1:
        number = command.number or 1
        shown = [line["name"] for line in lines or turn.memory.on_screen]
        turn.ask(
            f"{number} of what?" if number > 1 else "One more of what?",
            list(dict.fromkeys(shown))[:4],
            Waiting(kind="quantity", quantity=number),
        )
        return
    turn.their_choice = True
    if command.number > MAX_QUANTITY:
        turn.say(f"I can order up to {MAX_QUANTITY} portions of one dish.")
    elif command.kind == "one_more":
        await turn.change_cart(lines[0]["dish_id"], 1)
    else:
        await turn.change_cart(lines[0]["dish_id"], command.number, "set")
    await turn.finish(show_order=True)


async def _find_order(turn: Turn, order_id: str) -> dict:
    return await turn.tools.call("track_order", **({"order_id": order_id} if order_id else {}))


async def ask_to_cancel(turn: Turn) -> None:
    """For "stop that thing I ordered", which is not clear enough to just do it."""
    active = await _can_be_cancelled(turn)
    if len(active) != 1:
        await _cancel(turn, "")
        return
    order = active[0]
    turn.ask(
        f"Shall I cancel order {order.order_id} from {order.restaurant_name}?",
        ["Yes, cancel it", "No, keep it"],
        Waiting(kind="cancel", order_id=order.order_id),
    )


async def _can_be_cancelled(turn: Turn) -> list[OrderView]:
    async with db.transaction() as session:
        latest = await orders.list_orders(session, turn.user, limit=5)
    return [order for order in latest if order.can_cancel]


async def _cancel(turn: Turn, order_id: str) -> None:
    active = await _can_be_cancelled(turn)
    if len(active) > 1 and not order_id:
        turn.ask(
            "You have more than one order that can still be cancelled. Which one?",
            [f"Cancel {o.order_id} from {o.restaurant_name}" for o in active[:4]],
        )
        return
    order = await _find_order(turn, order_id or (active[0].order_id if active else ""))
    if order["can_cancel"]:
        order = await turn.tools.call("cancel_order", order_id=order["order_id"])
        turn.say(f"Order {order['order_id']} from {order['restaurant_name']} is cancelled.")
    elif order["status"] == "CANCELLED":
        turn.say("That order is already cancelled.")
    else:
        turn.say(f"It's too late to cancel that one. {order['message']}")
    turn.order_is(order)
