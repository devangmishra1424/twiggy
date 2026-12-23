"""Accounts, profiles and tokens."""

import asyncio
import hashlib
import secrets
from datetime import timedelta
from typing import Annotated, Literal

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from pydantic import (
    BaseModel,
    BeforeValidator,
    EmailStr,
    Field,
    StringConstraints,
    model_validator,
)
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core import clock, diet, places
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


def _key(value: str) -> str:
    return value.strip().lower().replace("-", "_").replace(" ", "_")


def _clean_diet(value):
    if isinstance(value, str):
        key = _key(value)
        return _DIET_NAMES.get(key, key)
    return value


def _clean_allergens(value):
    """An allergen we can't check is refused, never quietly dropped."""
    if value is None:
        return []
    if isinstance(value, str):
        value = [part for part in value.replace(";", ",").split(",") if part.strip()]
    if not isinstance(value, list):
        return value
    tags: set[str] = set()
    for item in value:
        if str(item).strip().lower() in ("", "none", "nil", "no"):
            continue
        known = diet.allergens_named(str(item))
        if not known:
            raise ValueError(f"unknown allergen {item!r}; use one of {', '.join(diet.ALLERGENS)}")
        tags.update(known)
    return sorted(tags)


Diet = Annotated[Literal["veg", "jain", "eggetarian", "nonveg"], BeforeValidator(_clean_diet)]
Allergens = Annotated[list[str], BeforeValidator(_clean_allergens)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
MAX_BUDGET = 10_000_000
Budget = Annotated[int, Field(gt=0, le=MAX_BUDGET)]


class EvalProfile(BaseModel):
    diet: Diet = "nonveg"
    allergens: Allergens = []
    city: Text = "Bengaluru"
    budget: Annotated[float, Field(ge=0, le=MAX_BUDGET)] | None = None  # 0 means no budget

    @model_validator(mode="before")
    @classmethod
    def _empty_means_default(cls, data):
        if isinstance(data, dict):
            return {key: value for key, value in data.items() if value not in (None, "")}
        return data


class SignUp(BaseModel):
    email: EmailStr
    password: Annotated[str, StringConstraints(min_length=8, max_length=200)]
    name: Text
    city: Text
    address: Text
    area: str | None = Field(default=None, description="One of the city's areas in /api/meta")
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
    area: str | None = None
    diet: Diet | None = None
    allergens: Allergens | None = None
    budget: Budget | None = None


class Profile(BaseModel):
    email: str | None
    name: str
    city: str
    address: str
    area: str | None
    lat: float
    lng: float
    diet: str
    allergens: list[str]
    budget: int | None


def profile_view(user: User) -> Profile:
    return Profile.model_validate(user, from_attributes=True)


async def sign_up(session: AsyncSession, form: SignUp) -> User:
    hashed = await asyncio.to_thread(_hasher.hash, form.password)
    try:
        return await create_user(session, form, email=form.email.lower(), password_hash=hashed)
    except IntegrityError:  # the unique email column decides, even for simultaneous sign-ups
        raise RuleError(
            "EMAIL_TAKEN", "An account with this email already exists. Log in instead."
        ) from None


async def create_user(
    session: AsyncSession, form: SignUp, *, email: str | None, password_hash: str | None
) -> User:
    """Without an email and a password, only the token leads back to this account."""
    city, lat, lng = await _city_centre(session, form.city)
    if form.area:
        lat, lng = _area(city, form.area)
    profile = form.model_dump(exclude={"email", "password", "city"})
    return await _save_user(
        session,
        **profile,
        email=email,
        password_hash=password_hash,
        city=city,
        lat=lat,
        lng=lng,
    )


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
    return await _save_user(
        session,
        email=None,
        password_hash=None,
        name="Eval user",
        city=city,
        address=f"City centre, {city}",
        area=None,
        lat=lat,
        lng=lng,
        diet=form.diet,
        allergens=form.allergens,
        budget=round(form.budget) if form.budget else None,
    )


async def update_profile(session: AsyncSession, user: User, form: ProfileUpdate) -> User:
    changes = form.model_dump(exclude_unset=True)
    if form.city is not None or "area" in changes:
        city, lat, lng = await _city_centre(session, form.city or user.city)
        moved = city != user.city
        if moved and form.address is None:
            raise RuleError("NEW_ADDRESS_NEEDED", f"Send an address in {city} too.", 422)
        area = changes.get("area") if moved else changes.get("area", user.area)
        if area:
            lat, lng = _area(city, area)
        changes |= {"city": city, "area": area, "lat": lat, "lng": lng}
    for field, value in changes.items():
        if value is not None or field in ("budget", "area"):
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


async def _save_user(session: AsyncSession, **fields) -> User:
    user = User(id=secrets.token_hex(16), created_at=clock.now(), **fields)
    session.add(user)
    await session.flush()
    session.add(Cart(user_id=user.id, restaurant_id=None, version=0))
    await session.flush()
    return user


def _area(city: str, name: str) -> tuple[float, float]:
    areas = places.AREAS.get(city, {})
    if name not in areas:
        raise RuleError("UNKNOWN_AREA", f"Choose an area in {city}: {', '.join(areas)}.", 422)
    return areas[name]


async def _city_centre(session: AsyncSession, name: str) -> tuple[str, float, float]:
    """The city's proper name, and the middle of its restaurants.

    An address without an area counts as the city centre.
    """
    wanted = places.city_key(name)
    rows = await session.execute(
        select(Restaurant.city, func.avg(Restaurant.lat), func.avg(Restaurant.lng)).group_by(
            Restaurant.city
        )
    )
    cities = {city.lower(): (city, float(lat), float(lng)) for city, lat, lng in rows}
    if wanted not in cities:
        names = ", ".join(sorted(city for city, _, _ in cities.values()))
        raise RuleError(
            "UNKNOWN_CITY", f"Twiggy doesn't deliver in {name!r}. Choose from: {names}.", 422
        )
    return cities[wanted]
