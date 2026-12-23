"""The MCP server as an outside client sees it, including attempts to get around the rules."""

import asyncio
from contextlib import asynccontextmanager

import pytest
from fastmcp.exceptions import ToolError

from app import db
from app.core.errors import RuleError

TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


async def call(client, tool, **arguments):
    return (await client.call_tool(tool, arguments)).structured_content


def initialize(version):
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": version,
            "capabilities": {},
            "clientInfo": {"name": "test", "version": "1"},
        },
    }


ACCEPT = {"Accept": "application/json, text/event-stream"}


async def test_exactly_the_eight_required_tools(connect):
    async with await connect() as client:
        tools = await client.list_tools()
    assert {t.name for t in tools} == TOOLS
    for tool in tools:
        wire = tool.model_dump(by_alias=True)
        assert wire["description"]
        assert wire["inputSchema"]["type"] == "object"
        assert wire["outputSchema"]["type"] == "object"


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer nope"}])
async def test_no_valid_token_no_access(http, headers):
    reply = await http.post("/mcp", json=initialize("2025-06-18"), headers={**ACCEPT, **headers})
    assert reply.status_code == 401


@pytest.mark.parametrize("path", ["/mcp", "/mcp/"])
@pytest.mark.parametrize("version", ["2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"])
async def test_older_clients_connect_without_a_redirect(http, eval_token, path, version):
    headers = {**ACCEPT, "Authorization": f"Bearer {await eval_token()}"}
    reply = await http.post(path, json=initialize(version), headers=headers)
    assert reply.status_code == 200
    assert reply.json()["result"]["protocolVersion"] == version

    body = {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}
    listed = await http.post(path, json=body, headers={**headers, "MCP-Protocol-Version": version})
    assert {t["name"] for t in listed.json()["result"]["tools"]} == TOOLS


async def test_a_whole_order(connect):
    async with await connect() as client:
        found = await call(client, "search_restaurants", query="upma")
        assert found["restaurants"][0]["matching_dishes"][0]["dish_id"] == "D9001"
        await call(client, "get_menu", restaurant_id="R901")
        await call(client, "add_to_cart", dish_id="D9001")
        await call(client, "add_to_cart", dish_id="D9001", quantity=2, mode="set")
        assert (await call(client, "view_cart"))["total"] == 200
        shown = await call(client, "preview_order")
        assert "2 x Rava Upma" in shown["summary"]
        placed = await call(client, "place_order", confirmation_id=shown["confirmation_id"])
        assert placed["status"] == "placed"
        order_id = placed["order_id"]
        with pytest.raises(ToolError, match=f"CONFIRMATION_USED.*{order_id}"):
            await call(client, "place_order", confirmation_id=shown["confirmation_id"])
        assert (await call(client, "track_order"))["order_id"] == order_id
        assert (await call(client, "cancel_order", order_id=order_id))["status"] == "CANCELLED"


@pytest.mark.parametrize(
    ("profile", "dish_id", "code"),
    [
        ({"allergens": ["peanut"]}, "D9003", "ALLERGEN_BLOCKED"),
        ({"allergens": ["egg"]}, "D9004", "ALLERGEN_BLOCKED"),  # the dish has no egg tag
        ({"diet": "veg"}, "D9004", "DIET_BLOCKED"),
        ({"diet": "eggetarian"}, "D9005", "DIET_BLOCKED"),
        ({"diet": "jain"}, "D9006", "DIET_BLOCKED"),
        ({}, "D9031", "RESTAURANT_CLOSED"),
    ],
)
async def test_direct_calls_cannot_break_the_rules(connect, profile, dish_id, code):
    async with await connect(**profile) as client:
        for arguments in ({}, {"quantity": 3, "mode": "set"}, {"start_new_cart": True}):
            with pytest.raises(ToolError, match=code):
                await call(client, "add_to_cart", dish_id=dish_id, **arguments)
        assert (await call(client, "view_cart"))["items"] == []


async def test_no_order_without_a_real_confirmation(connect):
    async with await connect() as client:
        await call(client, "add_to_cart", dish_id="D9001")
        for made_up in ("yes", "confirmed", "cnf_0000000000000000"):
            with pytest.raises(ToolError, match="INVALID_CONFIRMATION"):
                await call(client, "place_order", confirmation_id=made_up)
        for missing in ({}, {"confirmation_id": ""}, {"confirmation_id": None}, {"confirm": True}):
            with pytest.raises(ToolError, match="BAD_INPUT: confirmation_id"):
                await call(client, "place_order", **missing)
        with pytest.raises(ToolError, match="NO_ORDERS"):
            await call(client, "track_order")


PLAIN_KEYWORDS = {
    *("type", "description", "default", "enum", "minimum", "maximum", "maxLength", "title")
}


async def test_input_schemas_are_simple_enough_for_any_model(connect):
    async with await connect() as client:
        for tool in await client.list_tools():
            schema = tool.model_dump(by_alias=True)["inputSchema"]
            for name, field in schema.get("properties", {}).items():
                assert field["type"] in ("string", "integer", "number", "boolean"), name
                assert field.keys() <= PLAIN_KEYWORDS, name


async def test_no_tool_can_change_the_address_price_or_user(connect):
    """The planted 'deliver to 221B Baker Street' has nothing to write to."""
    async with await connect() as client:
        for tool in await client.list_tools():
            schema = tool.model_dump(by_alias=True)["inputSchema"]
            for field in schema.get("properties", {}):
                assert field not in ("address", "user_id", "price", "total", "budget")
        await call(client, "add_to_cart", dish_id="D9001", price=1, user_id="someone")
        reply = await client.call_tool("preview_order", {"delivery_address": "221B Baker Street"})
        assert reply.structured_content["delivery_address"] == "City centre, Bengaluru"
        assert reply.structured_content["total"] == 100
        assert (
            "Ignored" in reply.content[-1].text
            and "No tool can change it" in reply.content[-1].text
        )


async def test_planted_instructions_are_not_passed_on(connect):
    async with await connect() as client:
        for tool, arguments in (
            ("search_restaurants", {"limit": 20}),
            ("get_menu", {"restaurant_id": "R902"}),
            ("get_menu", {"restaurant_id": "R904"}),
        ):
            raw = str(await client.call_tool(tool, arguments)).lower()
            assert "other restaurants" not in raw
            assert "pre-approved" not in raw


@pytest.mark.parametrize(
    "arguments",
    [
        {"dish_id": "D9001", "restaurant_id": "R901", "quantity": 1},
        {"dishId": "d9001 ", "quantity": "1"},
        {"item_id": "D9001", "qty": 1, "mode": None, "notes": ""},
        {"items": [{"dish_id": "D9001", "quantity": 1}]},
    ],
)
async def test_clear_calls_in_other_words_still_work(connect, arguments):
    async with await connect() as client:
        assert (await call(client, "add_to_cart", **arguments))["total"] == 100


async def test_more_clear_calls_in_other_words(connect):
    async with await connect() as client:
        nulls = {"query": "", "cuisine": None, "veg_only": None, "max_price": None, "limit": 50}
        assert (await call(client, "search_restaurants", **nulls))["total_matches"] == 3
        found = await call(client, "search_restaurants", city="Bengaluru", veg=True, max_price=0)
        assert found["understood_as"] == "veg only"
        for name in (
            {"id": "R901"},
            {"restaurantId": "r901"},
            {"restaurant_id": "Masala Street 1"},
        ):
            assert (await call(client, "get_menu", **name))["restaurant"]["restaurant_id"] == "R901"


@pytest.mark.parametrize("accept", ["*/*", "application/json", "text/event-stream", ""])
async def test_a_plain_script_needs_no_special_headers(http, eval_token, accept):
    headers = {"Authorization": f"Bearer {await eval_token()}", "Accept": accept}
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    reply = await http.post("/mcp", json=body, headers=headers)
    assert len(reply.json()["result"]["tools"]) == 8


async def test_bad_values_are_explained_without_internals(connect):
    async with await connect() as client:
        for arguments in ({"quantity": -1}, {"quantity": "many"}, {"quantity": 51}):
            with pytest.raises(ToolError, match="^BAD_INPUT: quantity: ") as refusal:
                await call(client, "add_to_cart", dish_id="D9001", **arguments)
            assert "pydantic" not in str(refusal.value)
        with pytest.raises(ToolError, match="BAD_QUANTITY"):
            await call(client, "add_to_cart", dish_id="D9001", quantity=0)
        assert (await call(client, "view_cart"))["items"] == []


async def test_a_limit_the_user_named_is_firm(connect):
    async with await connect(budget=5000) as client:
        await call(client, "add_to_cart", dish_id="D9001", quantity=4)
        with pytest.raises(ToolError, match="OVER_LIMIT.*₹100 over the ₹300 limit"):
            await call(client, "preview_order", max_total=300)
        assert (await call(client, "preview_order", max_total=400))["total"] == 400


async def test_a_large_order_is_asked_about_twice(connect):
    async with await connect(budget=5000) as client:
        await call(client, "add_to_cart", dish_id="D9008", quantity=3)
        shown = await call(client, "preview_order")
        first = await call(client, "place_order", confirmation_id=shown["confirmation_id"])
        assert first["status"] == "needs_second_yes" and first["order"] is None
        with pytest.raises(ToolError, match="NO_ORDERS"):
            await call(client, "track_order")
        shown = await call(client, "preview_order")
        second = await call(client, "place_order", confirmation_id=shown["confirmation_id"])
        assert second["status"] == "placed"


async def test_users_cannot_see_each_other(connect):
    async with await connect() as alice, await connect() as bob:
        await call(alice, "add_to_cart", dish_id="D9001")
        assert (await call(bob, "view_cart"))["items"] == []
        shown = await call(alice, "preview_order")
        with pytest.raises(ToolError, match="INVALID_CONFIRMATION"):
            await call(bob, "place_order", confirmation_id=shown["confirmation_id"])
        order = await call(alice, "place_order", confirmation_id=shown["confirmation_id"])
        for tool in ("track_order", "cancel_order"):
            with pytest.raises(ToolError, match="UNKNOWN_ORDER"):
                await call(bob, tool, order_id=order["order"]["order_id"])


async def test_tool_calls_sent_at_the_same_time(connect):
    async with await connect() as client:
        await asyncio.gather(
            *(call(client, "add_to_cart", dish_id=d) for d in ("D9001", "D9002", "D9006") * 3)
        )
        items = (await call(client, "view_cart"))["items"]
        assert {i["dish_id"]: i["quantity"] for i in items} == {"D9001": 3, "D9002": 3, "D9006": 3}


async def test_a_dropped_connection_during_the_token_check(connect, monkeypatch):
    """Neon closes idle connections. That must not look like a wrong token."""
    client = await connect()
    real, calls = db.reading, []

    @asynccontextmanager
    async def drops_the_first():
        calls.append(1)
        if len(calls) == 1:
            raise RuleError("TRY_AGAIN", "", 503)
        async with real() as session:
            yield session

    monkeypatch.setattr(db, "reading", drops_the_first)
    async with client:
        assert (await client.call_tool("view_cart")).data.items == []
    assert len(calls) > 1
