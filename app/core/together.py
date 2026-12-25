"""Ordering together. Friends add food to someone's cart through a link, without an account.

It stays one cart, and it belongs to the person who shared it. Only they can order, and every rule
of a cart holds for friends too. Above all, whatever a friend changes makes the last confirmation
worthless, so nobody orders something that they have not seen.

A link can be made before anyone knows where to order from. Then whoever adds the first dish picks
the restaurant for everyone, and if every dish is taken out again, anyone can pick anew.

What friends asked for is kept beside the cart, and `shares` works out who gets what of the things
in it. So the owner can change the cart in any way, also through Genie or an MCP client, and nothing
has to be kept in step.

Who learns what:
- A dish has to fit the friend and the owner, and neither is told what the other can't eat.
- Friends see names and dishes. The views for them have no field for an address, a budget or an
  email. Once the link has closed and nothing in the cart is for them, they don't see that either.
- A friend's name is text from a stranger. Like a restaurant's description, it never reaches an
  assistant: it is in no MCP tool, and Genie doesn't say it.
"""

import secrets
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Annotated, Literal
from unicodedata import category

from pydantic import AfterValidator, BaseModel, Field, StringConstraints
from sqlalchemy import ColumnElement, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import accounts, clock, diet, eta, live, menus, recommend, weather, wording
from app.core.cart import (
    cart_line,
    change_cart,
    check_diet,
    check_orderable,
    check_place,
    load_items,
    lock_cart,
)
from app.core.catalog import dish_fields, get_dish, get_restaurant
from app.core.errors import RuleError, not_found
from app.core.orders import order_view, own_order, seconds_to_next_change
from app.core.views import CartLine, CatalogueDish, OrderProgress, OrderView
from app.models import Cart, Dish, Friend, FriendDish, Order, Restaurant, SharedCart, User

OPEN_FOR = timedelta(hours=1)
NAMES_STAY = timedelta(hours=3)  # after it has closed. An older cart is just the owner's.
MOST_FRIENDS = 20
_OWNER = 0  # where a friend has an id

State = Literal["open", "closed", "ordered"]


def _only_a_name(text: str) -> str:
    """Letters of any script. Others see it, so nothing that turns text around or draws a line."""
    name = " ".join(text.split())
    fine = all(category(sign)[0] in "LMN" or sign in " .'’-\u200c\u200d" for sign in name)
    if not fine or not any(sign.isalpha() for sign in name):
        raise ValueError("please use letters only")
    return name


Name = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=30),
    AfterValidator(_only_a_name),
]


class Joining(BaseModel):
    name: Name
    diet: accounts.Diet
    allergens: accounts.Allergens = []


class FriendUpdate(BaseModel):
    """Only the fields that are sent get changed."""

    name: Name | None = None
    diet: accounts.Diet | None = None
    allergens: accounts.Allergens | None = None
    is_done: bool | None = None


class Person(BaseModel):
    """One of those who order together, and what is for them."""

    name: str
    is_you: bool
    is_done: bool = Field(description="A friend who has chosen everything they want")
    dishes: list[CartLine]
    total: int


_VERSION = Field(description="Of two replies, the one with the higher number is newer")


class Together(BaseModel):
    """What the owner of a shared cart sees."""

    version: int = _VERSION
    code: str = Field(description="The end of the link")
    is_open: bool
    open_until: datetime
    people: list[Person] = Field(description="The owner first, then the friends as they came")
    restaurant_id: str | None = Field(description="None until somebody has picked one")
    restaurant_name: str | None


class Invitation(BaseModel):
    """What the link shows before someone has joined."""

    host: str
    restaurant_name: str | None = Field(description="None until somebody has picked one")
    cuisine: str | None
    state: State
    open_until: datetime


class FriendView(BaseModel):
    """What a friend sees."""

    version: int = _VERSION
    state: State
    host: str
    open_until: datetime
    restaurant_id: str | None
    restaurant_name: str | None
    cuisine: str | None
    name: str
    diet: str
    allergens: list[str]
    is_done: bool
    people: list[Person]
    total: int
    order: OrderProgress | None
    taken_out: list[str] = Field(default=[], description="What no longer fits a changed profile")


class Place(BaseModel):
    """A restaurant that the order could come from, as a friend sees it while nobody has picked."""

    restaurant_id: str
    name: str
    cuisine: str
    rating: float
    price_band: int
    dishes: int = Field(description="How many of its dishes this friend can have")
    best: list[str] = Field(description="Names of a few of them, for their pictures")


class FriendMenu(BaseModel):
    restaurant_id: str
    dishes: list[CatalogueDish]


def shares(portions: dict[str, int], friends: Iterable[Friend]) -> dict[int, dict[str, int]]:
    """Who gets what of these portions, by the id of a friend.

    Friends come first, in the order in which they joined, and what nobody asked for is the
    owner's. So an owner who takes out a portion takes out their own, as long as there is one.
    """
    left, who = dict(portions), {}
    for friend in friends:
        gets = {w.dish_id: min(w.quantity, left.get(w.dish_id, 0)) for w in friend.wishes}
        who[friend.id] = {dish_id: n for dish_id, n in gets.items() if n}
        for dish_id, n in who[friend.id].items():
            left[dish_id] -= n
    return who | {_OWNER: {dish_id: n for dish_id, n in left.items() if n}}


@dataclass
class _Table:
    """A link, everyone who has joined, and the food."""

    shared: SharedCart
    host: User
    cart: Cart
    lines: list[CartLine]  # in the cart, or in the order once there is one
    order: OrderView | None = None
    place: Restaurant | None = None

    @property
    def version(self) -> int:
        return self.shared.version + self.cart.version  # each of them only ever goes up

    @property
    def state(self) -> State:
        if self.order:
            return "ordered"
        return "open" if self.shared.open_until > clock.now() else "closed"

    @property
    def who(self) -> dict[int, dict[str, int]]:
        portions = {line.dish_id: line.quantity for line in self.lines}
        return shares(portions, self.shared.friends)

    @property
    def has_something_for_friends(self) -> bool:
        who = self.who
        return any(who[friend.id] for friend in self.shared.friends)

    @property
    def is_shared(self) -> bool:
        """Without a friend's dish, a cart has nothing to do with a link that has closed."""
        return self.state != "closed" or self.has_something_for_friends

    def people(self, me: int) -> list[Person]:
        lines, who = {line.dish_id: line for line in self.lines}, self.who
        everyone = [(_OWNER, _first_name(self.host), False)]
        everyone += [(friend.id, friend.name, friend.is_done) for friend in self.shared.friends]
        people = []
        for id_, name, is_done in everyone:
            dishes = [_part_of(lines[dish_id], n) for dish_id, n in who[id_].items()]
            total = sum(line.line_total for line in dishes)
            is_you = id_ == me
            people.append(
                Person(name=name, is_you=is_you, is_done=is_done, dishes=dishes, total=total)
            )
        return people


def _part_of(line: CartLine, portions: int) -> CartLine:
    return CartLine(
        dish_id=line.dish_id,
        name=line.name,
        veg_type=line.veg_type,
        quantity=portions,
        unit_price=line.unit_price,
        line_total=line.unit_price * portions,
    )


def _first_name(user: User) -> str:
    """All that friends learn about the owner. "S. Kumar" and "Dr. Rao" stay whole."""
    first = user.name.split()[0]
    is_short = len(first) == 1 or first.endswith(".")
    return (user.name if is_short else first)[:30]


async def _current(session: AsyncSession, user: User) -> SharedCart | None:
    """The link to the cart as it is now, of which there is never more than one. A link that led to
    an order stays with that order."""
    return await session.scalar(
        select(SharedCart).where(
            SharedCart.user_id == user.id,
            SharedCart.order_id.is_(None),
            SharedCart.open_until > clock.now() - NAMES_STAY,
        )
    )


def _changed(session: AsyncSession, shared: SharedCart) -> None:
    shared.version += 1
    live.changed(session, shared.user_id)


async def _lay(session: AsyncSession, shared: SharedCart, host: User) -> _Table:
    # The numbers of both come before their contents. A change in between can make a number too old,
    # but never what it stands for.
    cart = await session.get_one(Cart, host.id)
    if shared.order_id:
        order = order_view(await session.get_one(Order, shared.order_id))
        table, place_id = _Table(shared, host, cart, order.items, order), order.restaurant_id
    else:
        lines = [cart_line(item) for item in await load_items(session, host)]
        table = _Table(shared, host, cart, lines)
        # An emptied cart still says where it was last. A link that was made without a
        # restaurant is free again then.
        is_free = not lines and shared.restaurant_id is None
        is_theirs = table.is_shared and not is_free
        place_id = (is_theirs and cart.restaurant_id) or shared.restaurant_id
    if place_id:
        table.place = await get_restaurant(session, place_id)
    return table


# --- For the owner of the cart ---


async def share(session: AsyncSession, user: User, restaurant_id: str | None = None) -> Together:
    """Makes a link that works for an hour, or opens the one there is for another hour.

    With something in the cart, friends see the menu of its restaurant. With nothing in it they see
    that of `restaurant_id`, or else what the link led to when friends joined it. With neither, the
    first dish that anyone adds picks the restaurant.
    """
    cart = await lock_cart(session, user)
    shared = await _current(session, user)
    if await load_items(session, user):
        where = cart.restaurant_id
    else:
        where = restaurant_id or (shared.restaurant_id if shared and shared.friends else None)
    if where:
        check_place(user, await get_restaurant(session, where))
        cart.restaurant_id = where
    if shared is None:
        code = secrets.token_urlsafe(16)
        shared = SharedCart(code=code, user_id=user.id, restaurant_id=where, version=0, friends=[])
        session.add(shared)
    elif restaurant_id or shared.restaurant_id:  # a free link stays free
        shared.restaurant_id = where
    shared.open_until = clock.now() + OPEN_FOR
    _changed(session, shared)
    await session.flush()
    return _for_owner(await _lay(session, shared, user))


async def stop_sharing(session: AsyncSession, user: User) -> Together | None:
    """Friends can't change anything any more. What they chose stays in the cart."""
    await lock_cart(session, user)
    shared = await _current(session, user)
    if shared:
        shared.open_until = min(shared.open_until, clock.now())
        _changed(session, shared)
    return await of_cart(session, user)


async def remove(session: AsyncSession, user: User, name: str) -> Together | None:
    """Someone isn't coming after all, or has joined twice. Their dishes go, too."""
    await lock_cart(session, user)
    shared = await _current(session, user)
    for friend in shared.friends if shared else []:
        if friend.name == name:
            await _remove(session, await _lay(session, shared, user), friend)
            return await of_cart(session, user)
    raise not_found("UNKNOWN_FRIEND", f"There is no {name} here any more.")


async def of_cart(session: AsyncSession, user: User) -> Together | None:
    shared = await _current(session, user)
    table = shared and await _lay(session, shared, user)
    return _for_owner(table) if table and table.is_shared else None


async def for_friends(session: AsyncSession, user: User) -> dict[str, int]:
    """How many portions of the dishes in the cart friends have chosen for themselves."""
    shared, chosen = await _current(session, user), Counter()
    if shared:
        who = (await _lay(session, shared, user)).who
        for friend in shared.friends:
            chosen.update(who[friend.id])
    return dict(chosen)


def _for_owner(table: _Table) -> Together:
    return Together(
        version=table.version,
        code=table.shared.code,
        is_open=table.state == "open",
        open_until=table.shared.open_until,
        people=table.people(_OWNER),
        restaurant_id=table.place and table.place.id,
        restaurant_name=table.place and table.place.name,
    )


async def is_ordered(session: AsyncSession, user: User, order: Order) -> None:
    """From now on, the friends on the link follow this order."""
    shared = await _current(session, user)
    if shared is None:
        return
    cart = await session.get_one(Cart, user.id)
    if _Table(shared, user, cart, order_view(order).items).is_shared:
        shared.order_id = order.id
    else:
        shared.open_until = clock.now() - NAMES_STAY  # nobody opens this one again


async def is_taken_back(session: AsyncSession, user: User, order_id: str) -> None:
    """The order was stopped to change it, and its dishes are in the cart again. So the names are
    back on them and the link works again, unless there is a newer one by now."""
    shared = await session.scalar(select(SharedCart).where(SharedCart.order_id == order_id))
    if shared and not await _current(session, user):
        shared.order_id = None


async def who_gets_what(session: AsyncSession, user: User, order_id: str) -> list[Person]:
    """Empty if nothing in this order is for a friend."""
    order = await own_order(session, user, order_id)
    shared = await session.scalar(select(SharedCart).where(SharedCart.order_id == order.id))
    table = shared and await _lay(session, shared, user)
    return table.people(_OWNER) if table and table.has_something_for_friends else []


# --- For friends ---


async def _find(
    session: AsyncSession, which: ColumnElement[bool], to_change: bool
) -> _Table | None:
    """To change something, the cart is held until the transaction ends. Everything else is only
    read after that, so it stays true."""
    query = select(SharedCart.id, User).join(User, User.id == SharedCart.user_id).where(which)
    found = (await session.execute(query)).first()
    if found is None:
        return None
    shared_id, host = found
    if to_change:
        await lock_cart(session, host)
    table = await _lay(session, await session.get_one(SharedCart, shared_id), host)
    if to_change and table.state == "ordered":
        raise RuleError("ALREADY_ORDERED", f"{_first_name(host)} has ordered already.")
    if to_change and table.state == "closed":
        raise RuleError(
            "LINK_CLOSED",
            f"This link has closed. {_first_name(host)} can open it again, or send a new one.",
        )
    return table


async def _by_code(session: AsyncSession, code: str, to_change: bool = False) -> _Table:
    table = await _find(session, SharedCart.code == code, to_change)
    if table is None:
        raise not_found("UNKNOWN_LINK", "This link leads nowhere. Check it, or get a new one.")
    return table


async def _joined(
    session: AsyncSession, token: str, to_change: bool = False
) -> tuple[_Table, Friend]:
    """The friend comes from the token and nowhere else."""
    mine = accounts.token_hash(token)
    link = select(Friend.shared_id).where(Friend.token_hash == mine).scalar_subquery()
    table = await _find(session, SharedCart.id == link, to_change)
    friends = table.shared.friends if table else []
    for friend in friends:
        if friend.token_hash == mine:
            return table, friend
    raise RuleError("NOT_JOINED", "You are not part of this order. Open the link again.", 401)


async def invitation(session: AsyncSession, code: str) -> Invitation:
    table = await _by_code(session, code)
    return Invitation(
        host=_first_name(table.host),
        restaurant_name=table.place and table.place.name,
        cuisine=table.place and table.place.cuisine,
        state=table.state,
        open_until=table.shared.open_until,
    )


async def join(session: AsyncSession, code: str, form: Joining) -> str:
    """Returns the friend's token, which works for this one link and nothing else."""
    table = await _by_code(session, code, to_change=True)
    if len(table.shared.friends) >= MOST_FRIENDS:
        raise RuleError("TOO_MANY_FRIENDS", f"{MOST_FRIENDS} friends are the most for one order.")
    _check_name(table, form.name)
    token = f"frd_{secrets.token_urlsafe(32)}"
    table.shared.friends.append(
        Friend(token_hash=accounts.token_hash(token), **form.model_dump(), wishes=[])
    )
    _changed(session, table.shared)
    return token


def _check_name(table: _Table, name: str, of: Friend | None = None) -> None:
    others = [friend.name for friend in table.shared.friends if friend is not of]
    if name.casefold() in {n.casefold() for n in (*others, _first_name(table.host), "you")}:
        raise RuleError(
            "NAME_TAKEN", f"There is a {name} here already. Add a letter, so nobody mixes you up."
        )


async def friend_view(session: AsyncSession, token: str) -> FriendView:
    return _for_friend(*await _joined(session, token))


async def host_of(session: AsyncSession, token: str) -> str:
    table, _ = await _joined(session, token)
    return table.host.id


def _for_friend(table: _Table, friend: Friend, taken_out: Iterable[str] = ()) -> FriendView:
    order = table.order
    is_mine_too = table.is_shared
    return FriendView(
        version=table.version,
        state=table.state,
        host=_first_name(table.host),
        open_until=table.shared.open_until,
        restaurant_id=table.place and table.place.id,
        restaurant_name=table.place and table.place.name,
        cuisine=table.place and table.place.cuisine,
        name=friend.name,
        diet=friend.diet,
        allergens=friend.allergens,
        is_done=friend.is_done,
        people=table.people(friend.id) if is_mine_too else [],
        total=sum(line.line_total for line in table.lines) if is_mine_too else 0,
        order=order and OrderProgress(**order.model_dump()),  # which has nothing private
        taken_out=list(taken_out),
    )


def seconds_to_next_look(view: FriendView) -> float:
    """When the clock alone changes what a friend sees."""
    if view.order:
        soon = seconds_to_next_change(view.order)
        return 24 * 3600 if soon is None else min(soon + 0.05, 10)  # the minutes count down
    return seconds_open(view.open_until)


def seconds_open(until: datetime) -> float:
    """How long a link still works, or a day if it has closed already."""
    left = (until - clock.now()).total_seconds()
    return left + 0.05 if left > 0 else 24 * 3600


async def places(session: AsyncSession, token: str) -> list[Place]:
    """Where the order could come from, while nobody has picked: what is open in the owner's city,
    the best rated first. Nothing says how far a place is from the owner."""
    table, friend = await _joined(session, token)
    query = select(Restaurant).where(Restaurant.city == table.host.city, Restaurant.is_open)
    found = []
    for place in await session.scalars(query.order_by(Restaurant.rating.desc(), Restaurant.name)):
        dishes = menus.current().dishes[place.id]
        fitting = [dish for dish in dishes if not _why_not(table, friend, dish, place)]
        if fitting:
            # Its three best dishes, for their pictures: the sizes of one dish look the same.
            best: dict[str, str] = {}
            for dish in sorted(fitting, key=lambda dish: (-dish.rating, dish.id)):
                best.setdefault(recommend.base_name(dish.name), dish.name)
            found.append(
                Place(
                    restaurant_id=place.id,
                    name=place.name,
                    cuisine=place.cuisine,
                    rating=place.rating,
                    price_band=place.price_band,
                    dishes=len(fitting),
                    best=list(best.values())[:3],
                )
            )
    return found


async def _where(session: AsyncSession, table: _Table, restaurant_id: str) -> Restaurant:
    """A restaurant that the owner could order from. The reason it isn't one stays with them."""
    place = await get_restaurant(session, restaurant_id)
    try:
        check_place(table.host, place)
    except RuleError:
        name = _first_name(table.host)
        raise RuleError(
            "NOT_IN_THIS_ORDER", f"{place.name} can't be part of {name}'s order."
        ) from None
    return place


async def menu(session: AsyncSession, token: str, restaurant_id: str | None = None) -> FriendMenu:
    """The whole menu, the best first. A dish that this friend can't have says why.

    `restaurant_id` is which menu to look at while nobody has picked one. After that, everyone
    sees the menu of the restaurant that was picked."""
    table, friend = await _joined(session, token)
    host, place = table.host, table.place
    if place is None:
        if restaurant_id is None:
            raise RuleError("NO_PLACE_YET", "Pick a restaurant first.")
        place = await _where(session, table, restaurant_id)
    travel = eta.travel_minutes(place.lat, place.lng, host.lat, host.lng)
    outside = weather.now_in(host.city)
    # What the owner has ordered before is nobody's business, so this knows nothing about it.
    taste = recommend.Taste(
        Counter(), Counter(), recommend.meal_now(), outside.kind if outside else None
    )
    ranked = []
    for dish in menus.current().dishes[place.id]:
        minutes = dish.prep_minutes + travel
        points, why = recommend.score(dish, place, minutes, None, taste)
        view = CatalogueDish(
            **dish_fields(dish, minutes),
            why=[reason for reason in why if not reason.startswith(recommend.PLAIN_FACTS)],
            restaurant_id=place.id,
            blocked=_why_not(table, friend, dish, place),
        )
        ranked.append((-points, dish.id, view))
    return FriendMenu(restaurant_id=place.id, dishes=[view for _, _, view in sorted(ranked)])


def _why_not(table: _Table, friend: Friend, dish: Dish, place: Restaurant) -> str | None:
    if block := diet.why_blocked(friend, dish):
        return wording.for_person(block.reason)
    try:
        check_orderable(table.host, dish, place)
    except RuleError:
        return f"it can't be part of {_first_name(table.host)}'s order"
    return None


async def choose(session: AsyncSession, token: str, dish_id: str, quantity: int) -> FriendView:
    """Sets how many portions of a dish are for this friend. With 0, it is out."""
    table, friend = await _joined(session, token, to_change=True)
    dish = await get_dish(session, dish_id)
    if quantity:
        if table.place is None:  # the first dish picks the restaurant for everyone
            table.place = await _where(session, table, dish.restaurant_id)
        _check_for_both(table, friend, dish)
    await _set(session, table, friend, dish.id, quantity)
    friend.is_done = False
    _changed(session, table.shared)
    return _for_friend(table, friend)


def _check_for_both(table: _Table, friend: Friend, dish: Dish) -> None:
    name = _first_name(table.host)
    if dish.restaurant_id != table.place.id:
        whose = "This order is" if table.shared.restaurant_id is None else f"{name} is ordering"
        raise RuleError("DIFFERENT_RESTAURANT", f"{whose} from {table.place.name}.")
    check_diet(friend, dish)
    try:
        check_orderable(table.host, dish, table.place)
    except RuleError:  # without the reason, which is about the owner
        raise RuleError(
            "NOT_IN_THIS_ORDER", f"{dish.name} can't be part of {name}'s order."
        ) from None


async def _set(
    session: AsyncSession, table: _Table, friend: Friend, dish_id: str, quantity: int
) -> None:
    """The cart changes by as much as this friend does. What is there for others stays."""
    who = table.who
    # From here on, everyone wants what they get. Otherwise a wish that the owner has taken out
    # would grab the next portion that somebody adds.
    for one in table.shared.friends:
        one.wishes = [wish for wish in one.wishes if wish.dish_id in who[one.id]]
        for wish in one.wishes:
            wish.quantity = who[one.id][wish.dish_id]

    before = who[friend.id].get(dish_id, 0)
    there = sum(line.quantity for line in table.lines if line.dish_id == dish_id)
    if quantity != before:
        await change_cart(session, table.host, dish_id, there + quantity - before, "set")
        table.lines = [cart_line(item) for item in await load_items(session, table.host)]

    others = [wish for wish in friend.wishes if wish.dish_id != dish_id]
    mine = next((wish for wish in friend.wishes if wish.dish_id == dish_id), None)
    if quantity and mine is None:
        mine = FriendDish(dish_id=dish_id)
    if quantity:
        mine.quantity = quantity
        others.append(mine)
    friend.wishes = others
    if not table.lines and table.shared.restaurant_id is None:
        table.place = None  # with nothing left in it, anyone can pick again


async def change_friend(session: AsyncSession, token: str, form: FriendUpdate) -> FriendView:
    """An allergy that comes to mind late takes out what this friend has chosen before."""
    table, friend = await _joined(session, token, to_change=True)
    changes = form.model_dump(exclude_none=True, exclude_unset=True)
    if "name" in changes:
        _check_name(table, form.name, of=friend)
    for field, value in changes.items():
        setattr(friend, field, value)
    menu = menus.current().dish
    unsafe = [d for d in table.who[friend.id] if diet.why_blocked(friend, menu[d])]
    for dish_id in unsafe:
        await _set(session, table, friend, dish_id, 0)
    _changed(session, table.shared)
    return _for_friend(table, friend, (menu[dish_id].name for dish_id in unsafe))


async def leave(session: AsyncSession, token: str) -> None:
    """Takes their dishes along."""
    await _remove(session, *await _joined(session, token, to_change=True))


async def _remove(session: AsyncSession, table: _Table, friend: Friend) -> None:
    for dish_id in table.who[friend.id]:
        await _set(session, table, friend, dish_id, 0)
    table.shared.friends.remove(friend)
    _changed(session, table.shared)
    await session.flush()
