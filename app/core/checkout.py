"""Preview, confirm, order.

An order needs a confirmation id, and only `preview` creates one. This lives in code because a
prompt is a request, not a rule: a model can be talked out of asking, or can invent a "yes".
It can't invent a database row.

A confirmation is refused when it is unknown, belongs to someone else, has expired, was already
used, or no longer matches the cart, the prices or the address the user was shown.

An order above ₹2,000 takes two rounds of preview and yes. The first yes orders nothing. It is only
remembered, and the next preview then gives an id that works. A "the user is sure" flag would be
weaker: a model could set it on the first try.

An order over the user's usual budget takes one yes, but the preview says by how much it is over,
right before the question.
"""

import secrets
from collections.abc import Iterable
from datetime import datetime, timedelta

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core import clock, diet, eta, together
from app.core.cart import (
    allergens_in,
    cart_line,
    check_orderable,
    empty_cart,
    load_items,
    lock_cart,
    over_budget_by,
)
from app.core.catalog import get_restaurant
from app.core.errors import RuleError
from app.core.orders import order_view
from app.core.views import PlaceOrderResult, Preview, rupees
from app.models import Cart, CartItem, Confirmation, Dish, Order, OrderItem, Restaurant, User


async def preview(session: AsyncSession, user: User, max_total: int | None = None) -> Preview:
    """Check the whole cart again and issue a confirmation id for exactly this order.

    `max_total` is a limit the user named for this order. It is firm, unlike the usual budget in
    their profile.
    """
    cart = await lock_cart(session, user)
    items, restaurant = await _checked_items(session, user, cart)
    total = _total(items)
    if max_total and total > max_total:
        raise RuleError(
            "OVER_LIMIT",
            f"The cart costs {rupees(total)}, which is {rupees(total - max_total)} over the "
            f"{rupees(max_total)} limit the user set for this order. No confirmation id was "
            "issued. Swap or remove a dish, or ask the user if they want to raise the limit.",
        )
    second_check = _is_large(total) and await _said_yes_once(session, user, cart, total)
    confirmation = _new_confirmation(user, cart, total, step=2 if second_check else 1)
    session.add(confirmation)

    lines = [cart_line(i) for i in items]
    contains = allergens_in(items)
    minutes = _prep(i.dish for i in items) + _travel(user, restaurant)
    over = over_budget_by(user, total)
    remarks = [f"above {rupees(get_settings().high_value_rupees)}"] if _is_large(total) else []
    if over:
        remarks.append(f"{rupees(over)} over the usual {rupees(user.budget)} budget")
    question = "Are you sure you want to" if second_check else "Shall I"
    summary = [
        f"{', '.join(f'{i.quantity} x {i.name} ({rupees(i.line_total)})' for i in lines)} "
        f"from {restaurant.name}. Total {rupees(total)}.",
        f"That is {' and '.join(remarks)}." if remarks else "",
        f"Contains {diet.in_words(contains)}." if contains else "",
        f"Delivery to {user.address} in about {minutes} minutes.",
        f"{question} place this order?",
    ]
    return Preview(
        confirmation_id=confirmation.id,
        expires_at=confirmation.expires_at,
        restaurant_id=restaurant.id,
        restaurant_name=restaurant.name,
        items=lines,
        total=total,
        contains=contains,
        delivery_address=user.address,
        eta_minutes=minutes,
        over_budget_by=over,
        needs_second_yes=_is_large(total),
        is_second_check=second_check,
        summary=" ".join(filter(None, summary)),
    )


async def place(session: AsyncSession, user: User, confirmation_id: str) -> PlaceOrderResult:
    """Spend a confirmation. For a large order, a first yes is not enough."""
    cart = await lock_cart(session, user)
    confirmation = await _valid_confirmation(session, user, cart, confirmation_id)
    items, restaurant = await _checked_items(session, user, cart)
    total = _total(items)
    if total != confirmation.total:
        raise _changed("The price has changed")

    confirmation.used_at = clock.now()

    if _is_large(total) and confirmation.step == 1:
        limit = rupees(get_settings().high_value_rupees)
        return PlaceOrderResult(
            status="needs_second_yes",
            message=f"Not ordered yet. {rupees(total)} is above {limit}, so the user has to say "
            "yes twice. Call preview_order again, show them the result and ask if they are sure. "
            "Use the new confirmation id only after that second yes.",
        )

    order = _new_order(user, restaurant, [(i.dish, i.quantity) for i in items], confirmation)
    order.restaurant = restaurant
    session.add(order)
    await session.flush()
    await together.is_ordered(session, user, order)
    await empty_cart(session, cart)
    view = order_view(order)
    return PlaceOrderResult(
        status="placed",
        order_id=order.id,
        message=f"Order {order.id} is placed. It should arrive in about {view.eta_minutes} "
        "minutes. Use track_order to follow it.",
        order=view,
    )


async def add_past_order(
    session: AsyncSession, user: User, restaurant: Restaurant, dishes: list[Dish], at: datetime
) -> None:
    """Something that one of our sample people had before they came here. See guests.py."""
    nothing = Cart(user_id=user.id, version=0)
    confirmation = _new_confirmation(user, nothing, sum(d.price for d in dishes), step=1)
    confirmation.created_at = confirmation.expires_at = confirmation.used_at = at
    session.add(confirmation)
    await session.flush()
    order = _new_order(user, restaurant, [(dish, 1) for dish in dishes], confirmation)
    order.placed_at = at
    session.add(order)
    await session.flush()


def _new_order(
    user: User, restaurant: Restaurant, lines: list[tuple[Dish, int]], confirmation: Confirmation
) -> Order:
    return Order(
        id=f"ORD-{secrets.token_hex(4).upper()}",
        user_id=user.id,
        restaurant_id=restaurant.id,
        confirmation_id=confirmation.id,
        total=confirmation.total,
        address=user.address,
        prep_minutes=_prep(dish for dish, _ in lines),
        travel_minutes=_travel(user, restaurant),
        placed_at=clock.now(),
        cancelled_at=None,
        items=[
            OrderItem(
                dish_id=dish.id,
                name=dish.name,
                veg_type=dish.veg_type,
                unit_price=dish.price,
                quantity=quantity,
            )
            for dish, quantity in lines
        ],
    )


def _is_large(total: int) -> bool:
    return total > get_settings().high_value_rupees


async def _said_yes_once(session: AsyncSession, user: User, cart: Cart, total: int) -> bool:
    """Whether the user has just confirmed this same order, and was asked to confirm it again.

    A placed order empties the cart, which changes its version. So a used confirmation for the
    current version can only be a first yes.
    """
    recently = clock.now() - timedelta(seconds=get_settings().confirmation_ttl_seconds)
    first_yes = exists().where(
        Confirmation.user_id == user.id,
        Confirmation.cart_version == cart.version,
        Confirmation.total == total,
        Confirmation.address == user.address,
        Confirmation.used_at > recently,
    )
    return bool(await session.scalar(select(first_yes)))


async def _checked_items(
    session: AsyncSession, user: User, cart: Cart
) -> tuple[list[CartItem], Restaurant]:
    """Nothing is trusted from earlier: the profile or the menu may have changed since."""
    items = await load_items(session, user)
    if not items:
        raise RuleError("EMPTY_CART", "The cart is empty. Add a dish first.")
    restaurant = await get_restaurant(session, items[0].dish.restaurant_id)
    for item in items:
        check_orderable(user, item.dish, restaurant)
    return items, restaurant


async def _valid_confirmation(
    session: AsyncSession, user: User, cart: Cart, confirmation_id: str
) -> Confirmation:
    confirmation = (
        await session.scalars(
            select(Confirmation).where(
                Confirmation.id == confirmation_id.strip(), Confirmation.user_id == user.id
            )
        )
    ).one_or_none()
    if confirmation is None:
        raise RuleError(
            "INVALID_CONFIRMATION",
            "That is not a valid confirmation id. Call preview_order, show the user the result, "
            "and use the id it returns once they say yes.",
        )
    if confirmation.used_at is not None:
        # A client that lost our reply will try again. It needs to know that the order exists,
        # and must not get a second one.
        order_id = await session.scalar(
            select(Order.id).where(Order.confirmation_id == confirmation.id)
        )
        if order_id:
            raise RuleError(
                "CONFIRMATION_USED",
                f"This confirmation id was already used for order {order_id}. No second order was "
                "made. Use track_order to follow it.",
                order_id=order_id,
            )
        raise RuleError(
            "CONFIRMATION_USED",
            "This confirmation id was already used for a first yes. This order needs a second "
            "one: call preview_order again, show it to the user and ask if they are sure.",
        )
    if confirmation.expires_at <= clock.now():
        raise RuleError(
            "CONFIRMATION_EXPIRED",
            "That confirmation id has expired. Call preview_order again and ask the user again.",
        )
    if confirmation.cart_version != cart.version:
        raise _changed("The cart has changed")
    if confirmation.address != user.address:
        raise _changed("The delivery address has changed")
    return confirmation


def _changed(what: str) -> RuleError:
    return RuleError(
        "ORDER_CHANGED",
        f"{what} since the preview. Call preview_order again and show the user the new version.",
    )


def _new_confirmation(user: User, cart: Cart, total: int, step: int) -> Confirmation:
    now = clock.now()
    return Confirmation(
        id=f"cnf_{secrets.token_hex(8)}",
        user_id=user.id,
        cart_version=cart.version,
        total=total,
        address=user.address,
        step=step,
        created_at=now,
        expires_at=now + timedelta(seconds=get_settings().confirmation_ttl_seconds),
        used_at=None,
    )


def _total(items: list[CartItem]) -> int:
    return sum(i.dish.price * i.quantity for i in items)


def _prep(dishes: Iterable[Dish]) -> int:
    """The kitchen cooks dishes side by side, so the slowest one sets the time."""
    return max(dish.prep_minutes for dish in dishes)


def _travel(user: User, restaurant: Restaurant) -> int:
    return eta.travel_minutes(restaurant.lat, restaurant.lng, user.lat, user.lng)
