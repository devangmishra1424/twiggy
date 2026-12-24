"""Restaurant search and menus.

A search that finds nothing still answers: it says why, and lists the closest dishes that are safe
for this user, clearly marked as something else than what they asked for.
"""

from collections import Counter
from collections.abc import Callable, Iterable
from typing import NamedTuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.core import diet, eta, hindi, menus, moods, places, recommend, untrusted, weather
from app.core.errors import RuleError, not_found
from app.core.explain import (
    beyond_the_limits,
    blocked_matches,
    what_was_not_checked,
    why_empty,
)
from app.core.match import (
    Named,
    Option,
    about,
    add_cuisine,
    as_they_like,
    is_wanted_food,
    matches,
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
    BlockedMatch,
    Catalogue,
    CatalogueDish,
    DishMatches,
    DishOption,
    DishView,
    Menu,
    RestaurantMatch,
    RestaurantView,
    SearchResult,
    SuggestedDish,
    rupees,
)
from app.core.wishes import SortBy, Wishes, describe, food_words, read_wishes, tokens
from app.models import Dish, Restaurant, User

MAX_RESULTS = 20
DISHES_PER_RESULT = 5
ALTERNATIVES = 6


async def get_restaurant(session: AsyncSession, restaurant_id: str) -> Restaurant:
    restaurant = await session.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise _unknown_restaurant(restaurant_id)
    return restaurant


async def get_dish(session: AsyncSession, dish_id: str) -> Dish:
    dish = await session.get(Dish, dish_id.strip().upper())
    if dish is None:
        raise not_found(
            "UNKNOWN_DISH",
            f"There is no dish with id {dish_id!r}. Use get_menu to find the right id.",
        )
    return dish


def _unknown_restaurant(wanted: str) -> RuleError:
    return not_found(
        "UNKNOWN_RESTAURANT",
        f"There is no restaurant with id {wanted!r}. Use search_restaurants to find the right id.",
    )


async def options_at(
    session: AsyncSession,
    user: User,
    restaurants: list[Restaurant],
    meal: str | None = None,
    said: moods.Weather | None = None,
) -> list[Option]:
    """Every dish at these places, with what this user needs to know about each."""
    taste = await recommend.taste_of(session, user, meal, said)
    options = []
    for r in restaurants:
        travel = eta.travel_minutes(r.lat, r.lng, user.lat, user.lng)
        for dish in menus.current().dishes[r.id]:
            minutes = dish.prep_minutes + travel
            points, why = recommend.score(dish, r, minutes, user.budget, taste)
            options.append(
                Option(
                    dish=dish,
                    restaurant=r,
                    eta_minutes=minutes,
                    block=diet.why_blocked(user, dish),
                    score=points,
                    why=why,
                    ordered_before=recommend.base_name(dish.name) in taste.dishes,
                    words=food_words(dish.name, r.cuisine),
                )
            )
    return options


class Found(NamedTuple):
    """Everything that a search turned up."""

    wishes: Wishes
    named: Named
    order: SortBy
    asked: set[str]
    about: list[Option]  # what the words point at
    safe: list[Option]  # what this user can have of that
    fits: list[Option]  # and what is within every limit, the best match first
    others: list[Option]  # what else this user can have
    note: str | None

    @property
    def understood_as(self) -> str | None:
        parts = [describe(self.wishes), self.named.label and f"from {self.named.label}"]
        return ", ".join(filter(None, parts)) or None

    @property
    def alternatives(self) -> list[Option]:
        return [] if self.fits else _alternatives(self)

    @property
    def blocked(self) -> list[BlockedMatch]:
        return blocked_matches(self.about) if self.wishes.dishes else []


async def _find(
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
) -> Found:
    catalogue = menus.current()
    city_places = catalogue.in_city(user.city)

    query = hindi.in_latin(query or "")
    named = named_places(query, catalogue.restaurants)
    text, elsewhere = places.take_out_places(named.rest, user.city)
    wishes = read_wishes(text, catalogue.vocabulary)
    add_cuisine(wishes, read_wishes(cuisine or "", catalogue.vocabulary))
    tighten(
        wishes,
        max_price=max_price,
        min_rating=min_rating,
        max_eta_minutes=max_eta_minutes,
        min_spice_level=min_spice_level,
        max_spice_level=max_spice_level,
    )
    if veg_only:
        _only_veg(wishes)
    order = sort_by or wishes.sort_by or "recommended"
    outside = _look_outside(wishes, user.city)

    open_places = [r for r in city_places if r.is_open]
    meal = recommend.meal_named(query)
    here = await options_at(session, user, open_places, meal, wishes.weather)
    chosen = here
    if named.label:
        ids = {r.id for r in named.places}
        chosen = [o for o in here if o.restaurant.id in ids]

    found = about(chosen, wishes)
    safe = [o for o in found if o.block is None and is_wanted_food(o, wishes)]
    others = [o for o in chosen or here if o.block is None and is_wanted_food(o, wishes)]
    asked = set(tokens(query))
    fits = as_they_like([o for o in safe if within_limits(o, wishes)], wishes)
    fits.sort(key=lambda o: rank(o, order, asked))

    notes = [outside] if outside else []
    if elsewhere := elsewhere or _other_city(city, user.city):
        notes.append(
            f"This searched {user.city}, because only restaurants in the city of the user's "
            f"address can deliver. Not {elsewhere}."
        )
    if not fits:
        notes.append(why_empty(user, named, wishes, city_places, here, found, safe))
        if not safe and others and not any(within_limits(o, wishes) for o in others):
            notes.append(f"Nothing else fits either: {beyond_the_limits(wishes, others)}.")
    elif not (named.label or describe(wishes) or sort_by):
        notes.append(
            "No preference was given, so these are general picks. If the user has not said what "
            "they feel like, ask one short question before choosing for them."
        )
    cheapest = min((o.dish.price for o in fits), default=0)
    if user.budget is not None and cheapest > user.budget and wishes.max_price is None:
        notes.append(
            f"Everything that matches costs more than the user's usual {rupees(user.budget)} "
            f"budget. The cheapest is {rupees(cheapest)}. Tell them before adding it."
        )
    notes += what_was_not_checked(user, wishes)
    note = " ".join(notes) or None
    return Found(wishes, named, order, asked, found, safe, fits, others, note)


async def search(
    session: AsyncSession,
    user: User,
    *,
    limit: int = 10,
    dishes_each: int = DISHES_PER_RESULT,
    **filters,
) -> SearchResult:
    """Open restaurants in the user's city with at least one dish that fits every wish.

    The filters are those of `_find`."""
    found = await _find(session, user, **filters)
    wanted = found.wishes.dishes
    by_place: dict[Restaurant, list[Option]] = {}
    for o in found.fits:
        by_place.setdefault(o.restaurant, []).append(o)
    ranked = list(by_place)
    if found.order == "rating":
        ranked.sort(key=lambda r: -r.rating)
    if len(wanted) > 1:  # "dosa and vada": a place that has both comes first
        ranked.sort(key=lambda r: -sum(any(matches(o, d) for o in by_place[r]) for d in wanted))
    return SearchResult(
        city=user.city,
        understood_as=found.understood_as,
        restaurants=[
            _match(user, r, varied(by_place[r], dishes_each, wanted), by_place[r])
            for r in ranked[: max(1, min(limit, MAX_RESULTS))]
        ],
        total_matches=len(ranked),
        blocked_matches=found.blocked,
        alternatives=[option_view(o) for o in found.alternatives],
        note=found.note,
    )


async def matching_dishes(session: AsyncSession, user: User, query: str) -> DishMatches:
    """The same search for the web app, which has all dishes already and shows every match."""
    found = await _find(session, user, query=query)
    return DishMatches(
        understood_as=found.understood_as,
        dish_ids=[o.dish.id for o in found.fits],
        closest=[o.dish.id for o in found.alternatives],
        blocked_matches=found.blocked,
        note=found.note,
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
    r = menus.current().restaurant(restaurant_id)
    if r is None:
        raise _unknown_restaurant(restaurant_id)
    wishes = read_wishes(hindi.in_latin(query or ""), menus.current().vocabulary)
    tighten(
        wishes,
        max_price=max_price,
        min_spice_level=min_spice_level,
        max_spice_level=max_spice_level,
    )
    if veg_only:
        _only_veg(wishes)
    outside = _look_outside(wishes, user.city)

    options = await options_at(session, user, [r])
    found = about(options, wishes)
    allowed = [
        o
        for o in found
        if o.block is None and is_wanted_food(o, wishes) and within_limits(o, wishes)
    ]
    allowed = as_they_like(allowed, wishes)
    notes = [outside] if outside else []
    if not r.is_open:
        notes.append(f"{r.name} is closed and can't take orders right now.")
    elif r.city != user.city:
        notes.append(f"{r.name} is in {r.city}, but the user's address is in {user.city}.")
    elif not allowed:
        notes.append("No dish here fits this user and these filters.")
    return Menu(
        restaurant=restaurant_view(user, r, [o.dish for o in allowed or options]),
        dishes=[DishView(**dish_fields(o.dish, o.eta_minutes)) for o in allowed],
        blocked_dishes=[
            BlockedDish(dish_id=o.dish.id, name=o.dish.name, reason=o.block.reason)
            for o in found
            if o.block
        ],
        note=" ".join(notes + what_was_not_checked(user, wishes)) or None,
    )


async def catalogue(session: AsyncSession, user: User) -> Catalogue:
    options = await options_at(session, user, menus.current().in_city(user.city))
    options.sort(key=lambda o: (-o.score, o.dish.id))
    dishes: dict[Restaurant, list[Dish]] = {}
    for o in options:
        dishes.setdefault(o.restaurant, []).append(o.dish)
    return Catalogue(
        city=user.city,
        restaurants=[restaurant_view(user, r, ds) for r, ds in dishes.items()],
        dishes=[
            CatalogueDish(
                **dish_fields(o.dish, o.eta_minutes),
                why=[reason for reason in o.why if not reason.startswith(recommend.PLAIN_FACTS)],
                restaurant_id=o.restaurant.id,
                blocked=o.block.reason if o.block else None,
            )
            for o in options
        ],
    )


async def finds_something(session: AsyncSession, user: User) -> Callable[[str], bool]:
    """A test for searches: is there anything that this user can order from now?"""
    open_places = [r for r in menus.current().in_city(user.city) if r.is_open]
    options = [o for o in await options_at(session, user, open_places) if o.block is None]

    def finds(query: str) -> bool:
        wishes = understand(query)
        _look_outside(wishes, user.city)
        fits = [
            o
            for o in about(options, wishes)
            if is_wanted_food(o, wishes)
            and within_limits(o, wishes)
            and (wishes.weather is None or moods.is_good_in(o.dish.name, wishes.weather))
        ]
        return bool(as_they_like(fits, wishes)) and not wishes.tastes

    return finds


async def cuisines_for(
    session: AsyncSession, user: User, unwanted: Callable[[str], object] = lambda dish_id: None
) -> list[str]:
    """The cuisines this user can order from now, the most suitable first. Those where they can't
    have most of the dishes come last, such as seafood for someone who is allergic to it.
    `unwanted` tells from the id of a dish if anything else speaks against it."""
    open_places = [r for r in menus.current().in_city(user.city) if r.is_open]
    options = await options_at(session, user, open_places)
    fitting = [o for o in options if o.block is None and not unwanted(o.dish.id)]
    dishes = Counter(o.restaurant.cuisine for o in options)
    left = Counter(o.restaurant.cuisine for o in fitting)

    def rank(o: Option) -> tuple:
        cuisine = o.restaurant.cuisine
        return left[cuisine] * 2 < dishes[cuisine], -o.score, o.dish.id

    return list(dict.fromkeys(o.restaurant.cuisine for o in sorted(fitting, key=rank)))


def understand(text: str) -> Wishes:
    """The filters behind a sentence, for the search box and for Genie."""
    # The number in "Spice House 105" is not a price.
    text = named_places(hindi.in_latin(text), menus.current().restaurants).rest
    return read_wishes(places.take_out_places(text, "")[0], menus.current().vocabulary)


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
        **dish_fields(o.dish, o.eta_minutes),
        why=o.why,
        restaurant_id=o.restaurant.id,
        restaurant_name=o.restaurant.name,
        cuisine=o.restaurant.cuisine,
    )


def dish_fields(d: Dish, eta_minutes: int) -> dict:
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
        "eta_minutes": eta_minutes,
    }


def _match(user: User, r: Restaurant, shown: list[Option], every: list[Option]) -> RestaurantMatch:
    view = restaurant_view(user, r, [o.dish for o in every])
    dishes = [SuggestedDish(**dish_fields(o.dish, o.eta_minutes), why=o.why) for o in shown]
    return RestaurantMatch(**view.model_dump(), matching_dishes=dishes)


def _look_outside(w: Wishes, city: str) -> str | None:
    """Puts the weather in the place of "for this weather", and says what it is."""
    if w.weather != "now":
        return None
    outside = weather.now_in(city)
    w.weather = outside.kind if outside else None
    if not outside:
        return f"The weather in {city} is not known right now."
    return outside.and_who_says_so + ("" if outside.kind else " That goes with any food.")


def _only_veg(w: Wishes) -> None:
    """The filter. It also holds when the words name a chicken dish."""
    w.diet, w.diet_for_all = "jain" if w.diet == "jain" else "veg", True


def _alternatives(found: Found) -> list[Option]:
    w, safe = found.wishes, found.safe
    cuisines = {o.restaurant.cuisine for o in found.about}
    wanted = " ".join(w.dishes).split()
    similar = sorted(
        [o for o in found.others if within_limits(o, w)] or ([] if safe else found.others),
        key=lambda o: (
            missed_by(o, w),
            -overlap(o, wanted),
            o.restaurant.cuisine not in cuisines,
            -o.score,
            o.dish.id,
        ),
    )
    # The right food at the wrong price or time, and then other food within the limits.
    nearest = sorted(safe, key=lambda o: (missed_by(o, w), rank(o, found.order, found.asked)))
    closest = varied(nearest, ALTERNATIVES // 2 if similar else ALTERNATIVES)
    return closest + varied(similar, ALTERNATIVES - len(closest))


def _other_city(asked: str | None, home: str) -> str | None:
    """The city in the `city` filter, unless it is the user's own."""
    if not asked:
        return None
    rest, elsewhere = places.take_out_places(asked, home)
    return elsewhere or (asked if rest == asked else None)
