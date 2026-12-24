"""The cart: one per user, from one restaurant at a time."""

from typing import Literal

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import catalog, diet, eta, live
from app.core.errors import RuleError
from app.core.views import CartDish, CartView, rupees
from app.models import Cart, CartItem, Dish, Restaurant, User

MAX_QUANTITY = 50
Mode = Literal["add", "set"]


async def lock_cart(session: AsyncSession, user: User) -> Cart:
    """Load the user's cart and hold it until the transaction ends.

    Assistants often send several tool calls at once. The lock makes them take turns, so two
    adds can't overwrite each other and one confirmation can't be spent twice.
    """
    return (
        await session.scalars(select(Cart).where(Cart.user_id == user.id).with_for_update())
    ).one()


async def load_items(session: AsyncSession, user: User) -> list[CartItem]:
    query = select(CartItem).where(CartItem.user_id == user.id).order_by(CartItem.dish_id)
    return list(await session.scalars(query))


def check_orderable(user: User, dish: Dish, restaurant: Restaurant) -> None:
    """The guardrail. Runs when a dish is added, again at preview and again at ordering."""
    check_diet(user, dish)
    check_place(user, restaurant)


def check_diet(eater: diet.Eater, dish: Dish) -> None:
    block = diet.why_blocked(eater, dish)
    if block:
        raise RuleError(
            block.code,
            f"{dish.name} ({dish.id}) {block.reason}. It can't be ordered. "
            "This rule can't be overridden; suggest a different dish.",
        )


def check_place(user: User, restaurant: Restaurant) -> None:
    if not restaurant.is_open:
        raise RuleError(
            "RESTAURANT_CLOSED",
            f"{restaurant.name} ({restaurant.id}) is closed and can't take orders. "
            "Suggest an open restaurant.",
        )
    if restaurant.city != user.city:
        raise RuleError(
            "OUT_OF_AREA",
            f"{restaurant.name} ({restaurant.id}) is in {restaurant.city}, but the delivery "
            f"address is in {user.city}.",
        )


async def change_cart(
    session: AsyncSession,
    user: User,
    dish_id: str,
    quantity: int = 1,
    mode: Mode = "add",
    start_new_cart: bool = False,
    seen: int | None = None,
) -> CartView:
    """Add portions, or set the exact number of portions. Setting 0 removes the dish.

    Whoever sets a number may have `seen` another one than there is by now, because a friend was
    quicker. Then the same step is taken from the new one.
    """
    cart = await lock_cart(session, user)
    dish = await catalog.get_dish(session, dish_id)
    item = await session.get(CartItem, (user.id, dish.id))
    there = item.quantity if item else 0
    if mode == "add":
        wanted = there + quantity
    else:
        wanted = quantity if seen is None else there + quantity - seen

    if wanted <= 0:
        if mode == "add":
            raise RuleError("BAD_QUANTITY", "Add at least 1 portion.", http_status=422)
        if item:
            await session.delete(item)
            _changed(session, cart)
            await session.flush()
        return await cart_view(session, user, cart)

    if wanted > MAX_QUANTITY:
        raise RuleError(
            "TOO_MANY", f"The most of one dish in an order is {MAX_QUANTITY}.", http_status=422
        )
    restaurant = await catalog.get_restaurant(session, dish.restaurant_id)
    check_orderable(user, dish, restaurant)

    if cart.restaurant_id not in (None, dish.restaurant_id) and await load_items(session, user):
        if not start_new_cart:
            current = await catalog.get_restaurant(session, cart.restaurant_id)
            raise RuleError(
                "DIFFERENT_RESTAURANT",
                f"The cart already has food from {current.name}, and {dish.name} is from "
                f"{restaurant.name}. An order comes from one restaurant. If the user wants to "
                "switch, call add_to_cart again with start_new_cart=true to empty the cart first.",
            )
        await empty_cart(session, cart)
        item = None

    if item:
        item.quantity = wanted
    else:
        session.add(CartItem(user_id=user.id, dish_id=dish.id, quantity=wanted))
    cart.restaurant_id = dish.restaurant_id
    _changed(session, cart)
    await session.flush()
    return await cart_view(session, user, cart)


async def fill_cart(
    session: AsyncSession, user: User, dishes: dict[str, int], start_new_cart: bool = False
) -> CartView:
    """Makes these dishes the whole cart: a planned meal, or a past order. All of them, or none."""
    cart = await lock_cart(session, user)
    menu = {dish_id: await catalog.get_dish(session, dish_id) for dish_id in dishes}
    places = {dish.restaurant_id for dish in menu.values()}
    if len(places) != 1:
        raise RuleError("DIFFERENT_RESTAURANT", "An order comes from one restaurant.")
    restaurant = await catalog.get_restaurant(session, places.pop())
    for dish in menu.values():
        check_orderable(user, dish, restaurant)

    there = {item.dish_id: item.quantity for item in await load_items(session, user)}
    wanted = {menu[dish_id].id: quantity for dish_id, quantity in dishes.items()}
    if there == wanted:
        return await cart_view(session, user, cart)
    if there:
        if not start_new_cart:
            current = await catalog.get_restaurant(session, cart.restaurant_id)
            raise RuleError("CART_NOT_EMPTY", f"The cart already has food from {current.name}.")
        await empty_cart(session, cart)
    session.add_all(
        CartItem(user_id=user.id, dish_id=dish_id, quantity=n) for dish_id, n in wanted.items()
    )
    cart.restaurant_id = restaurant.id
    _changed(session, cart)
    await session.flush()
    return await cart_view(session, user, cart)


async def empty_cart(session: AsyncSession, cart: Cart) -> None:
    await session.execute(delete(CartItem).where(CartItem.user_id == cart.user_id))
    cart.restaurant_id = None
    _changed(session, cart)


def _changed(session: AsyncSession, cart: Cart) -> None:
    """After this, no confirmation for the cart as it was works any more."""
    cart.version += 1
    live.changed(session, cart.user_id)


async def cart_view(session: AsyncSession, user: User, cart: Cart | None = None) -> CartView:
    # Before its dishes. So a change in between can make the number too old, but never the dishes.
    version = (cart or await session.get_one(Cart, user.id)).version
    items = await load_items(session, user)
    lines = [cart_line(i) for i in items]
    total = sum(line.line_total for line in lines)
    over = over_budget_by(user, total)
    restaurant = await session.get(Restaurant, items[0].dish.restaurant_id) if items else None

    minutes = None
    if restaurant:
        travel = eta.travel_minutes(restaurant.lat, restaurant.lng, user.lat, user.lng)
        minutes = max(i.dish.prep_minutes for i in items) + travel

    notes = [] if items else ["The cart is empty."]
    for item in items:  # the profile or the restaurant may have changed since
        try:
            check_orderable(user, item.dish, restaurant)
        except RuleError as refusal:
            notes.append(refusal.message)
    if over:
        notes.append(
            f"This is {rupees(over)} over the user's {rupees(user.budget)} budget. Tell them, and "
            "offer to swap or remove something."
        )
    return CartView(
        restaurant_id=restaurant.id if restaurant else None,
        restaurant_name=restaurant.name if restaurant else None,
        items=lines,
        total=total,
        contains=allergens_in(items),
        eta_minutes=minutes,
        budget=user.budget,
        over_budget_by=over,
        note=" ".join(dict.fromkeys(notes)) or None,
        version=version,
    )


def cart_line(item: CartItem) -> CartDish:
    return CartDish(
        dish_id=item.dish_id,
        name=item.dish.name,
        veg_type=item.dish.veg_type,
        quantity=item.quantity,
        unit_price=item.dish.price,
        line_total=item.dish.price * item.quantity,
        spice_level=item.dish.spice_level,
        jain_friendly=item.dish.jain_friendly,
        allergens=sorted(diet.dish_allergens(item.dish)),
    )


def allergens_in(items: list[CartItem]) -> list[str]:
    return sorted(set().union(*(diet.dish_allergens(i.dish) for i in items)))


def over_budget_by(user: User, total: int) -> int:
    return max(0, total - user.budget) if user.budget is not None else 0
