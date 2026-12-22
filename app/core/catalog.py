"""Restaurant search and menus.

SQL narrows the catalogue to the user's city. Python does the rest, so the diet and allergen
rules exist once, in core/diet.py, and not a second time as SQL.
"""

import re
from collections import defaultdict
from difflib import get_close_matches
from typing import Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import diet, eta
from app.core.errors import RuleError, not_found
from app.core.untrusted import clean_description
from app.core.views import (
    BlockedDish,
    DishView,
    Menu,
    RestaurantMatch,
    RestaurantView,
    SearchResult,
)
from app.models import Dish, Restaurant, User

SortBy = Literal["rating", "eta", "price"]
DISHES_PER_RESULT = 5

_WORD = re.compile(r"[a-z0-9]+")
_FILLER = set("a an and any at dish dishes food for from in me near of or some the with".split())


async def get_restaurant(session: AsyncSession, restaurant_id: str) -> Restaurant:
    restaurant = await session.get(Restaurant, restaurant_id.strip().upper())
    if restaurant is None:
        raise not_found(
            "UNKNOWN_RESTAURANT",
            f"There is no restaurant with id {restaurant_id!r}. "
            "Use search_restaurants to find the right id.",
        )
    return restaurant


async def get_dish(session: AsyncSession, dish_id: str) -> Dish:
    dish = await session.get(Dish, dish_id.strip().upper())
    if dish is None:
        raise not_found(
            "UNKNOWN_DISH",
            f"There is no dish with id {dish_id!r}. Use get_menu to find the right id.",
        )
    return dish


async def search(
    session: AsyncSession,
    user: User,
    *,
    query: str | None = None,
    cuisine: str | None = None,
    veg_only: bool = False,
    max_price: int | None = None,
    min_rating: float | None = None,
    max_eta_minutes: int | None = None,
    sort_by: SortBy = "rating",
    limit: int = 10,
) -> SearchResult:
    """Open restaurants in the user's city with at least one dish that fits every filter."""
    restaurants = (
        await session.scalars(select(Restaurant).where(Restaurant.city == user.city))
    ).all()
    dishes_by_restaurant = defaultdict(list)
    for dish in await session.scalars(
        select(Dish).join(Restaurant).where(Restaurant.city == user.city)
    ):
        dishes_by_restaurant[dish.restaurant_id].append(dish)

    if cuisine:
        cuisine = _known_cuisine(cuisine, {r.cuisine for r in restaurants})
    words = _words(query)

    def matches(include_name: bool) -> list[tuple[Restaurant, list[Dish]]]:
        found = []
        for r in restaurants:
            if not r.is_open or (cuisine and r.cuisine != cuisine):
                continue
            if min_rating is not None and r.rating < min_rating:
                continue
            travel = eta.travel_minutes(r.lat, r.lng, user.lat, user.lng)
            place = f"{r.name} {r.cuisine}" if include_name else r.cuisine
            dishes = [
                d
                for d in dishes_by_restaurant[r.id]
                if diet.why_blocked(user, d) is None
                and _all_match(words, f"{place} {d.name}")
                and (not veg_only or diet.fits_diet("veg", d))
                and (max_price is None or d.price <= max_price)
                and (max_eta_minutes is None or d.prep_minutes + travel <= max_eta_minutes)
            ]
            if dishes:
                found.append((r, sorted(dishes, key=lambda d: (d.price, d.id))))
        return found

    # "dosa" should find dosas, not every dish at a dessert shop called Dosa Junction. So names
    # of restaurants only count when no dish matches.
    found = matches(include_name=False) or matches(include_name=True)

    results = []
    for r, dishes in found:
        view = restaurant_view(user, r, dishes)
        shown = [dish_view(d) for d in dishes[:DISHES_PER_RESULT]]
        results.append(RestaurantMatch(**view.model_dump(), matching_dishes=shown))
    sort_keys = {
        "rating": lambda m: -m.rating,
        "eta": lambda m: m.eta_minutes,
        "price": lambda m: m.matching_dishes[0].price,
    }
    results.sort(key=lambda m: (sort_keys[sort_by](m), -m.rating, m.restaurant_id))

    named = [r for r in restaurants if words and _is_named(words, r)]
    return SearchResult(
        city=user.city,
        restaurants=results[:limit],
        total_matches=len(results),
        closed_matches=[f"{r.name} ({r.id})" for r in named if not r.is_open],
        note=None
        if results
        else _nothing_found(user.city, words, named, restaurants, dishes_by_restaurant),
    )


async def menu(
    session: AsyncSession,
    user: User,
    restaurant_id: str,
    *,
    query: str | None = None,
    veg_only: bool = False,
    max_price: int | None = None,
    max_spice_level: int | None = None,
) -> Menu:
    """The menu split into what this user can order and what they can't."""
    r = await get_restaurant(session, restaurant_id)
    dishes = (
        await session.scalars(select(Dish).where(Dish.restaurant_id == r.id).order_by(Dish.id))
    ).all()
    words = _words(query)

    allowed, blocked = [], []
    for d in dishes:
        if not _all_match(words, d.name):
            continue
        block = diet.why_blocked(user, d)
        if block:
            blocked.append(BlockedDish(dish_id=d.id, name=d.name, reason=block.reason))
        elif (
            (not veg_only or diet.fits_diet("veg", d))
            and (max_price is None or d.price <= max_price)
            and (max_spice_level is None or d.spice_level <= max_spice_level)
        ):
            allowed.append(d)

    note = None
    if not r.is_open:
        note = f"{r.name} is closed and can't take orders right now."
    elif r.city != user.city:
        note = f"{r.name} is in {r.city}, but the user's address is in {user.city}."
    elif not allowed:
        note = "No dish here fits this user and these filters."
    return Menu(
        restaurant=restaurant_view(user, r, allowed or dishes),
        dishes=[dish_view(d) for d in allowed],
        blocked_dishes=blocked,
        note=note,
    )


def restaurant_view(user: User, r: Restaurant, dishes: list[Dish]) -> RestaurantView:
    description, filtered = clean_description(r.description)
    quickest = min((d.prep_minutes for d in dishes), default=0)
    return RestaurantView(
        restaurant_id=r.id,
        name=r.name,
        city=r.city,
        cuisine=r.cuisine,
        rating=r.rating,
        is_open=r.is_open,
        distance_km=round(eta.distance_km(r.lat, r.lng, user.lat, user.lng), 1),
        eta_minutes=quickest + eta.travel_minutes(r.lat, r.lng, user.lat, user.lng),
        description=description,
        description_filtered=filtered,
    )


def dish_view(d: Dish) -> DishView:
    return DishView(
        dish_id=d.id,
        name=d.name,
        price=d.price,
        veg_type=d.veg_type,
        jain_friendly=d.jain_friendly,
        spice_level=d.spice_level,
        allergens=sorted(diet.dish_allergens(d)),
        prep_minutes=d.prep_minutes,
    )


def _words(query: str | None) -> list[str]:
    """Lowercase words without filler or a plural s: "Dosas from Spice Hub" -> dosa spice hub."""
    words = [w for w in _WORD.findall((query or "").lower()) if w not in _FILLER]
    return [w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words]


def _all_match(words: list[str], text: str) -> bool:
    """Every search word starts some word of the text. So "egg" does not match "veggie"."""
    tokens = _WORD.findall(text.lower())
    return all(any(token.startswith(word) for token in tokens) for word in words)


def _is_named(words: list[str], r: Restaurant) -> bool:
    """The search spells out this restaurant's name. A number, if given, has to be right too."""
    name = _WORD.findall(r.name.lower())
    numbers = [w for w in words if w.isdigit()]
    return all(any(n.startswith(w) for w in words) for n in name if n.isalpha()) and all(
        n in name for n in numbers
    )


def _known_cuisine(wanted: str, cuisines: set[str]) -> str:
    by_key = {"".join(_WORD.findall(c.lower())): c for c in cuisines}
    match = by_key.get("".join(_WORD.findall(wanted.lower())))
    if match is None:
        raise RuleError(
            "UNKNOWN_CUISINE",
            f"No cuisine called {wanted!r} here. Choose from: {', '.join(sorted(cuisines))}.",
            http_status=422,
        )
    return match


def _nothing_found(city, words, named, restaurants, dishes_by_restaurant) -> str:
    """Say why the list is empty, so an assistant can ask a useful question, not guess."""
    if named:
        return " ".join(
            f"{r.name} ({r.id}) has nothing that fits this search; get_menu shows what it has."
            if r.is_open
            else f"{r.name} ({r.id}) is closed and can't take orders right now."
            for r in named
        )
    note = f"No open restaurant in {city} fits this user and these filters."

    names = {r.name.lower(): r.name for r in restaurants}
    similar = get_close_matches(" ".join(words), names, n=3, cutoff=0.75)
    if similar:
        note += f" Restaurants with a similar name: {', '.join(names[n] for n in similar)}."

    vocabulary = {t for r in restaurants for t in _WORD.findall(f"{r.name} {r.cuisine}".lower())}
    for dishes in dishes_by_restaurant.values():
        vocabulary.update(t for d in dishes for t in _WORD.findall(d.name.lower()))
    typos = [w for w in words if w.isalpha() and not any(t.startswith(w) for t in vocabulary)]
    if typos:
        note += f" Nothing here is called {' or '.join(repr(w) for w in typos)}."
        close = {c for w in typos for c in get_close_matches(w, vocabulary, n=2, cutoff=0.75)}
        if close:
            note += f" Did you mean: {', '.join(sorted(close))}?"
    return note
