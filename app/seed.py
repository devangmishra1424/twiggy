"""Creates the tables and loads the dataset. Runs at startup and writes nothing if up to date.

This is the only file that knows the dataset's field names.
"""

import hashlib
import json
import re
from pathlib import Path

from sqlalchemy import insert, select, text, update
from sqlalchemy.ext.asyncio import AsyncConnection

from app import db
from app.config import get_settings
from app.core import menus
from app.core.diet import ALLERGENS
from app.models import Base, Dish, Restaurant, SeedInfo

FILES = ("restaurants.json", "dishes.json")
_VEG_TYPES = {"veg", "egg", "nonveg"}
# Names are the only text from restaurants that reaches an AI model, so they have to look like
# names. There is no room here for a sentence full of instructions.
_NAME = re.compile(r"[A-Za-z0-9 ()&'./-]{1,60}")
_SEED_LOCK = 7_061_994  # any fixed number; only has to be the same in every process


async def prepare_database() -> None:
    await _load_dataset()
    async with db.transaction() as session:
        await menus.load(session)


async def _load_dataset() -> None:
    restaurants, dishes, checksum = read_dataset(get_settings().data_dir)
    async with db.engine().begin() as conn:
        if conn.dialect.name == "postgresql":
            # During a deploy the old and new server overlap. Only one may load data.
            await conn.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _SEED_LOCK})
        await conn.run_sync(Base.metadata.create_all)
        loaded = await conn.scalar(select(SeedInfo.checksum))
        if loaded == checksum:
            return
        await _upsert(conn, Restaurant, restaurants)
        await _upsert(conn, Dish, dishes)
        if loaded is None:
            await conn.execute(insert(SeedInfo).values(id=1, checksum=checksum))
        else:
            await conn.execute(update(SeedInfo).values(checksum=checksum))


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


def _name(row: dict) -> str:
    if not _NAME.fullmatch(row["name"]):
        raise ValueError(f"{row['id']}: {row['name']!r} does not look like a name")
    return row["name"]


def _restaurant(row: dict) -> dict:
    return {
        "id": row["id"],
        "name": _name(row),
        "city": row["city"],
        "cuisine": row["cuisine"],
        "rating": row["rating"],
        "price_band": row["price_band"],
        "lat": row["lat"],
        "lng": row["lng"],
        "is_open": row["is_open"],
        "open_hours": row["open_hours"],
        "description": row["description"],
    }


def _dish(row: dict) -> dict:
    # A tag we don't recognise would slip past the allergy check, so stop here instead.
    unknown = set(row["allergens"]) - set(ALLERGENS)
    if unknown or row["veg_type"] not in _VEG_TYPES:
        raise ValueError(f"{row['id']}: unexpected allergens {unknown} or type {row['veg_type']!r}")
    return {
        "id": row["id"],
        "restaurant_id": row["restaurant_id"],
        "name": _name(row),
        "price": row["price"],
        "veg_type": row["veg_type"],
        "jain_friendly": row["jain_friendly"],
        "allergens": row["allergens"],
        "spice_level": row["spice_level"],
        "prep_minutes": row["prep_minutes"],
        "rating": row["rating"],
    }
