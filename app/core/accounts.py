"""Accounts, profiles and tokens."""

import asyncio
import hashlib
import secrets
from datetime import timedelta
from typing import Annotated, Literal

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from pydantic import BaseModel, BeforeValidator, EmailStr, Field, StringConstraints
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core import clock
from app.core.diet import ALLERGENS
from app.core.errors import RuleError
from app.models import ApiToken, Cart, Restaurant, User

# OWASP's low-memory setting, because the free web host has a small CPU and 512 MB of RAM.
_hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
_DUMMY_HASH = _hasher.hash("no such user")

_DIET_NAMES = {
    "vegetarian": "veg",
    "non_veg": "nonveg",
    "non_vegetarian": "nonveg",
    "egg": "eggetarian",
}
# "nuts" is ambiguous, so it means both. Guessing one could hurt someone.
_ALLERGEN_NAMES = {
    "milk": ["dairy"],
    "lactose": ["dairy"],
    "wheat": ["gluten"],
    "soya": ["soy"],
    "peanuts": ["peanut"],
    "groundnut": ["peanut"],
    "tree_nuts": ["tree_nut"],
    "nut": ["peanut", "tree_nut"],
    "nuts": ["peanut", "tree_nut"],
    "eggs": ["egg"],
    "prawn": ["shellfish"],
    "shrimp": ["shellfish"],
}
_CITY_NAMES = {
    "bangalore": "Bengaluru",
    "bombay": "Mumbai",
    "madras": "Chennai",
    "new delhi": "Delhi",
    "delhi ncr": "Delhi",
}


def _key(value: str) -> str:
    return value.strip().lower().replace("-", "_").replace(" ", "_")


def _clean_diet(value):
    if isinstance(value, str):
        key = _key(value)
        return _DIET_NAMES.get(key, key)
    return value


def _clean_allergens(value):
    """An allergen we can't check is refused, never quietly dropped."""
    if not isinstance(value, list):
        return value
    tags: set[str] = set()
    for item in value:
        key = _key(str(item))
        known = [key] if key in ALLERGENS else _ALLERGEN_NAMES.get(key)
        if known is None:
            raise ValueError(f"unknown allergen {item!r}; use one of {', '.join(ALLERGENS)}")
        tags.update(known)
    return sorted(tags)


Diet = Annotated[Literal["veg", "jain", "eggetarian", "nonveg"], BeforeValidator(_clean_diet)]
Allergens = Annotated[list[str], BeforeValidator(_clean_allergens)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
Budget = Annotated[int, Field(gt=0, le=100_000)]


class EvalProfile(BaseModel):
    diet: Diet = "nonveg"
    allergens: Allergens = []
    city: Text = "Bengaluru"
    budget: Annotated[float, Field(gt=0, le=100_000)] | None = None


class SignUp(BaseModel):
    email: EmailStr
    password: Annotated[str, StringConstraints(min_length=8, max_length=200)]
    name: Text
    city: Text
    address: Text
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    diet: Diet
    allergens: Allergens = []
    budget: Budget | None = None


class Login(BaseModel):
    email: EmailStr
    password: str


class ProfileUpdate(BaseModel):
    """Only the fields that are sent get changed."""

    name: Text | None = None
    city: Text | None = None
    address: Text | None = None
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    diet: Diet | None = None
    allergens: Allergens | None = None
    budget: Budget | None = None


class Profile(BaseModel):
    email: str | None
    name: str
    city: str
    address: str
    lat: float
    lng: float
    diet: str
    allergens: list[str]
    budget: int | None


def profile_view(user: User) -> Profile:
    return Profile.model_validate(user, from_attributes=True)


async def sign_up(session: AsyncSession, form: SignUp) -> User:
    city, lat, lng = await _city_centre(session, form.city)
    if form.lat is not None and form.lng is not None:
        lat, lng = form.lat, form.lng
    try:
        return await _create_user(
            session,
            email=form.email.lower(),
            password_hash=await asyncio.to_thread(_hasher.hash, form.password),
            name=form.name,
            city=city,
            address=form.address,
            lat=lat,
            lng=lng,
            diet=form.diet,
            allergens=form.allergens,
            budget=form.budget,
        )
    except IntegrityError:  # the unique email column decides, even for simultaneous sign-ups
        raise RuleError(
            "EMAIL_TAKEN", "An account with this email already exists. Log in instead."
        ) from None


async def log_in(session: AsyncSession, form: Login) -> User:
    user = await session.scalar(select(User).where(User.email == form.email.lower()))
    stored = user.password_hash if user and user.password_hash else _DUMMY_HASH
    try:
        # Checked even for unknown emails, so timing doesn't reveal who has an account.
        await asyncio.to_thread(_hasher.verify, stored, form.password)
    except VerificationError:
        user = None
    if user is None:
        raise RuleError("WRONG_LOGIN", "Wrong email or password.", http_status=401)
    return user


async def create_eval_user(session: AsyncSession, form: EvalProfile) -> User:
    """A fresh user for the automated tests, with the profile they ask for."""
    city, lat, lng = await _city_centre(session, form.city)
    return await _create_user(
        session,
        email=None,
        password_hash=None,
        name="Eval user",
        city=city,
        address=f"City centre, {city}",
        lat=lat,
        lng=lng,
        diet=form.diet,
        allergens=form.allergens,
        budget=round(form.budget) if form.budget is not None else None,
    )


async def update_profile(session: AsyncSession, user: User, form: ProfileUpdate) -> User:
    changes = form.model_dump(exclude_unset=True)
    if form.city is not None:
        changes["city"], lat, lng = await _city_centre(session, form.city)
        if changes["city"] != user.city:
            changes.setdefault("lat", lat)
            changes.setdefault("lng", lng)
    for field, value in changes.items():
        if value is not None or field == "budget":
            setattr(user, field, value)
    return user


async def issue_token(session: AsyncSession, user: User, label: str, days: int) -> str:
    """The token is shown once. We keep only its hash, so a database leak exposes no logins."""
    token = f"twg_{secrets.token_urlsafe(32)}"
    now = clock.now()
    session.add(
        ApiToken(
            token_hash=_token_hash(token),
            user_id=user.id,
            label=label,
            created_at=now,
            expires_at=now + timedelta(days=days),
        )
    )
    return token


async def user_for_token(session: AsyncSession, token: str) -> User | None:
    return await session.scalar(
        select(User)
        .join(ApiToken)
        .where(ApiToken.token_hash == _token_hash(token), ApiToken.expires_at > clock.now())
    )


async def revoke_token(session: AsyncSession, token: str) -> None:
    row = await session.get(ApiToken, _token_hash(token))
    if row:
        await session.delete(row)


def token_days(label: str) -> int:
    settings = get_settings()
    return settings.eval_token_ttl_days if label == "eval" else settings.token_ttl_days


def _token_hash(token: str) -> str:
    # The token is 256 random bits, so a fast hash is enough. Passwords use argon2 instead.
    return hashlib.sha256(token.encode()).hexdigest()


async def _create_user(session: AsyncSession, **fields) -> User:
    user = User(id=secrets.token_hex(16), created_at=clock.now(), **fields)
    session.add(user)
    await session.flush()
    session.add(Cart(user_id=user.id, restaurant_id=None, version=0))
    await session.flush()
    return user


async def _city_centre(session: AsyncSession, name: str) -> tuple[str, float, float]:
    """The city's proper name, and the middle of its restaurants.

    We have no geocoding service, so an address without coordinates counts as the city centre.
    """
    wanted = _CITY_NAMES.get(name.strip().lower(), name.strip()).lower()
    rows = await session.execute(
        select(Restaurant.city, func.avg(Restaurant.lat), func.avg(Restaurant.lng)).group_by(
            Restaurant.city
        )
    )
    cities = {city.lower(): (city, float(lat), float(lng)) for city, lat, lng in rows}
    if wanted not in cities:
        names = ", ".join(sorted(city for city, _, _ in cities.values()))
        raise RuleError(
            "UNKNOWN_CITY", f"Twiggy doesn't deliver in {name}. Choose from: {names}.", 422
        )
    return cities[wanted]
