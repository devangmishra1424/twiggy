"""Four ready-made people, so that nobody has to fill in a form to try Twiggy.

A guest gets a new account of their own with the profile of one of them. The same four also have an
account with a password, to test the log-in with. Those are shared by everyone who reads the README,
so each log-in puts the profile back to what is written there.

They come with a few past orders, because "my usual" and "order again" mean nothing without them.
"""

from contextlib import suppress
from datetime import timedelta
from typing import NamedTuple

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app import db
from app.core import accounts, checkout, clock, diet, menus
from app.core.accounts import ProfileUpdate, SignUp
from app.core.errors import RuleError, not_found
from app.models import Dish, Restaurant, User

_PASSWORD = "twiggy-demo"  # public on purpose
PEOPLE = {
    "asha": SignUp(
        email="asha@example.com",
        password=_PASSWORD,
        name="Asha",
        diet="veg",
        allergens=["peanut"],
        city="Bengaluru",
        area="Indiranagar",
        address="12 Lake View Road, Indiranagar",
        budget=400,
    ),
    "meera": SignUp(
        email="meera@example.com",
        password=_PASSWORD,
        name="Meera",
        diet="jain",
        city="Mumbai",
        area="Bandra West",
        address="7 Palm Lane, Bandra West",
        budget=350,
    ),
    "rohan": SignUp(
        email="rohan@example.com",
        password=_PASSWORD,
        name="Rohan",
        diet="eggetarian",
        allergens=["dairy"],
        city="Hyderabad",
        area="Hitech City",
        address="Flat 304, Garden Towers, Hitech City",
        budget=500,
    ),
    "zoya": SignUp(
        email="zoya@example.com",
        password=_PASSWORD,
        name="Zoya",
        diet="nonveg",
        allergens=["shellfish"],
        city="Chennai",
        area="Adyar",
        address="21 Beach Street, Adyar",
        budget=600,
    ),
}


class Meal(NamedTuple):
    days_ago: int
    hour: int  # in India
    minute: int
    dishes: tuple[str, ...]


_BEFORE = {
    "asha": [
        Meal(9, 20, 41, ("Veg Hakka Noodles",)),
        Meal(6, 13, 12, ("Masala Dosa",)),
        Meal(4, 17, 26, ("Gulab Jamun", "Rasmalai")),
        Meal(2, 20, 5, ("Masala Dosa",)),
    ],
    "meera": [
        Meal(8, 9, 14, ("Idli Sambar",)),
        Meal(5, 13, 38, ("Millet Khichdi",)),
        Meal(3, 13, 7, ("Millet Khichdi",)),
        Meal(1, 17, 52, ("Medu Vada",)),
    ],
    "rohan": [
        Meal(10, 21, 3, ("Egg Biryani",)),
        Meal(7, 9, 47, ("Mysore Masala Dosa",)),
        Meal(4, 13, 21, ("Veg Dum Biryani",)),
        Meal(2, 20, 34, ("Egg Biryani",)),
    ],
    "zoya": [
        Meal(9, 13, 29, ("Fish Fry",)),
        Meal(6, 20, 18, ("Chettinad Chicken",)),
        Meal(3, 21, 11, ("Hyderabadi Chicken Biryani",)),
        Meal(1, 20, 46, ("Chettinad Chicken",)),
    ],
}


class Persona(BaseModel):
    """What the start page shows of one of them."""

    key: str
    name: str
    diet: str
    allergens: list[str]
    city: str
    budget: int


def personas() -> list[Persona]:
    return [Persona(key=key, **form.model_dump()) for key, form in _people().items()]


def _people() -> dict[str, SignUp]:
    """Those who live where the dataset has restaurants."""
    cities = {restaurant.city for restaurant in menus.current().restaurants}
    return {key: form for key, form in PEOPLE.items() if form.city in cities}


async def create_guest(session: AsyncSession, like: str) -> User:
    people = _people()
    if like not in people:
        raise not_found("UNKNOWN_PERSON", f"Choose one of {', '.join(people)}.")
    user = await accounts.create_user(session, people[like], email=None, password_hash=None)
    await _remember(session, user, _BEFORE[like])
    return user


async def _remember(session: AsyncSession, user: User, meals: list[Meal]) -> None:
    today = clock.now().astimezone(clock.INDIA)
    for days_ago, hour, minute, names in meals:
        if found := _kitchen_with(user, names):
            at = today.replace(hour=hour, minute=minute, second=0) - timedelta(days=days_ago)
            await checkout.add_past_order(session, user, *found, at)


def _kitchen_with(user: User, names: tuple[str, ...]) -> tuple[Restaurant, list[Dish]] | None:
    """The best open place that has all of this, and the cheapest size of each that they can have.
    By name, because the ids and prices are the dataset's."""
    menu = menus.current()
    for place in sorted(menu.in_city(user.city), key=lambda r: -r.rating):
        sizes = [
            [d for d in menu.dishes[place.id] if d.name.split(" (")[0] == name] for name in names
        ]
        allowed = [[d for d in size if not diet.why_blocked(user, d)] for size in sizes]
        if place.is_open and all(allowed):
            return place, [min(size, key=lambda d: d.price) for size in allowed]
    return None


async def create_test_logins() -> None:
    """At startup. Hashing the passwords takes a moment, so only for those that are missing."""
    people = {form.email: key for key, form in _people().items()}
    async with db.transaction() as session:
        there = set(await session.scalars(select(User.email).where(User.email.in_(people))))
    for email in people.keys() - there:
        with suppress(RuleError):  # a second server that starts now may have been faster
            async with db.transaction() as session:
                user = await accounts.sign_up(session, PEOPLE[people[email]])
                await _remember(session, user, _BEFORE[people[email]])


async def restore(session: AsyncSession, user: User) -> None:
    """If this is one of the shared accounts, its profile is as the README says again."""
    form = next((form for form in PEOPLE.values() if form.email == user.email), None)
    if form:
        profile = form.model_dump(exclude={"email", "password"})
        await accounts.update_profile(session, user, ProfileUpdate(**profile))
