"""Restaurant search and menus.

SQL narrows the catalogue to the user's city. Python does the rest, so the diet and allergen
rules exist once, in core/diet.py, and not a second time as SQL.

A search that finds nothing still answers: it says why, and lists the closest dishes that are safe
for this user, clearly marked as something else than what they asked for.
"""

from collections.abc import Iterable

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import diet, eta, places, recommend, untrusted
from app.core.errors import not_found
from app.core.explain import blocked_matches, why_empty
from app.core.match import (
    Option,
    has_words,
    is_wanted_food,
    missed_by,
    named_places,
    overlap,
    rank,
    tighten,
    varied,
    within_limits,
)
from app.core.views import (
    BlockedDish,
    Catalogue,
    CatalogueDish,
    DishOption,
    DishView,
    Menu,
    RestaurantMatch,
    RestaurantView,
    SearchResult,
    SuggestedDish,
)
from app.core.wishes import SortBy, Wishes, cuisine_tokens, describe, read_wishes, tokens
from app.models import Dish, Restaurant, User

MAX_RESULTS = 20
DISHES_PER_RESULT = 5
ALTERNATIVES = 6


async def get_restaurant(session: AsyncSession, restaurant_id: str) -> Restaurant:
    """By id, or by the exact name, which is unique."""
    wanted = restaurant_id.strip()
    restaurant = await session.get(Restaurant, wanted.upper()) or await session.scalar(
        select(Restaurant).where(func.lower(Restaurant.name) == wanted.lower())
    )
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


async def options_near(session: AsyncSession, user: User) -> list[Option]:
    """Every dish in the user's city, closed restaurants included."""
    taste = await recommend.taste_of(session, user)
    rows = await session.execute(
        select(Dish, Restaurant)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .where(Restaurant.city == user.city)
        .order_by(Dish.id)
    )
    options = []
    for dish, r in rows:
        minutes = dish.prep_minutes + eta.travel_minutes(r.lat, r.lng, user.lat, user.lng)
        points, why = recommend.score(dish, r, minutes, user, taste)
        options.append(Option(dish, r, minutes, diet.why_blocked(user, dish), points, why))
    return options


async def search(
    session: AsyncSession,
    user: User,
    *,
    query: str | None = None,
    city: str | None = None,
    cuisine: str | None = None,
    veg_only: bool = False,
    max_price: int | None = None,
    min_rating: float | None = None,
    max_eta_minutes: int | None = None,
    min_spice_level: int | None = None,
    max_spice_level: int | None = None,
    sort_by: SortBy | None = None,
    limit: int = 10,
) -> SearchResult:
    """Open restaurants in the user's city with at least one dish that fits every wish."""
    every_place = (await session.scalars(select(Restaurant).order_by(Restaurant.id))).all()
    named = named_places(query or "", every_place)
    wishes = read_wishes(named.rest, await _vocabulary(session, every_place))
    tighten(
        wishes,
        max_price=max_price,
        min_rating=min_rating,
        max_eta_minutes=max_eta_minutes,
        min_spice_level=min_spice_level,
        max_spice_level=max_spice_level,
    )
    wishes.words += [w for w in tokens(cuisine or "") if w != "food" and w not in wishes.words]
    if veg_only and wishes.diet != "jain":
        wishes.diet = "veg"
    order = sort_by or wishes.sort_by or "recommended"

    here = [o for o in await options_near(session, user) if o.restaurant.is_open]
    chosen = here
    if named.label:
        ids = {r.id for r in named.places}
        chosen = [o for o in here if o.restaurant.id in ids]

    about = [o for o in chosen if has_words(o, wishes.words)]
    safe = [o for o in about if o.block is None and is_wanted_food(o, wishes)]
    fits = [o for o in safe if within_limits(o, wishes)]
    asked = set(tokens(query or ""))
    fits.sort(key=lambda o: rank(o, order, asked))

    notes = []
    if city and places.city_key(city) != places.city_key(user.city):
        notes.append(
            f"This searched {user.city}, because only restaurants in the city of the user's "
            f"address can deliver. Not {city}."
        )
    if not fits:
        city_places = [r for r in every_place if r.city == user.city]
        notes.append(why_empty(user.city, named, wishes, city_places, here, about, safe))
    elif not (named.label or describe(wishes) or cuisine or sort_by):
        notes.append(
            "No preference was given, so these are general picks. If the user has not said what "
            "they feel like, ask one short question before choosing for them."
        )
    if wishes.cannot_check:
        notes.append(
            f"The menus don't say which dishes contain {' or '.join(wishes.cannot_check)}, so "
            "this could not be checked. Tell the user."
        )

    ranked = list(dict.fromkeys(o.restaurant for o in fits))
    if order == "rating":
        ranked.sort(key=lambda r: -r.rating)
    return SearchResult(
        city=user.city,
        understood_as=describe(wishes),
        restaurants=[
            _match(user, r, [o for o in fits if o.restaurant is r])
            for r in ranked[: max(1, min(limit, MAX_RESULTS))]
        ],
        total_matches=len(ranked),
        blocked_matches=blocked_matches(about) if wishes.words else [],
        alternatives=[]
        if fits
        else _alternatives(wishes, order, asked, chosen or here, about, safe),
        note=" ".join(notes) or None,
    )


async def menu(
    session: AsyncSession,
    user: User,
    restaurant_id: str,
    *,
    query: str | None = None,
    veg_only: bool = False,
    max_price: int | None = None,
    min_spice_level: int | None = None,
    max_spice_level: int | None = None,
) -> Menu:
    """The menu split into what this user can order and what they can't."""
    r = await get_restaurant(session, restaurant_id)
    dishes = (
        await session.scalars(select(Dish).where(Dish.restaurant_id == r.id).order_by(Dish.id))
    ).all()
    travel = eta.travel_minutes(r.lat, r.lng, user.lat, user.lng)
    vocabulary = {w for d in dishes for w in tokens(d.name)} | cuisine_tokens(r.cuisine)
    wishes = read_wishes(query or "", vocabulary)
    tighten(
        wishes,
        max_price=max_price,
        min_spice_level=min_spice_level,
        max_spice_level=max_spice_level,
    )
    if veg_only and wishes.diet != "jain":
        wishes.diet = "veg"

    allowed, blocked = [], []
    for d in dishes:
        o = Option(d, r, d.prep_minutes + travel, diet.why_blocked(user, d), 0, [])
        if not has_words(o, wishes.words):
            continue
        if o.block:
            blocked.append(BlockedDish(dish_id=d.id, name=d.name, reason=o.block.reason))
        elif is_wanted_food(o, wishes) and within_limits(o, wishes):
            allowed.append(o)

    note = None
    if not r.is_open:
        note = f"{r.name} is closed and can't take orders right now."
    elif r.city != user.city:
        note = f"{r.name} is in {r.city}, but the user's address is in {user.city}."
    elif not allowed:
        note = "No dish here fits this user and these filters."
    return Menu(
        restaurant=restaurant_view(user, r, [o.dish for o in allowed] or dishes),
        dishes=[DishView(**_dish_fields(o)) for o in allowed],
        blocked_dishes=blocked,
        note=note,
    )


async def catalogue(session: AsyncSession, user: User) -> Catalogue:
    options = sorted(await options_near(session, user), key=lambda o: (-o.score, o.dish.id))
    dishes: dict[Restaurant, list[Dish]] = {}
    for o in options:
        dishes.setdefault(o.restaurant, []).append(o.dish)
    return Catalogue(
        city=user.city,
        restaurants=[restaurant_view(user, r, ds) for r, ds in dishes.items()],
        dishes=[
            CatalogueDish(
                **_dish_fields(o),
                why=o.why,
                restaurant_id=o.restaurant.id,
                blocked=o.block.reason if o.block else None,
            )
            for o in options
        ],
    )


async def understand(session: AsyncSession, text: str) -> Wishes:
    """The filters behind a sentence, for the search box."""
    every_place = (await session.scalars(select(Restaurant))).all()
    return read_wishes(text, await _vocabulary(session, every_place))


def restaurant_view(user: User, r: Restaurant, dishes: Iterable[Dish]) -> RestaurantView:
    quickest = min((d.prep_minutes for d in dishes), default=0)
    return RestaurantView(
        restaurant_id=r.id,
        name=r.name,
        city=r.city,
        cuisine=r.cuisine,
        rating=r.rating,
        price_band=r.price_band,
        is_open=r.is_open,
        open_hours=r.open_hours,
        distance_km=round(eta.distance_km(r.lat, r.lng, user.lat, user.lng), 1),
        eta_minutes=quickest + eta.travel_minutes(r.lat, r.lng, user.lat, user.lng),
        description=untrusted.safe_description(r),
        planted_text_withheld=untrusted.has_planted_orders(r),
    )


def option_view(o: Option) -> DishOption:
    return DishOption(
        **_dish_fields(o),
        why=o.why,
        restaurant_id=o.restaurant.id,
        restaurant_name=o.restaurant.name,
        cuisine=o.restaurant.cuisine,
    )


def _dish_fields(o: Option) -> dict:
    d = o.dish
    return {
        "dish_id": d.id,
        "name": d.name,
        "price": d.price,
        "veg_type": d.veg_type,
        "jain_friendly": d.jain_friendly,
        "spice_level": d.spice_level,
        "allergens": sorted(diet.dish_allergens(d)),
        "rating": d.rating,
        "prep_minutes": d.prep_minutes,
        "eta_minutes": o.eta_minutes,
    }


def _match(user: User, r: Restaurant, options: list[Option]) -> RestaurantMatch:
    shown = [
        SuggestedDish(**_dish_fields(o), why=o.why) for o in varied(options, DISHES_PER_RESULT)
    ]
    view = restaurant_view(user, r, [o.dish for o in options])
    return RestaurantMatch(**view.model_dump(), matching_dishes=shown)


def _alternatives(
    w: Wishes,
    order: SortBy,
    asked: set[str],
    here: list[Option],
    about: list[Option],
    safe: list[Option],
) -> list[DishOption]:
    if safe:  # right food, wrong price or time: show the nearest misses
        closest = sorted(safe, key=lambda o: (missed_by(o, w), rank(o, order, asked)))
    else:
        cuisines = {o.restaurant.cuisine for o in about}
        edible = [o for o in here if o.block is None and is_wanted_food(o, w)]
        closest = sorted(
            [o for o in edible if within_limits(o, w)] or edible,
            key=lambda o: (
                -overlap(o, w.words),
                o.restaurant.cuisine not in cuisines,
                -o.score,
                o.dish.id,
            ),
        )
    return [option_view(o) for o in varied(closest, ALTERNATIVES)]


async def _vocabulary(session: AsyncSession, places: list[Restaurant]) -> set[str]:
    names = await session.scalars(select(Dish.name).distinct())
    words = {w for name in names for w in tokens(name)}
    return words.union(*(cuisine_tokens(r.cuisine) for r in places))
