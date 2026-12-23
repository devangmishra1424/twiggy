"""Four ready-made people, so that nobody has to fill in a form to try Twiggy.

A guest gets a new account of their own with the profile of one of them. The same four also have an
account with a password, to test the log-in with. Those are shared by everyone who reads the README,
so each log-in puts the profile back to what is written there.
"""

from contextlib import suppress

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app import db
from app.core import accounts, menus
from app.core.accounts import ProfileUpdate, SignUp
from app.core.errors import RuleError, not_found
from app.models import User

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
    return await accounts.create_user(session, people[like], email=None, password_hash=None)


async def create_test_logins() -> None:
    """At startup. Hashing the passwords takes a moment, so only for those that are missing."""
    people = {form.email: form for form in _people().values()}
    async with db.transaction() as session:
        there = set(await session.scalars(select(User.email).where(User.email.in_(people))))
    for email in people.keys() - there:
        with suppress(RuleError):  # a second server that starts now may have been faster
            async with db.transaction() as session:
                await accounts.sign_up(session, people[email])


async def restore(session: AsyncSession, user: User) -> None:
    """If this is one of the shared accounts, its profile is as the README says again."""
    form = next((form for form in PEOPLE.values() if form.email == user.email), None)
    if form:
        profile = form.model_dump(exclude={"email", "password"})
        await accounts.update_profile(session, user, ProfileUpdate(**profile))
