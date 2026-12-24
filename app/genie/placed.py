"""What people say about orders that they have placed: where is it, what was in it, the same again,
cancel it."""

from datetime import datetime

from app import db
from app.core import clock, orders, wording
from app.core.orders import FINISHED
from app.core.views import OrderStatus, OrderView, rupees
from app.genie import contents, speak
from app.genie.memory import A_WHILE_AGO, Waiting
from app.genie.tools import Refused
from app.genie.turn import Turn

_SHOWN = 3  # past orders in one answer


async def _latest(turn: Turn, limit: int = 5) -> list[OrderView]:
    async with db.transaction() as session:
        return await orders.list_orders(session, turn.user, limit=limit)


async def _find(turn: Turn, order_id: str = "") -> dict:
    return await turn.tools.call("track_order", **({"order_id": order_id} if order_id else {}))


def _in_words(order: dict) -> str:
    dishes = speak.listed(f"{line['quantity']} x {line['name']}" for line in order["items"])
    return f"{dishes} from {order['restaurant_name']} for {rupees(order['total'])}"


async def track(turn: Turn, order_id: str = "") -> None:
    latest = [] if order_id or turn.just_ordered else await _latest(turn)
    on_its_way = any(order.status not in FINISHED for order in latest)
    looks_ahead = not (order_id or turn.just_ordered or on_its_way)
    if looks_ahead and turn.cart["items"]:  # "When will it come?", before they have said yes
        turn.say("Your order is not placed yet.")
        await turn.show_order()
        return
    if looks_ahead and turn.waits_for("add", "card", "meal"):
        await _how_long(turn)
        return
    order = await _find(turn, order_id)
    turn.order_is(order)
    if latest and not on_its_way and clock.now() - latest[0].placed_at > A_WHILE_AGO:
        turn.say(f"Nothing is on its way right now. Your last order was {_in_words(order)}.")
    else:
        turn.say(order["message"])


async def is_placed_already(turn: Turn) -> None:
    """ "Send it", said about the last order."""
    if not (cancelled := was_cancelled(turn)):
        turn.say("That order is placed already.")
    await track(turn)
    if cancelled:
        _offer_it_again(turn)


def was_cancelled(turn: Turn) -> bool:
    return turn.last_order["status"] == OrderStatus.CANCELLED


def _offer_it_again(turn: Turn) -> None:
    turn.ask(
        "Would you like the last one again?",
        ["My last order again", "Something else"],
        Waiting(kind="again"),
    )


async def _how_long(turn: Turn) -> None:
    """ "How long does it take?", about what is on the screen."""
    if turn.waits_for("meal"):
        await contents.tell_all(turn)
        return
    cards = turn.memory.on_screen
    cards = [d for d in cards if d["dish_id"] in turn.waiting.dishes] or cards[:4]
    times = [f"{dish['name']} takes about {dish['eta_minutes']} minutes" for dish in cards]
    turn.say(f"{speak.listed(dict.fromkeys(times))}.")
    await contents.back_to_the_question(turn, contents.dishes_of(d["dish_id"] for d in cards))


async def tell_the_last(turn: Turn) -> None:
    """ "What was in my last order?" """
    order = await _find(turn)
    turn.order_is(order)
    turn.say(f"That was {_in_words(order)}.")
    turn.say(order["message"])


async def tell_the_total(turn: Turn) -> None:
    """ "How much was it?", right after they have placed it."""
    order = await _find(turn)
    turn.order_is(order)
    turn.say(f"The total was {rupees(order['total'])}, with nothing on top.")


async def list_them(turn: Turn) -> bool:
    """False if there are none."""
    latest = [order.model_dump(mode="json") for order in await _latest(turn, _SHOWN)]
    if not latest:
        turn.say("You have not ordered anything yet.")
        return False
    turn.say("Your last orders:" if len(latest) > 1 else "Your last order:")
    for order in latest:
        day = _day(order["placed_at"])
        status = {OrderStatus.DELIVERED: "", OrderStatus.CANCELLED: ", cancelled"}
        turn.say(f"{day}: {_in_words(order)}{status.get(order['status'], ', on its way')}.")
    if latest[0]["status"] in FINISHED:
        _offer_it_again(turn)
    return True


def _day(placed_at: str) -> str:
    at = datetime.fromisoformat(placed_at).astimezone(clock.INDIA)
    days = (clock.now().astimezone(clock.INDIA).date() - at.date()).days
    return {0: "Today", 1: "Yesterday"}.get(days, f"{at.day} {at:%B}")


async def again(turn: Turn) -> None:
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
    past = await _latest(turn, limit=20)
    came = (order for order in past if order.status is not OrderStatus.CANCELLED)
    return next(came, past[0]).model_dump()


# --- Cancelling ---


async def ask_to_cancel(turn: Turn) -> None:
    """For "stop that thing I ordered", which is not clear enough to just do it."""
    active = await _can_be_cancelled(turn)
    if len(active) != 1:
        await cancel(turn)
        return
    order = active[0]
    turn.order_is(order.model_dump(mode="json"))
    turn.ask(
        f"Shall I cancel order {order.order_id} from {order.restaurant_name}?",
        ["Yes, cancel it", "No, keep it"],
        Waiting(kind="cancel", order_id=order.order_id),
    )


async def ask_about_an_earlier_one(turn: Turn) -> bool:
    """ "Cancel my order", said to a preview. False if no other order can be meant."""
    active = await _can_be_cancelled(turn)
    if not active:
        return False
    turn.say("Okay, I won't place this one.")
    if len(active) == 1:
        turn.say("But there is an order on its way.")
    await ask_to_cancel(turn)
    return True


async def _can_be_cancelled(turn: Turn) -> list[OrderView]:
    return [order for order in await _latest(turn) if order.can_cancel]


async def cancel(turn: Turn, order_id: str = "") -> bool:
    """False if nothing was cancelled."""
    active = await _can_be_cancelled(turn)
    if len(active) > 1 and not order_id:
        turn.ask(
            "You have more than one order that can still be cancelled. Which one?",
            [f"Cancel {o.order_id} from {o.restaurant_name}" for o in active[:4]],
        )
        return False
    if not (active or order_id or turn.just_ordered) and turn.cart["items"]:
        turn.say("Nothing is ordered yet, and your cart stays as it is.")
        await turn.show_order()
        return False
    order = await _find(turn, order_id or (active[0].order_id if active else ""))
    in_time = order["can_cancel"]
    if in_time:
        order = await turn.tools.call("cancel_order", order_id=order["order_id"])
        turn.say(f"Order {order['order_id']} from {order['restaurant_name']} is cancelled.")
    elif order["status"] == "CANCELLED":
        turn.say("That order is already cancelled.")
    else:
        turn.say(f"It's too late to cancel that one. {order['message']}")
    turn.order_is(order)
    return in_time


async def ask_to_change(turn: Turn) -> None:
    """ "Make it two", right after they have placed the order. The kitchen has it already, so it
    can only be cancelled and placed again."""
    order = await _find(turn)
    turn.order_is(order)
    if not order["can_cancel"]:
        turn.say(f"That order can't be changed any more. {order['message']}")
        return
    turn.ask(
        f"{order['restaurant_name']} has your order already. Shall I cancel it and put the food "
        "back into your cart, so that I can change it?",
        ["Yes, cancel it", "No, keep it"],
        Waiting(
            kind="cancel",
            order_id=order["order_id"],
            dishes={line["dish_id"]: line["quantity"] for line in order["items"]},
            words=turn.said,
        ),
    )
