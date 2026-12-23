"""A past order, back in the cart: to order it again, or to change one that was just sent.

Nothing is ordered here. The cart is filled at today's prices, and after that it takes a preview
and a yes, like any other cart.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core import cart, catalog, orders, together
from app.core.errors import RuleError
from app.core.views import Refilled
from app.models import User


async def order_again(
    session: AsyncSession, user: User, order_id: str, start_new_cart: bool = False
) -> Refilled:
    """Every dish is checked as if it was added by hand. What can't be had any more is left out,
    and named."""
    await cart.lock_cart(session, user)
    order = await orders.own_order(session, user, order_id)

    wanted, refused = {}, []
    for item in order.items:
        dish = await catalog.get_dish(session, item.dish_id)
        try:
            cart.check_orderable(user, dish, order.restaurant)
        except RuleError as refusal:
            refused.append(refusal)
        else:
            wanted[dish.id] = item.quantity
    left_out = list(dict.fromkeys(refusal.message for refusal in refused))
    if not wanted:
        raise RuleError(refused[0].code, " ".join(left_out))
    filled = await cart.fill_cart(session, user, wanted, start_new_cart)
    return Refilled(cart=filled, left_out=left_out)


async def change_order(
    session: AsyncSession, user: User, order_id: str, start_new_cart: bool = False
) -> Refilled:
    """Cancels an order and puts its dishes back into the cart. Both happen, or neither does."""
    await cart.lock_cart(session, user)  # always before the order, so nobody waits in a circle
    order = await orders.cancel(session, user, order_id)
    await together.is_taken_back(session, user, order.order_id)
    return await order_again(session, user, order_id, start_new_cart)
