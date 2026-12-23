"""Which dishes fit a search, and in what order."""

import re
from collections.abc import Callable, Collection, Iterable
from functools import lru_cache
from typing import NamedTuple

from app.core import diet, moods
from app.core.recommend import base_name
from app.core.wishes import MEAT, SortBy, Wishes
from app.models import Dish, Restaurant


class Option(NamedTuple):
    """One dish, with everything about it that depends on who is asking."""

    dish: Dish
    restaurant: Restaurant
    eta_minutes: int
    block: diet.Block | None
    score: float
    why: list[str]
    ordered_before: bool
    words: frozenset[str]  # its name and its cuisine


def matches(o: Option, phrase: str) -> bool:
    words = phrase.split()
    return overlap(o, words) == len(words)


def overlap(o: Option, words: Iterable[str]) -> int:
    """How many of the words this dish answers to."""
    return sum(answers_to(o.words, w) for w in words)


def answers_to(dish_words: Collection[str], word: str) -> bool:
    return word in dish_words or (len(word) >= 4 and any(w.startswith(word) for w in dish_words))


def about(options: list[Option], w: Wishes) -> list[Option]:
    """The dishes the words point at, before any limit on price or time.

    "Chicken, biryani" means one dish, "dosa and vada" means two. So we first look for a dish
    that matches everything, and only then for dishes that match one of the parts. In "chicken
    biryani and a veg biryani" one part contains the other, so those are two from the start.
    """
    if w.usual:
        options = [o for o in options if o.ordered_before]
    if not w.dishes:
        return [] if w.unknown else options
    parts = [set(dish.split()) for dish in w.dishes]
    separate = any(a < b for a in parts for b in parts)
    everything = " ".join(w.dishes)
    return [o for o in options if not separate and matches(o, everything)] or [
        o for o in options if any(matches(o, dish) for dish in w.dishes)
    ]


def is_wanted_food(o: Option, w: Wishes) -> bool:
    """What the person asked for now, on top of their profile."""
    if w.diet == "nonveg" and o.dish.veg_type != "nonveg":
        return False
    if w.diet and not diet.fits_diet(w.diet, o.dish):
        if w.diet_for_all or not _asked_for_by_name(o, w):
            return False
    if diet.dish_allergens(o.dish) & set(w.avoid_allergens):
        return False
    return not overlap(o, w.avoid_words)


def _asked_for_by_name(o: Option, w: Wishes) -> bool:
    """In "two chicken biryanis and one veg biryani", the veg is only about the second dish."""
    with_meat = [dish for dish in w.dishes if MEAT & set(dish.split())]
    return 0 < len(with_meat) < len(w.dishes) and any(matches(o, dish) for dish in with_meat)


def within_limits(o: Option, w: Wishes) -> bool:
    return (
        (w.max_price is None or o.dish.price <= w.max_price)
        and (w.max_eta_minutes is None or o.eta_minutes <= w.max_eta_minutes)
        and (w.min_rating is None or o.restaurant.rating >= w.min_rating)
        and (w.min_spice_level is None or o.dish.spice_level >= w.min_spice_level)
        and (w.max_spice_level is None or o.dish.spice_level <= w.max_spice_level)
    )


def as_they_like(options: list[Option], w: Wishes) -> list[Option]:
    """Those that are crispy, or good in the rain. A wish that none of them meets hides nothing.
    It moves to `tastes`, so that the note can say so."""
    # In "a crispy dosa and a soft idli" each word is about one dish only.
    one_wish = len(w.dishes) < 2
    if w.weather:
        some = [o for o in options if one_wish and moods.is_good_in(o.dish.name, w.weather)]
        if not some:
            w.weather = None
        options = some or options
    for word in list(w.like):
        some = [o for o in options if one_wish and moods.is_like(o.dish.name, word)]
        if not some:
            w.like.remove(word)
            w.tastes.append(word)
        options = some or options
    return options


def add_cuisine(w: Wishes, kitchen: Wishes) -> None:
    """A dish has to match the words and the cuisine."""
    if kitchen.dishes:
        both = ([*dish.split(), *k.split()] for dish in w.dishes or [""] for k in kitchen.dishes)
        w.dishes = [" ".join(dict.fromkeys(words)) for words in both]
    elif kitchen.unknown:  # "Italian": nothing here can match
        w.dishes, w.unknown = [], kitchen.unknown
    w.diet = w.diet or kitchen.diet


def tighten(w: Wishes, **limits: float | None) -> None:
    """A filter and the words can both set a limit. The stricter one counts."""
    for name, value in limits.items():
        said = getattr(w, name)
        if not value and name in ("max_price", "max_eta_minutes"):
            continue  # some clients send 0 for "no limit"
        if value is not None:
            pick: Callable = max if name.startswith("min") else min
            setattr(w, name, value if said is None else pick(said, value))


def rank(o: Option, order: SortBy, asked: set[str]) -> tuple:
    """`asked` puts Veg Dum Biryani before Paneer Biryani when someone says "veg biryani"."""
    first = {"price": o.dish.price, "eta": o.eta_minutes, "rating": -o.dish.rating}.get(order, 0)
    return first, -len(asked & o.words), -o.score, o.dish.id


def missed_by(o: Option, w: Wishes) -> float:
    """How far a dish is outside the limits, as a fraction of each limit."""
    missed = 0.0
    if w.max_price:
        missed += max(0, o.dish.price - w.max_price) / w.max_price
    if w.max_eta_minutes:
        missed += max(0, o.eta_minutes - w.max_eta_minutes) / w.max_eta_minutes
    if w.min_rating:
        missed += max(0.0, w.min_rating - o.restaurant.rating) / w.min_rating
    if w.min_spice_level is not None:
        missed += max(0, w.min_spice_level - o.dish.spice_level) / 5
    if w.max_spice_level is not None:
        missed += max(0, o.dish.spice_level - w.max_spice_level) / 5
    return missed


def varied(options: list[Option], count: int, named: Iterable[str] = ()) -> list[Option]:
    """One of each dish they named, then different dishes, then other sizes of the same dish."""
    firsts: dict[str, Option] = {}
    for dish in named:
        for o in options:
            if matches(o, dish) and base_name(o.dish.name) not in firsts:
                firsts[base_name(o.dish.name)] = o
                break
    for o in options:
        firsts.setdefault(base_name(o.dish.name), o)
    chosen = list(firsts.values())
    return (chosen + [o for o in options if o not in chosen])[:count]


# --- Restaurant names inside a search ---


class Named(NamedTuple):
    label: str | None  # the restaurant as the user wrote it
    places: list[Restaurant]
    rest: str  # the search without the restaurant's name


def named_places(query: str, every_place: list[Restaurant]) -> Named:
    """Finds "Spice House 7" or "R007" in a search.

    The whole name has to be there. Names say little about the food (Dosa Junction 7 sells
    desserts), so "dosa" alone must never lead to it. We show places as "Dosa Junction 7
    (Desserts)", and in a name the cuisine is no wish.
    """
    for r in every_place:
        with_cuisine = f"{r.name} ({r.cuisine})"
        if with_cuisine.lower() in query.lower():
            query = re.sub(re.escape(with_cuisine), r.name, query, flags=re.IGNORECASE)
    if by_id := re.search(r"\br\d{3}\b", query, re.IGNORECASE):
        places = [r for r in every_place if r.id == by_id[0].upper()]
        label = places[0].name if places else by_id[0].upper()
        return Named(label, places, query.replace(by_id[0], " "))
    for base in sorted({_without_number(r.name) for r in every_place}, key=len, reverse=True):
        pattern = r"\b" + r"\s+".join(re.escape(w) for w in base.split()) + r"\b(?:\s+(\d+))?"
        if found := re.search(pattern, query, re.IGNORECASE):
            places = [r for r in every_place if _without_number(r.name) == base]
            if found[1]:
                places = [r for r in places if r.name.split()[-1] == found[1]]
            label = f"{base} {found[1] or ''}".strip()
            return Named(label, places, query[: found.start()] + " " + query[found.end() :])
    return Named(None, [], query)


def similar_places(label: str, places: list[Restaurant]) -> list[Restaurant]:
    """Up to three open restaurants that share a word with a name that doesn't exist here."""
    wanted = set(label.lower().split())
    shared = {r: len(wanted & set(r.name.lower().split())) for r in places if r.is_open}
    best = sorted((r for r in shared if shared[r]), key=lambda r: (-shared[r], r.id))
    return best[:3]


@lru_cache(maxsize=1000)  # every search needs it for every restaurant
def _without_number(name: str) -> str:
    return re.sub(r"\s+\d+$", "", name)
