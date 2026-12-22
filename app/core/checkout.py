"""Preview, confirm, order.

An order needs a confirmation id, and only `preview` creates one. This lives in code because a
prompt is a request, not a rule: a model can be talked out of asking, or can invent a "yes".
It can't invent a database row.

A confirmation is refused when it is unknown, belongs to someone else, has expired, was already
used, or no longer matches the cart, the prices or the address the user was shown.
"""

import secrets
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core import clock, eta
from app.core.cart import (
    check_orderable,
    empty_cart,
    load_items,
    lock_cart,
    over_budget_by,
)
from app.core.catalog import get_restaurant
from app.core.errors import RuleError
from app.core.orders import order_view
from app.core.views import CartLine, PlaceOrderResult, Preview
from app.models import Cart, CartItem, Confirmation, Order, OrderItem, Restaurant, User


async def preview(session: AsyncSession, user: User) -> Preview:
    """Check the whole cart again and issue a confirmation id for exactly this order."""
    cart = await lock_cart(session, user)
    items, restaurant = await _checked_items(session, user, cart)
    total = _total(items)
    confirmation = _new_confirmation(user, cart, total, step=1)
    session.add(confirmation)

    lines = [_line(i) for i in items]
    minutes = _prep(items) + _travel(user, restaurant)
    reasons = second_yes_reasons(user, total)
    return Preview(
        confirmation_id=confirmation.id,
        expires_at=confirmation.expires_at,
        restaurant_id=restaurant.id,
        restaurant_name=restaurant.name,
        items=lines,
        total=total,
        delivery_address=user.address,
        eta_minutes=minutes,
        over_budget_by=over_budget_by(user, total),
        second_yes_reasons=reasons,
        summary=_summary(lines, restaurant, total, user, minutes, reasons),
    )


async def place(session: AsyncSession, user: User, confirmation_id: str) -> PlaceOrderResult:
    """Spend a confirmation. Large or over-budget orders get a second question first."""
    cart = await lock_cart(session, user)
    confirmation = await _valid_confirmation(session, user, cart, confirmation_id)
    items, restaurant = await _checked_items(session, user, cart)
    total = _total(items)
    if total != confirmation.total:
        raise _changed("The price has changed")

    confirmation.used_at = clock.now()

    reasons = second_yes_reasons(user, total)
    if reasons and confirmation.step == 1:
        # The second id doesn't exist until the server has asked again. A "confirmed" flag
        # would be weaker: a model could set it on the first try.
        second = _new_confirmation(user, cart, total, step=2)
        session.add(second)
        return PlaceOrderResult(
            status="needs_second_yes",
            message=f"Not ordered yet. {' '.join(reasons)} Ask the user to confirm ₹{total} "
            "once more. If they say yes, call place_order with the new confirmation_id.",
            confirmation_id=second.id,
        )

    order = Order(
        id=f"ORD-{secrets.token_hex(4).upper()}",
        user_id=user.id,
        restaurant_id=restaurant.id,
        restaurant=restaurant,
        confirmation_id=confirmation.id,
        total=total,
        address=user.address,
        prep_minutes=_prep(items),
        travel_minutes=_travel(user, restaurant),
        placed_at=clock.now(),
        cancelled_at=None,
        items=[
            OrderItem(
                dish_id=i.dish_id, name=i.dish.name, unit_price=i.dish.price, quantity=i.quantity
            )
            for i in items
        ],
    )
    session.add(order)
    await empty_cart(session, cart)
    await session.flush()
    view = order_view(order)
    return PlaceOrderResult(
        status="placed",
        message=f"Order {order.id} is placed. It should arrive in about {view.eta_minutes} "
        "minutes. Use track_order to follow it.",
        order=view,
    )


def second_yes_reasons(user: User, total: int) -> list[str]:
    limit = get_settings().high_value_rupees
    reasons = []
    if total > limit:
        reasons.append(f"The total, ₹{total}, is above ₹{limit}.")
    over = over_budget_by(user, total)
    if over:
        reasons.append(f"The total, ₹{total}, is ₹{over} over the user's ₹{user.budget} budget.")
    return reasons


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
        raise RuleError(
            "CONFIRMATION_USED",
            "That confirmation id was already used. Use track_order to see the latest order, or "
            "preview_order to start a new one.",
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


def _prep(items: list[CartItem]) -> int:
    """The kitchen cooks dishes side by side, so the slowest one sets the time."""
    return max(i.dish.prep_minutes for i in items)


def _travel(user: User, restaurant: Restaurant) -> int:
    return eta.travel_minutes(restaurant.lat, restaurant.lng, user.lat, user.lng)


def _line(item: CartItem) -> CartLine:
    return CartLine(
        dish_id=item.dish_id,
        name=item.dish.name,
        quantity=item.quantity,
        unit_price=item.dish.price,
        line_total=item.dish.price * item.quantity,
    )


def _summary(
    lines: list[CartLine],
    restaurant: Restaurant,
    total: int,
    user: User,
    minutes: int,
    reasons: list[str],
) -> str:
    food = ", ".join(f"{line.quantity} x {line.name} (₹{line.line_total})" for line in lines)
    text = (
        f"{food} from {restaurant.name}. Total ₹{total}. "
        f"Delivery to {user.address} in about {minutes} minutes."
    )
    return " ".join([text, *reasons, "Shall I place this order?"])
