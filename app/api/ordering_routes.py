"""Restaurants, cart and orders. Each route is a thin wrapper around app/core."""

from functools import partial
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app import db
from app.api import streams
from app.api.deps import CurrentUser
from app.core import again, cart, catalog, checkout, diet, guests, ideas, orders, plan, sky, wording
from app.core.diet import ALLERGENS, DIETS
from app.core.errors import RuleError
from app.core.places import AREAS
from app.core.views import (
    CartView,
    Catalogue,
    DishMatches,
    Id,
    Meals,
    Menu,
    OrderView,
    PlaceOrderResult,
    Preview,
    Refilled,
    SearchResult,
    Words,
)
from app.core.wishes import SortBy, Wishes
from app.genie import ears

router = APIRouter(prefix="/api", tags=["ordering"])
LOOK_EVERY_SECONDS = 10  # at an order, as its minutes count down
Eaters = Annotated[int, Query(ge=0, le=plan.MOST_PEOPLE)]


class CartChange(BaseModel):
    dish_id: Id
    quantity: int = Field(default=1, ge=0, le=cart.MAX_QUANTITY)
    mode: cart.Mode = "add"
    start_new_cart: bool = False
    seen: int | None = Field(
        default=None,
        ge=0,
        le=cart.MAX_QUANTITY,
        description="With `set`: how many were on the screen. What a friend has added or taken "
        "out in the meantime stays that way.",
    )


class WholeCart(BaseModel):
    dishes: dict[Id, Annotated[int, Field(ge=1, le=cart.MAX_QUANTITY)]] = Field(
        min_length=1, max_length=plan.MOST_PEOPLE
    )
    start_new_cart: bool = False


class OrderAgain(BaseModel):
    start_new_cart: bool = False


class PreviewOrder(BaseModel):
    max_total: int | None = Field(default=None, gt=0)


class PlaceOrder(BaseModel):
    confirmation_id: Id


class Meta(BaseModel):
    cities: dict[str, list[str]]
    diets: list[str]
    allergens: list[str]
    people: list[guests.Persona]
    can_hear: bool  # can turn recordings into words, for browsers that can't


@router.get("/meta")
async def choices() -> Meta:
    """The choices for the start page and the sign-up form. Needs no login."""
    return Meta(
        cities={city: list(areas) for city, areas in AREAS.items()},
        diets=list(DIETS),
        allergens=list(ALLERGENS),
        people=guests.personas(),
        can_hear=ears.can_hear(),
    )


@router.get("/sky")
async def the_sky(city: Annotated[str, Query(max_length=40)] = "Bengaluru") -> sky.Sky:
    """The sky over a city now. Needs no login, as the start page shows it too."""
    return sky.over(city)


@router.get("/ideas")
async def what_to_have(user: CurrentUser) -> ideas.Ideas:
    """What suits this person now, by the weather and the hour, for the search box and Genie."""
    async with db.reading() as session:
        return await ideas.ideas(session, user)


@router.get("/catalogue")
async def get_catalogue(user: CurrentUser) -> Catalogue:
    """Every dish in the user's city, about 500, so filters and sliders react at once."""
    async with db.reading() as session:
        everything = await catalog.catalogue(session, user)
    for dish in everything.dishes:
        dish.blocked = wording.note_for_person(dish.blocked)
    return everything


@router.get("/dishes")
async def search_dishes(user: CurrentUser, q: Words) -> DishMatches:
    """For the search box: every dish that "spicy veg under 300" points at."""
    async with db.reading() as session:
        found = await catalog.matching_dishes(session, user, q)
    for match in found.blocked_matches:
        match.reason = wording.for_person(match.reason)
    found.note = wording.note_for_person(found.note)
    return found


@router.get("/understand")
async def understand(user: CurrentUser, q: Words) -> Wishes:
    """Reads "spicy veg under 300" as filters."""
    return catalog.understand(q)


@router.get("/meals")
async def plan_a_meal(
    user: CurrentUser,
    jain: Eaters = 0,
    veg: Eaters = 0,
    eggetarian: Eaters = 0,
    nonveg: Eaters = 0,
    max_total: Annotated[int | None, Query(gt=0)] = None,
    max_eta: Annotated[int | None, Query(gt=0)] = None,
    max_spice: Annotated[int | None, Query(ge=0, le=5)] = None,
    cuisine: Words = "",
    without: Annotated[list[Literal[*ALLERGENS]], Query(max_length=len(ALLERGENS))] = [],  # noqa: B006
) -> Meals:
    """Meals for a group in which not everyone eats the same. Nothing is put in the cart."""
    group: dict[str, int] = {}
    eaters = {"jain": jain, "veg": veg, "eggetarian": eggetarian, "nonveg": nonveg}
    for eats, people in eaters.items():
        if people:  # an account only ever orders what its own diet allows
            eats = diet.stricter(eats, user.diet)
            group[eats] = group.get(eats, 0) + people
    if not 1 <= sum(group.values()) <= plan.MOST_PEOPLE:
        raise RuleError("BAD_GROUP", f"Plan for 1 to {plan.MOST_PEOPLE} people.", 422)
    async with db.reading() as session:
        return await plan.plan(
            partial(catalog.search, session, user, dishes_each=10),
            group,
            food=cuisine,
            rules=", ".join(f"no {diet.in_words([tag])}" for tag in without),
            max_total=max_total,
            max_eta_minutes=max_eta,
            max_spice_level=max_spice,
        )


@router.get("/restaurants")
async def search_restaurants(
    user: CurrentUser,
    q: Words | None = None,
    cuisine: Words | None = None,
    veg: bool = False,
    max_price: Annotated[int | None, Query(gt=0)] = None,
    min_rating: Annotated[float | None, Query(ge=0, le=5)] = None,
    max_eta: Annotated[int | None, Query(gt=0)] = None,
    min_spice: Annotated[int | None, Query(ge=0, le=5)] = None,
    max_spice: Annotated[int | None, Query(ge=0, le=5)] = None,
    sort_by: SortBy | None = None,
    limit: Annotated[int, Query(ge=1, le=20)] = 20,
) -> SearchResult:
    async with db.reading() as session:
        return await catalog.search(
            session,
            user,
            query=q,
            cuisine=cuisine,
            veg_only=veg,
            max_price=max_price,
            min_rating=min_rating,
            max_eta_minutes=max_eta,
            min_spice_level=min_spice,
            max_spice_level=max_spice,
            sort_by=sort_by,
            limit=limit,
        )


@router.get("/restaurants/{restaurant_id}/menu")
async def get_menu(
    restaurant_id: Id,
    user: CurrentUser,
    q: Words | None = None,
    veg: bool = False,
    max_price: Annotated[int | None, Query(gt=0)] = None,
    min_spice: Annotated[int | None, Query(ge=0, le=5)] = None,
    max_spice: Annotated[int | None, Query(ge=0, le=5)] = None,
) -> Menu:
    async with db.reading() as session:
        return await catalog.menu(
            session,
            user,
            restaurant_id,
            query=q,
            veg_only=veg,
            max_price=max_price,
            min_spice_level=min_spice,
            max_spice_level=max_spice,
        )


@router.get("/cart")
async def view_cart(user: CurrentUser) -> CartView:
    async with db.reading() as session:
        now = await cart.cart_view(session, user)
    now.note = wording.note_for_person(now.note)
    return now


@router.post("/cart")
async def change_cart(change: CartChange, user: CurrentUser) -> CartView:
    async with db.transaction() as session:
        now = await cart.change_cart(session, user, **change.model_dump())
    now.note = wording.note_for_person(now.note)
    return now


@router.put("/cart")
async def fill_cart(whole: WholeCart, user: CurrentUser) -> CartView:
    """A planned meal becomes the cart. Every dish is checked as if it was added by hand."""
    async with db.transaction() as session:
        now = await cart.fill_cart(session, user, whole.dishes, whole.start_new_cart)
    now.note = wording.note_for_person(now.note)
    return now


@router.post("/orders/preview")
async def preview_order(user: CurrentUser, body: PreviewOrder | None = None) -> Preview:
    async with db.transaction() as session:
        return await checkout.preview(session, user, body.max_total if body else None)


@router.post("/orders")
async def place_order(body: PlaceOrder, user: CurrentUser) -> PlaceOrderResult:
    async with db.transaction() as session:
        return await checkout.place(session, user, body.confirmation_id)


@router.get("/orders")
async def list_orders(user: CurrentUser) -> list[OrderView]:
    async with db.reading() as session:
        return await orders.list_orders(session, user)


@router.get("/orders/{order_id}")
async def track_order(order_id: Id, user: CurrentUser) -> OrderView:
    async with db.reading() as session:
        return await orders.track(session, user, order_id)


@router.get("/orders/{order_id}/live")
async def follow_order(order_id: Id, user: CurrentUser) -> StreamingResponse:
    """Server-sent events: the order now, at every change, and at least every ten seconds."""

    async def look() -> OrderView:
        async with db.reading() as session:
            return await orders.track(session, user, order_id)

    def soon(order: OrderView) -> float | None:
        change = orders.seconds_to_next_change(order)
        return None if change is None else min(change + 0.05, LOOK_EVERY_SECONDS)

    return await streams.follow(user.id, look, soon)


@router.post("/orders/{order_id}/cancel")
async def cancel_order(order_id: Id, user: CurrentUser) -> OrderView:
    async with db.transaction() as session:
        return await orders.cancel(session, user, order_id)


@router.post("/orders/{order_id}/again")
async def order_again(order_id: Id, body: OrderAgain, user: CurrentUser) -> Refilled:
    """Fills the cart with the dishes of a past order. It orders nothing."""
    async with db.transaction() as session:
        filled = await again.order_again(session, user, order_id, body.start_new_cart)
    return _refilled_for_person(filled)


@router.post("/orders/{order_id}/change")
async def change_order(order_id: Id, body: OrderAgain, user: CurrentUser) -> Refilled:
    """Cancels an order that was just sent, and puts its dishes back into the cart."""
    async with db.transaction() as session:
        filled = await again.change_order(session, user, order_id, body.start_new_cart)
    return _refilled_for_person(filled)


def _refilled_for_person(filled: Refilled) -> Refilled:
    filled.cart.note = wording.note_for_person(filled.cart.note)
    filled.left_out = [wording.for_person(reason) for reason in filled.left_out]
    return filled
