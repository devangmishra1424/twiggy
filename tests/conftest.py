"""Shared fixtures.

Tests use a small hand-made catalogue (tests/data) with the same traps as the real one.
They run on SQLite by default. Set TEST_DATABASE_URL to run them on Postgres.
"""

import asyncio
import os
from datetime import timedelta
from pathlib import Path

import httpx
import httpx2
import pytest
import uvicorn
from fastmcp import Client

from app import db, seed
from app.api import account_routes, chat_routes, together_routes
from app.config import get_settings
from app.core import accounts, clock, weather
from app.genie import models, words
from app.genie.tools import Tools
from tests.scripted_model import Chat, ScriptedModel

TEST_DATA = Path(__file__).parent / "data"
NO_MODELS = models.Models([])


@pytest.fixture(scope="session", autouse=True)
async def database(tmp_path_factory):
    settings = get_settings()
    settings.data_dir = TEST_DATA
    settings.app_url = ""  # no weather
    settings.database_url = os.environ.get("TEST_DATABASE_URL") or (
        f"sqlite+aiosqlite:///{(tmp_path_factory.mktemp('db') / 'test.db').as_posix()}"
    )
    await seed.prepare_database()
    yield
    await db.close()


@pytest.fixture
def outside(monkeypatch):
    """Makes it rain, for example. Without this, the tests know no weather."""

    def is_like(kind: str | None, degrees: int = 21) -> None:
        reading = weather.Reading("", degrees, kind)
        monkeypatch.setattr(weather, "now_in", lambda city: reading._replace(city=city))

    return is_like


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
    real_now = clock.now
    offset = timedelta(0)
    monkeypatch.setattr(clock, "now", lambda: real_now() + offset)

    def move(**delta):
        nonlocal offset
        offset += timedelta(**delta)

    return move


@pytest.fixture(scope="session")
async def base_url(database):
    """The whole app on a real local port, so redirects and headers behave as in production."""
    server = uvicorn.Server(uvicorn.Config("app.main:app", port=0, log_level="warning"))
    task = asyncio.create_task(server.serve())
    while not server.started:
        await asyncio.sleep(0.01)
    yield f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}"
    server.should_exit = True
    await task


@pytest.fixture
async def http(base_url):
    async with httpx.AsyncClient(base_url=base_url, follow_redirects=False) as client:
        yield client


@pytest.fixture
def eval_token(http):
    """Gets a token exactly as the grader does."""

    async def make(**profile):
        body = {"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 500, **profile}
        reply = await http.post("/api/eval/token", json=body)
        assert reply.status_code == 200, reply.text
        return reply.json()["token"]

    return make


@pytest.fixture
def connect(base_url, eval_token):
    """An MCP client logged in as a fresh user with the given profile."""

    async def make(**profile):
        return Client(f"{base_url}/mcp", auth=await eval_token(**profile))

    return make


@pytest.fixture(autouse=True)
def fresh_limits():
    """All tests share one address, so together they would be too many calls per minute."""
    a, c = account_routes, chat_routes
    of_accounts = (a.few_logins, a.few_signups, a.few_eval_tokens)
    for limit in (*of_accounts, c.few_messages, c.few_recordings, together_routes.few_joins):
        limit.forget()


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    """No test talks to a real model, whatever keys are in the environment."""
    monkeypatch.setattr(models, "_models", NO_MODELS)


@pytest.fixture
def model(no_model, monkeypatch):
    """Genie's only model. A test writes its answers."""
    scripted = ScriptedModel()
    client = httpx2.AsyncClient(transport=httpx2.MockTransport(scripted))
    chain = [models.Model("test", "scripted", "http://model/v1", "key")]
    monkeypatch.setattr(models, "_models", models.Models(chain, client))
    monkeypatch.setattr(words, "_answers", {})
    return scripted


@pytest.fixture
def chat(http, eval_token):
    """Starts a conversation with Genie as a fresh user."""

    async def start(**profile):
        return Chat(http, await eval_token(**profile))

    return start


@pytest.fixture
async def me(chat, model):
    """Someone in Chennai with three dishes in the cart: 2 Medu Vada, 1 Rava Upma (Regular) and 1
    Lemon Rice (Special). There is a model, so a test can see that it isn't asked."""
    person = await chat(city="Chennai", budget=None)
    for dish, quantity in [("D9061", 2), ("D9064", 1), ("D9067", 1)]:
        await person.post("/api/cart", {"dish_id": dish, "quantity": quantity})
    return person


@pytest.fixture
def meanwhile(monkeypatch):
    """Something that happens on another page just before Genie calls a tool."""

    def arrange(do, before: str = "search_restaurants") -> None:
        call = Tools.call

        async def call_after_that(self, name, **arguments):
            if name == before:
                monkeypatch.setattr(Tools, "call", call)  # only once
                await do()
            return await call(self, name, **arguments)

        monkeypatch.setattr(Tools, "call", call_after_that)

    return arrange
