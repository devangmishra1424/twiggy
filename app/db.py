"""Database engine and transactions.

Production uses Postgres (Neon) because the web host wipes its disk on every restart.
Without DATABASE_URL we use a local SQLite file, so tests and a fresh clone need no setup.
"""

import logging
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from uuid import uuid4

from sqlalchemy import event
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import DataError, InterfaceError, InternalError, OperationalError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config import ROOT, get_settings
from app.core import live
from app.core.errors import RuleError

logger = logging.getLogger(__name__)


def postgres_options(raw: str) -> tuple[URL, dict]:
    """Turn a standard Postgres URL into what the asyncpg driver accepts.

    Neon's URLs carry libpq options (sslmode, channel_binding) that asyncpg rejects.
    """
    url = make_url(raw).set(drivername="postgresql+asyncpg")
    query = dict(url.query)
    sslmode = query.pop("sslmode", None)
    query.pop("channel_binding", None)

    connect_args: dict = {}
    if sslmode and sslmode != "disable":
        connect_args["ssl"] = sslmode
    if url.host and "pooler." in url.host:
        # The pooled address of Neon, or of Supabase, shares server connections between clients,
        # so prepared statements must not be cached or reuse a name.
        query["prepared_statement_cache_size"] = "0"
        connect_args["statement_cache_size"] = 0
        connect_args["prepared_statement_name_func"] = lambda: f"__asyncpg_{uuid4()}__"
    return url.set(query=query), connect_args


def make_engine(raw_url: str) -> AsyncEngine:
    if not raw_url:
        if get_settings().render:
            # A SQLite file there would lose every account and order at the next restart.
            raise RuntimeError("DATABASE_URL is not set. Add the address of the Postgres database.")
        raw_url = f"sqlite+aiosqlite:///{(ROOT / 'twiggy.db').as_posix()}"
    if raw_url.startswith("sqlite"):
        return _sqlite_engine(raw_url)

    url, connect_args = postgres_options(raw_url)
    # Neon sleeps after five idle minutes and drops its connections, so recycle them sooner
    # and test each one before use.
    return create_async_engine(
        url, connect_args=connect_args, pool_pre_ping=True, pool_recycle=240, pool_size=5
    )


def _sqlite_engine(url: str) -> AsyncEngine:
    engine = create_async_engine(url)

    @event.listens_for(engine.sync_engine, "connect")
    def _on_connect(connection, _record):
        connection.isolation_level = None  # we send BEGIN ourselves, below
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=10000")
        cursor.close()

    @event.listens_for(engine.sync_engine, "begin")
    def _on_begin(connection):
        # SQLite has no row locks. Taking the write lock up front gives the same guarantee
        # as SELECT ... FOR UPDATE on Postgres: one cart change at a time.
        only_reads = connection.get_execution_options().get("only_reads")
        connection.exec_driver_sql("BEGIN" if only_reads else "BEGIN IMMEDIATE")

    return engine


_engine: AsyncEngine | None = None
_sessions: async_sessionmaker[AsyncSession] | None = None


def engine() -> AsyncEngine:
    global _engine, _sessions
    if _engine is None:
        _engine = make_engine(get_settings().database_url)
        _sessions = async_sessionmaker(_engine, expire_on_commit=False)
    return _engine


@asynccontextmanager
async def transaction() -> AsyncIterator[AsyncSession]:
    """One unit of work: commits at the end, rolls back if anything raises. Pages that show the
    same cart hear of it after the commit."""
    with _errors_in_plain_words():
        engine()
        assert _sessions is not None
        async with _sessions.begin() as session:
            yield session
        live.tell(session)


@asynccontextmanager
async def reading() -> AsyncIterator[AsyncSession]:
    """For work that changes nothing. If it did, that would be thrown away.

    On SQLite, any number of these run side by side, and none waits for a `transaction`.
    """
    with _errors_in_plain_words():
        engine()
        assert _sessions is not None
        async with _sessions() as session:
            await session.connection(execution_options={"only_reads": True})
            yield session


@contextmanager
def _errors_in_plain_words() -> Iterator[None]:
    try:
        yield
    except DataError:  # Postgres can't store a NUL character, for example
        raise RuleError(
            "BAD_INPUT", "This contains characters or numbers that can't be stored.", 422
        ) from None
    except (OperationalError, InterfaceError, InternalError, OSError) as error:
        logger.warning("No answer from the database: %r", error)
        # Trying again is safe even for an order, because a confirmation id works only once.
        raise RuleError(
            "TRY_AGAIN", "Twiggy could not reach its database. Try again in a few seconds.", 503
        ) from error


async def close() -> None:
    global _engine, _sessions
    if _engine is not None:
        await _engine.dispose()
    _engine = _sessions = None
