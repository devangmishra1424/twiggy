"""Creates the tables and loads the dataset. Runs at startup and writes nothing if up to date.

This is the only file that knows the dataset's field names.
"""

import hashlib
import json
import re
from pathlib import Path

from sqlalchemy import insert, inspect, select, text, update
from sqlalchemy.ext.asyncio import AsyncConnection

from app import db
from app.config import get_settings
from app.core import guests, menus
from app.core.diet import ALLERGENS
from app.models import Base, Dish, Friend, FriendDish, Restaurant, SeedInfo, SharedCart

FILES = ("restaurants.json", "dishes.json")
_VEG_TYPES = {"veg", "egg", "nonveg"}
# The only text from the dataset that reaches an AI model. It has to look like a name, a city or
# opening hours, so there is no room for a sentence full of instructions.
_SHORT = re.compile(r"[A-Za-z0-9 ()&'.:/-]{1,60}")
_SEED_LOCK = 7_061_994  # any fixed number; only has to be the same in every process


async def prepare_database() -> None:
    await _load_dataset()
    async with db.transaction() as session:
        await menus.load(session)
    await guests.create_test_logins()


async def _load_dataset() -> None:
    restaurants, dishes, checksum = read_dataset(get_settings().data_dir)
    async with db.engine().begin() as conn:
        if conn.dialect.name == "postgresql":
            # During a deploy the old and new server overlap. Only one may load data.
            await conn.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _SEED_LOCK})
        await conn.run_sync(Base.metadata.create_all)
        await upgrade(conn)
        loaded = await conn.scalar(select(SeedInfo.checksum))
        if loaded == checksum:
            return
        await _upsert(conn, Restaurant, restaurants)
        await _upsert(conn, Dish, dishes)
        if loaded is None:
            await conn.execute(insert(SeedInfo).values(id=1, checksum=checksum))
        else:
            await conn.execute(update(SeedInfo).values(checksum=checksum))


async def upgrade(conn: AsyncConnection) -> None:
    """`create_all` adds new tables and never changes one. What has changed since a database was
    made is changed here."""
    columns = await conn.run_sync(lambda sync: inspect(sync).get_columns("shared_carts"))
    if all(column["nullable"] for column in columns if column["name"] == "restaurant_id"):
        return
    if conn.dialect.name == "postgresql":
        change = "ALTER TABLE shared_carts ALTER COLUMN restaurant_id DROP NOT NULL"
        await conn.execute(text(change))
        return
    # SQLite can't change a column. It is only used on a developer's own machine, and a link lasts
    # an hour, so the three tables of the links are made anew.
    for model in (FriendDish, Friend, SharedCart):
        await conn.run_sync(model.__table__.drop)
    await conn.run_sync(Base.metadata.create_all)


async def _upsert(conn: AsyncConnection, model: type[Base], rows: list[dict]) -> None:
    table = model.__table__
    existing = set(await conn.scalars(select(table.c.id)))
    new = [row for row in rows if row["id"] not in existing]
    if new:
        await conn.execute(insert(table), new)
    for row in rows:
        if row["id"] in existing:
            await conn.execute(update(table).where(table.c.id == row["id"]).values(**row))


def read_dataset(folder: Path) -> tuple[list[dict], list[dict], str]:
    """Rows ready for the database, plus a checksum that changes when the files do."""
    raw = [(folder / name).read_bytes() for name in FILES]
    checksum = hashlib.sha256(b"\0".join(raw)).hexdigest()
    restaurants, dishes = (json.loads(content) for content in raw)
    return [_restaurant(r) for r in restaurants], [_dish(d) for d in dishes], checksum


def _short(row: dict, *fields: str) -> dict[str, str]:
    for field in fields:
        if not _SHORT.fullmatch(row[field]):
            raise ValueError(f"{row['id']}: {row[field]!r} does not look like a {field}")
    return {field: row[field] for field in fields}


def _restaurant(row: dict) -> dict:
    return {
        **_short(row, "id", "name", "city", "cuisine", "open_hours"),
        "rating": row["rating"],
        "price_band": row["price_band"],
        "lat": row["lat"],
        "lng": row["lng"],
        "is_open": row["is_open"],
        "description": row["description"],
    }


def _dish(row: dict) -> dict:
    # A tag we don't recognise would slip past the allergy check, so stop here instead.
    unknown = set(row["allergens"]) - set(ALLERGENS)
    if unknown or row["veg_type"] not in _VEG_TYPES:
        raise ValueError(f"{row['id']}: unexpected allergens {unknown} or type {row['veg_type']!r}")
    return {
        **_short(row, "id", "restaurant_id", "name"),
        "price": row["price"],
        "veg_type": row["veg_type"],
        "jain_friendly": row["jain_friendly"],
        "allergens": row["allergens"],
        "spice_level": row["spice_level"],
        "prep_minutes": row["prep_minutes"],
        "rating": row["rating"],
    }
