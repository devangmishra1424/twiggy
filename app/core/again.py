"""A past order, back in the cart: to order it again, or to change one that was just sent.

Nothing is ordered here. The cart is filled at today's prices, and after that it takes a preview
and a yes, like any other cart.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core import cart, catalog, orders
from app.core.errors import RuleError
from app.core.views import Refilled
from app.models import CartItem, User


async def order_again(
    session: AsyncSession, user: User, order_id: str, start_new_cart: bool = False
) -> Refilled:
    """Every dish is checked as if it was added by hand. What can't be had any more is left out,
    and named."""
    basket = await cart.lock_cart(session, user)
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

    there = {item.dish_id: item.quantity for item in await cart.load_items(session, user)}
    if there and there != wanted:
        if not start_new_cart:
            current = await catalog.get_restaurant(session, basket.restaurant_id)
            raise RuleError("CART_NOT_EMPTY", f"The cart already has food from {current.name}.")
        await cart.empty_cart(session, basket)
    if there != wanted:
        session.add_all(
            CartItem(user_id=user.id, dish_id=dish_id, quantity=quantity)
            for dish_id, quantity in wanted.items()
        )
        basket.restaurant_id = order.restaurant_id
        basket.version += 1
        await session.flush()
    return Refilled(cart=await cart.cart_view(session, user, basket), left_out=left_out)


async def change_order(
    session: AsyncSession, user: User, order_id: str, start_new_cart: bool = False
) -> Refilled:
    """Cancels an order and puts its dishes back into the cart. Both happen, or neither does."""
    await cart.lock_cart(session, user)  # always before the order, so nobody waits in a circle
    await orders.cancel(session, user, order_id)
    return await order_again(session, user, order_id, start_new_cart)
