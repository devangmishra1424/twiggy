"""Every restaurant and dish, kept in memory for browsing.

They only change when the dataset does, and that is loaded at startup. Reading 500 rows for every
search would take most of its time on a small free server.

Ordering never uses this copy. The cart, the preview and the order read the database, so a
restaurant that has closed can't take an order, even if a search still shows it.
"""

import re
from typing import NamedTuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.wishes import food_words
from app.models import Dish, Restaurant


class Menus(NamedTuple):
    restaurants: list[Restaurant]
    dishes: dict[str, list[Dish]]  # by restaurant id
    dish: dict[str, Dish]  # by its own id
    vocabulary: set[str]  # every word that a dish or cuisine answers to
    names: set[str]  # of every dish without its size, and of every restaurant, in lowercase

    def in_city(self, city: str) -> list[Restaurant]:
        return [r for r in self.restaurants if r.city == city]

    def restaurant(self, id_or_name: str) -> Restaurant | None:
        wanted = id_or_name.strip().lower()
        return next((r for r in self.restaurants if wanted in (r.id.lower(), r.name.lower())), None)


_menus: Menus | None = None


async def load(session: AsyncSession) -> None:
    global _menus
    restaurants = list(await session.scalars(select(Restaurant).order_by(Restaurant.id)))
    dishes: dict[str, list[Dish]] = {r.id: [] for r in restaurants}
    for dish in await session.scalars(select(Dish).order_by(Dish.id)):
        dishes[dish.restaurant_id].append(dish)
    vocabulary = {
        w for r in restaurants for d in dishes[r.id] for w in food_words(d.name, r.cuisine)
    }
    by_id = {d.id: d for menu in dishes.values() for d in menu}
    names = {d.name.split(" (")[0].lower() for d in by_id.values()}
    names |= {re.sub(r" \d+$", "", r.name.lower()) for r in restaurants}
    _menus = Menus(restaurants, dishes, by_id, vocabulary, names)


def current() -> Menus:
    if _menus is None:
        raise RuntimeError("The menus are not loaded. prepare_database() does that at startup.")
    return _menus
