"""A whole meal for several people: different dishes from one kitchen, something for everyone, and
one budget for all of it.

It uses nothing but what a search returns. So Genie, which only has the tools of /mcp, plans the
same meals as the web app.
"""

from collections.abc import Awaitable, Callable, Iterator
from itertools import combinations

from app.core import diet
from app.core.recommend import ABOUT_THE_KITCHEN, ORDERED_BEFORE, SIDES, base_name
from app.core.views import Meal, Meals, PlannedDish, RestaurantMatch, SearchResult, rupees

MOST_PEOPLE = 20
_MOST_MEALS = 9
_VARIED = 3  # different dishes
_NO_MEAL = "Desserts"  # unless they ask for it
# How to search without one of the limits, so that what comes is as close to it as possible.
_CLOSEST = {"max_price": "price", "max_eta_minutes": "eta"}

Search = Callable[..., Awaitable[SearchResult]]


async def plan(
    search: Search,
    group: dict[str, int],
    *,
    food: str = "",
    rules: str = "",
    max_total: int | None = None,
    **limits: int | None,
) -> Meals:
    """`group` says how many people keep to which diet, such as {"jain": 1, "nonveg": 3}.

    `food` is what they feel like, `rules` what has to stay out for all of them, both in the words
    of a search. So are the other limits.
    """
    people = sum(group.values())
    limits = {name: limit for name, limit in limits.items() if limit is not None}
    if max_total:
        limits["max_price"] = max(1, max_total // people)  # an equal share for everyone
    for given_up in _least_first(limits):
        kept = {name: limit for name, limit in limits.items() if name not in given_up}
        if given_up and given_up[0] in _CLOSEST:
            kept["sort_by"] = _CLOSEST[given_up[0]]
        found = {}
        for eats in sorted(group, key=diet.strictness, reverse=True):
            query = ", ".join(filter(None, [food, _only(eats), rules]))
            found[eats] = (await search(query=query, limit=20, **kept)).restaurants
            if not found[eats]:
                break
        else:
            if meals := _meals(found, group, any_kitchen=not food):
                note = _what_was_given_up(given_up, people, max_total, limits)
                if note:
                    note += " This comes closest." if len(meals) == 1 else " These come closest."
                return Meals(people=people, meals=_in_order(meals, given_up), note=note)
    return Meals(people=people, meals=[], note="No open kitchen has something for all of you.")


def _only(eats: str) -> str:
    return "" if eats == "nonveg" else f"only {diet.DIET_NAMES[eats].lower()}"


def _least_first(limits: dict[str, int]) -> Iterator[tuple[str, ...]]:
    """What to do without if nothing fits: first nothing, then one of the limits, then two."""
    order = [n for n in ("max_price", "max_eta_minutes", "max_spice_level") if n in limits]
    for size in range(len(order) + 1):
        yield from combinations(order, size)


def _meals(
    found: dict[str, list[RestaurantMatch]], group: dict[str, int], any_kitchen: bool
) -> list[Meal]:
    """One meal from each kitchen that has something for everyone. The best match comes first."""
    menus = {eats: {place.restaurant_id: place for place in found[eats]} for eats in found}
    ranks = {eats: list(menus[eats]) for eats in menus}
    kitchens = set.intersection(*map(set, menus.values()))
    first, *_ = menus.values()
    if any_kitchen:
        kitchens = {k for k in kitchens if first[k].cuisine != _NO_MEAL}
    meals = [
        _meal(first[k], [(eats, group[eats], menus[eats][k].matching_dishes) for eats in menus])
        for k in sorted(kitchens, key=lambda k: (sum(r.index(k) for r in ranks.values()), k))
    ]
    # Four plates of pani puri are not much of a dinner, if another kitchen has more to offer.
    return sorted(meals, key=lambda meal: len(meal.dishes) < min(_VARIED, sum(group.values())))


def _meal(place: RestaurantMatch, menus: list[tuple]) -> Meal:
    """Everyone gets one portion, and no dish comes twice while there is another one. Who may eat
    the least is served first."""
    plates: dict[str, PlannedDish] = {}
    others = {}
    for eats, people, dishes in menus:
        kinds = {}  # a large and a regular dosa are no variety
        for dish in dishes:
            kinds.setdefault(base_name(dish.name), dish)
        mains = [kind for kind in kinds if kind not in SIDES] or list(kinds)
        for _ in range(people):
            kind = min(mains, key=lambda kind: plates[kind].quantity if kind in plates else 0)
            if kind in plates:
                plates[kind].quantity += 1
            else:
                plates[kind] = PlannedDish(**kinds[kind].model_dump(), quantity=1, picked_for=eats)
        others |= kinds
    chosen = list(plates.values())
    total = sum(dish.price * dish.quantity for dish in chosen)
    known = [kind for kind, dish in plates.items() if ORDERED_BEFORE in dish.why]
    why = [f"You had the {known[0]} before"] if known else []
    why += dict.fromkeys(r for d in chosen for r in d.why if r.startswith(ABOUT_THE_KITCHEN))
    return Meal(
        restaurant_id=place.restaurant_id,
        restaurant_name=place.name,
        cuisine=place.cuisine,
        rating=place.rating,
        dishes=chosen,
        others=[dish for kind, dish in others.items() if kind not in plates],
        total=total,
        each=-(-total // sum(people for _, people, _ in menus)),  # rounded up
        eta_minutes=max(dish.eta_minutes for dish in chosen),
        why=why,
    )


def _in_order(meals: list[Meal], given_up: tuple[str, ...]) -> list[Meal]:
    """First those with an advantage that is easy to see, then the rest, another cuisine first."""
    if "max_price" in given_up:
        meals = sorted(meals, key=lambda meal: meal.total)
    elif "max_eta_minutes" in given_up:
        meals = sorted(meals, key=lambda meal: meal.eta_minutes)
    best_at = {
        "Best match": meals[0],
        "Lowest price": min(meals, key=lambda meal: meal.total),
        "Here first": min(meals, key=lambda meal: meal.eta_minutes),
    }
    chosen: list[Meal] = []
    for advantage, meal in best_at.items():
        if len(meals) > 1 and not (given_up and advantage == "Best match"):
            meal.best_at.append(advantage)
        if meal not in chosen:
            chosen.append(meal)
    rest = [meal for meal in meals if meal not in chosen]
    if not given_up:
        cuisines = {meal.cuisine for meal in chosen}
        rest.sort(key=lambda meal: meal.cuisine in cuisines)
    return [*chosen, *rest][:_MOST_MEALS]


def _what_was_given_up(
    given_up: tuple[str, ...], people: int, max_total: int | None, limits: dict[str, int]
) -> str | None:
    if not given_up:
        return None
    parts = {
        "max_price": f" for {rupees(max_total or 0)}",
        "max_eta_minutes": f" within {limits.get('max_eta_minutes')} min",
        "max_spice_level": " with food that is mild enough",
    }
    missed = "".join(parts[name] for name in given_up)
    who = "one person" if people == 1 else f"{people} people"
    return f"No kitchen can feed {who}{missed}."
