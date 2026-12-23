"""Orders after they are placed.

The status is worked out from the time the order was placed. There is no background job, so
nothing is lost or stuck when the free web host restarts. Cancelling is the one thing the clock
can't know, so it is stored.
"""

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core import clock, live
from app.core.errors import RuleError, not_found
from app.core.views import CartLine, OrderProgress, OrderStatus, OrderView, TimelineStep
from app.models import Order, User

ACCEPTED_AFTER = 1  # minutes
PREPARING_AFTER = 2
CANCELLABLE = {OrderStatus.PLACED, OrderStatus.ACCEPTED, OrderStatus.PREPARING}
FINISHED = {OrderStatus.DELIVERED, OrderStatus.CANCELLED}
_MESSAGES = {
    OrderStatus.PLACED: "Sent to {place}.",
    OrderStatus.ACCEPTED: "{place} accepted the order.",
    OrderStatus.PREPARING: "{place} is preparing the food.",
    OrderStatus.OUT_FOR_DELIVERY: "The food is on its way.",
    OrderStatus.DELIVERED: "Delivered. Enjoy!",
    OrderStatus.CANCELLED: "This order was cancelled.",
}


def _elapsed_minutes(order: Order, at: datetime) -> float:
    """Minutes since the order was placed, on the simulator's faster clock."""
    seconds = (at - order.placed_at).total_seconds()
    return max(0.0, seconds / 60 * get_settings().order_sim_speed)


def _steps(order: Order) -> list[tuple[OrderStatus, int]]:
    """Each status and the minute it starts."""
    return [
        (OrderStatus.PLACED, 0),
        (OrderStatus.ACCEPTED, ACCEPTED_AFTER),
        (OrderStatus.PREPARING, PREPARING_AFTER),
        (OrderStatus.OUT_FOR_DELIVERY, order.prep_minutes),
        (OrderStatus.DELIVERED, order.prep_minutes + order.travel_minutes),
    ]


def seconds_to_next_change(order: OrderProgress) -> float | None:
    """Real seconds until the status moves on by itself. None if it never will."""
    if order.status in FINISHED:
        return None
    minutes = next(step.at_minute for step in order.timeline if not step.reached)
    due = order.placed_at + timedelta(minutes=minutes / get_settings().order_sim_speed)
    return max(0.0, (due - clock.now()).total_seconds())


def current_status(order: Order) -> OrderStatus:
    if order.cancelled_at is not None:
        return OrderStatus.CANCELLED
    elapsed = _elapsed_minutes(order, clock.now())
    return [status for status, start in _steps(order) if elapsed >= start][-1]


def order_view(order: Order) -> OrderView:
    status = current_status(order)
    eta_minutes = order.prep_minutes + order.travel_minutes
    # A cancelled order's clock stops at the moment it was cancelled.
    elapsed = _elapsed_minutes(order, order.cancelled_at or clock.now())
    timeline = [
        TimelineStep(status=step, at_minute=start, reached=elapsed >= start)
        for step, start in _steps(order)
    ]
    if status is OrderStatus.CANCELLED:
        timeline = [step for step in timeline if step.reached]
        timeline.append(TimelineStep(status=status, at_minute=round(elapsed), reached=True))

    active = status not in FINISHED
    minutes_left = max(1, round(eta_minutes - elapsed)) if active else 0
    message = _MESSAGES[status].format(place=order.restaurant.name)
    if active:
        message += f" About {minutes_left} minutes left."
    return OrderView(
        order_id=order.id,
        status=status,
        message=message,
        restaurant_id=order.restaurant_id,
        restaurant_name=order.restaurant.name,
        items=[
            CartLine(
                dish_id=i.dish_id,
                name=i.name,
                veg_type=i.veg_type,
                quantity=i.quantity,
                unit_price=i.unit_price,
                line_total=i.unit_price * i.quantity,
            )
            for i in order.items
        ],
        total=order.total,
        delivery_address=order.address,
        placed_at=order.placed_at,
        eta_minutes=eta_minutes,
        minutes_left=minutes_left,
        can_cancel=status in CANCELLABLE,
        timeline=timeline,
    )


async def list_orders(session: AsyncSession, user: User, limit: int = 20) -> list[OrderView]:
    query = (
        select(Order)
        .where(Order.user_id == user.id)
        .order_by(Order.placed_at.desc(), Order.id)
        .limit(limit)
    )
    return [order_view(o) for o in await session.scalars(query)]


async def track(session: AsyncSession, user: User, order_id: str | None = None) -> OrderView:
    """One order, or the latest one when no id is given."""
    if order_id:
        return order_view(await own_order(session, user, order_id))
    latest = await list_orders(session, user, limit=1)
    if not latest:
        raise not_found("NO_ORDERS", "This user has no orders yet.")
    return latest[0]


async def cancel(session: AsyncSession, user: User, order_id: str) -> OrderView:
    order = await own_order(session, user, order_id, lock=True)
    status = current_status(order)
    if status is OrderStatus.CANCELLED:
        return order_view(order)  # already in the state the user asked for
    if status not in CANCELLABLE:
        now = "has been delivered" if status is OrderStatus.DELIVERED else "is out for delivery"
        raise RuleError("TOO_LATE_TO_CANCEL", f"Order {order.id} {now} and can't be cancelled.")
    order.cancelled_at = clock.now()
    live.changed(session, user.id)
    return order_view(order)


async def own_order(session: AsyncSession, user: User, order_id: str, lock: bool = False) -> Order:
    """Someone else's order looks exactly like one that doesn't exist."""
    query = select(Order).where(Order.id == order_id.strip().upper(), Order.user_id == user.id)
    if lock:
        query = query.with_for_update(of=Order)
    order = (await session.scalars(query)).one_or_none()
    if order is None:
        raise not_found("UNKNOWN_ORDER", f"This user has no order with id {order_id!r}.")
    return order
