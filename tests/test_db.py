import asyncio
from types import SimpleNamespace

import anyio
import pytest
from sqlalchemy import event

from app import db
from app.api import streams
from app.config import get_settings
from app.core import live
from app.db import make_engine, postgres_options
from app.models import User

NEON = "neondb?sslmode=require&channel_binding=require"


def test_neon_url_is_made_usable():
    """Neon's console gives libpq options that our async driver rejects."""
    url, connect_args = postgres_options(f"postgresql://me:p%40ss@ep-cool.neon.tech/{NEON}")
    assert url.drivername == "postgresql+asyncpg"
    assert url.password == "p@ss"
    assert dict(url.query) == {}
    assert connect_args == {"ssl": "require"}


@pytest.mark.parametrize(
    "address",
    [
        f"ep-cool-pooler.ap-southeast-1.aws.neon.tech/{NEON}",
        "aws-0-ap-southeast-1.pooler.supabase.com:6543/postgres",
    ],
)
def test_pooled_url_does_not_reuse_prepared_statements(address):
    """Pooled connections are shared between clients, so named statements would collide."""
    url, connect_args = postgres_options(f"postgres://me:x@{address}")
    assert url.query["prepared_statement_cache_size"] == "0"
    assert connect_args["statement_cache_size"] == 0
    make_name = connect_args["prepared_statement_name_func"]
    assert make_name() != make_name()


def test_the_hosted_app_refuses_to_run_on_a_disk_that_gets_wiped(monkeypatch):
    monkeypatch.setattr(get_settings(), "render", True)
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        make_engine("")


async def test_someone_who_only_reads_never_waits(new_user):
    user = await new_user()
    async with asyncio.timeout(3), db.transaction() as writing:
        (await writing.get_one(User, user.id)).name = "Asha"
        await writing.flush()
        async with db.reading() as one, db.reading() as another:
            for session in (one, another):
                assert (await session.get_one(User, user.id)).name == user.name  # not decided yet
    async with db.reading() as session:
        assert (await session.get_one(User, user.id)).name == "Asha"


async def test_reading_changes_nothing(new_user):
    user = await new_user()
    async with db.reading() as session:
        (await session.get_one(User, user.id)).name = "Someone else"
        await session.flush()
    async with db.reading() as session:
        assert (await session.get_one(User, user.id)).name == user.name


async def test_a_page_that_closes_at_a_bad_moment_costs_no_connection(new_user):
    user = await new_user()
    closed = []
    event.listen(db.engine().sync_engine, "close", lambda *_: closed.append("connection"))
    in_the_middle, looks_done = asyncio.Event(), []

    async def look():
        async with db.reading() as session:
            in_the_middle.set()
            await asyncio.sleep(0.05)
            await session.get_one(User, user.id)
        looks_done.append(1)
        return SimpleNamespace(model_dump_json=lambda: "{}")

    async def page():
        async for _ in streams._events(user.id, look, lambda _: 60):
            pass

    async with asyncio.timeout(3), anyio.create_task_group() as tasks:
        tasks.start_soon(page)
        await in_the_middle.wait()
        tasks.cancel_scope.cancel()  # as Starlette does when the other side hangs up
    assert looks_done and not closed and not live._listeners.get(user.id)
