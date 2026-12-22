"""Shared fixtures.

Tests use a small hand-made catalogue (tests/data) with the same traps as the real one.
They run on SQLite by default. Set TEST_DATABASE_URL to run them on Postgres.
"""

import os
from pathlib import Path

import pytest

from app import db, seed
from app.config import get_settings
from app.core import accounts, clock

TEST_DATA = Path(__file__).parent / "data"


@pytest.fixture(scope="session", autouse=True)
async def database(tmp_path_factory):
    settings = get_settings()
    settings.data_dir = TEST_DATA
    settings.database_url = os.environ.get("TEST_DATABASE_URL") or (
        f"sqlite+aiosqlite:///{(tmp_path_factory.mktemp('db') / 'test.db').as_posix()}"
    )
    await seed.prepare_database()
    yield
    await db.close()


@pytest.fixture
def new_user():
    """Makes a fresh user, so tests never share a cart or orders."""

    async def make(diet="nonveg", allergens=(), city="Bengaluru", budget=None):
        form = accounts.EvalProfile(diet=diet, allergens=list(allergens), city=city, budget=budget)
        async with db.transaction() as session:
            return await accounts.create_eval_user(session, form)

    return make


@pytest.fixture
def run():
    """Runs one core action in its own transaction, as a request would."""

    async def call(action, *args, **kwargs):
        async with db.transaction() as session:
            return await action(session, *args, **kwargs)

    return call


@pytest.fixture
def move_clock(monkeypatch):
    """move_clock(minutes=5) makes the app think five more minutes have passed."""
    from datetime import timedelta

    real_now = clock.now
    offset = timedelta(0)
    monkeypatch.setattr(clock, "now", lambda: real_now() + offset)

    def move(**delta):
        nonlocal offset
        offset += timedelta(**delta)

    return move
