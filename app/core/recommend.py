"""Orders dishes by how well they suit one person, and says why.

A plain sum of a few points, on purpose: every position in the list can be explained in a
sentence, and there is nothing to train on eight cuisines and a handful of orders.
"""

import re
from collections import Counter
from datetime import timedelta, timezone
from typing import NamedTuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import clock
from app.core.views import rupees
from app.models import Dish, Order, OrderItem, Restaurant, User

# Always the same offset, as India has no summer time. Windows has no "Asia/Kolkata" to look up.
INDIA = timezone(timedelta(hours=5, minutes=30))
_GOOD_FOR = {
    "breakfast": {"South Indian", "Healthy"},
    "lunch": {"Biryani", "North Indian", "Healthy"},
    "an evening snack": {"Street Food", "Desserts"},
    "dinner": {"North Indian", "Biryani", "Chinese", "Seafood"},
    "a late bite": {"Street Food", "Desserts"},
}
# Good next to something else, but no meal that anyone means by "a vegetarian dinner".
_SIDES = {"Jeera Rice"}
_MEAL_WORDS = {
    "breakfast": "breakfast",
    "lunch": "lunch",
    "dinner": "dinner",
    "supper": "dinner",
    "snacks?": "an evening snack",
    "midnight": "a late bite",
}


class Taste(NamedTuple):
    """What we know about this person right now."""

    dishes: Counter[str]
    cuisines: Counter[str]
    meal: str


def meal_now() -> str:
    hour = clock.now().astimezone(INDIA).hour
    for start, meal in ((22, "a late bite"), (19, "dinner"), (16, "an evening snack")):
        if hour >= start:
            return meal
    return "lunch" if hour >= 11 else "breakfast" if hour >= 5 else "a late bite"


def meal_named(words: str) -> str | None:
    """ "A vegetarian dinner" is about dinner, also at noon."""
    said = words.lower()
    for word, meal in _MEAL_WORDS.items():
        if re.search(rf"\b{word}\b", said):
            return meal
    return None


def base_name(name: str) -> str:
    """ "Rava Upma (Large)" and "Rava Upma" are the same dish in two sizes."""
    return name.split(" (")[0]


async def taste_of(session: AsyncSession, user: User, meal: str | None = None) -> Taste:
    rows = await session.execute(
        select(OrderItem.name, Restaurant.cuisine)
        .join(Order, OrderItem.order_id == Order.id)
        .join(Restaurant, Order.restaurant_id == Restaurant.id)
        .where(Order.user_id == user.id, Order.cancelled_at.is_(None))
        .order_by(Order.placed_at.desc())
        .limit(50)
    )
    past = rows.all()
    return Taste(
        Counter(base_name(name) for name, _ in past),
        Counter(c for _, c in past),
        meal or meal_now(),
    )


def score(
    dish: Dish, restaurant: Restaurant, eta_minutes: int, user: User, taste: Taste
) -> tuple[float, list[str]]:
    points = dish.rating + restaurant.rating / 2 - eta_minutes / 30
    why = []  # also for "I picked it from there: ordered before, rated 4.6 and here in 20 min"
    if base_name(dish.name) in taste.dishes:
        points += 2
        why.append("Ordered before")
    elif restaurant.cuisine in taste.cuisines:
        points += 0.7
        why.append(f"From a cuisine you order ({restaurant.cuisine})")
    if base_name(dish.name) in _SIDES:
        points -= 1
    elif restaurant.cuisine in _GOOD_FOR[taste.meal]:
        points += 0.7
        why.append(f"Good for {taste.meal}")
    if dish.rating >= 4.5:
        why.append(f"Rated {dish.rating:g}")
    if eta_minutes <= 30:
        why.append(f"Here in {eta_minutes} min")
    if user.budget is not None and dish.price > user.budget:
        over = dish.price - user.budget
        points -= 5 + 5 * over / max(user.budget, 1)  # so ₹40 over comes before ₹400 over
        why = [f"{rupees(over)} over the usual budget"]
    return points, why
