"""Genie's way to the tools: our own /mcp, as an MCP client with the user's token.

It gets no private entrance, so every rule that holds for Claude or Cursor holds for Genie. The
calls stay inside this server process, which saves a trip over the network.
"""

import time
from collections.abc import Callable
from typing import Self

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from app.core.views import rupees
from app.core.wording import for_person
from app.mcp_server.server import mcp, mcp_app

Emit = Callable[[str, dict], None]


class Refused(Exception):
    """A tool said no. The message explains why."""

    def __init__(self, text: str):
        code, _, message = text.partition(": ")
        super().__init__(text)
        self.code = code
        self.message = message or text


class Tools:
    def __init__(self, token: str, emit: Emit):
        self.calls = 0
        self._emit = emit
        inside_this_server = httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=mcp_app),
            headers={"Authorization": f"Bearer {token}"},
            timeout=None,  # the database has its own time limits
        )
        self._client = Client(
            streamable_http_client("http://twiggy/mcp", http_client=inside_this_server),
            # Checking our own replies against our own schema takes longer than all the rest.
            validate_tool_results=False,
        )

    async def __aenter__(self) -> Self:
        await self._client.__aenter__()
        return self

    async def __aexit__(self, *error) -> None:
        await self._client.__aexit__(*error)

    async def call(self, name: str, /, **arguments) -> dict:
        """Calls a tool, and shows the call to the user while it runs."""
        self.calls += 1
        shown = {"id": self.calls, "name": name, "arguments": arguments}
        self._emit("tool", {**shown, "status": "running"})
        started = time.perf_counter()
        result = await self._client.call_tool(name, arguments)
        ended = {**shown, "ms": round(1000 * (time.perf_counter() - started))}
        if result.is_error:
            refused = Refused(result.content[0].text)
            why = for_person(refused.message) or refused.message
            self._emit("tool", {**ended, "status": refused.code, "result": why})
            raise refused
        reply = result.structured_content
        self._emit("tool", {**ended, "status": "ok", "result": in_short(name, reply)})
        return reply


_ENOUGH_NAMES = 3


def in_short(tool: str, reply: dict) -> str:
    """What came back, for the list of calls that the user can open."""
    match tool:
        case "search_restaurants":
            return _some([place["name"] for place in reply["restaurants"]]) or "nothing fits"
        case "get_menu":
            fits, blocked = len(reply["dishes"]), len(reply["blocked_dishes"])
            return f"{fits} dishes that you can have, {blocked} that you can't"
        case "add_to_cart" | "view_cart" | "preview_order":
            lines = [f"{line['quantity']} x {line['name']}" for line in reply["items"]]
            return f"{_some(lines) or 'empty'}: {rupees(reply['total'])}"
        case "place_order":
            return reply["order_id"] or "asks for a second yes"
        case _:
            return f"{reply['order_id']}: {reply['message']}"


def _some(names: list[str]) -> str:
    """The first few, as a plan for a group looks at every kitchen in the city."""
    shown, others = names[:_ENOUGH_NAMES], len(names) - _ENOUGH_NAMES
    return ", ".join(shown) + (f" and {others} more" if others > 0 else "")


# --- What the model is offered ---

# Only code places an order, after it has read a clear yes. The model never sees this tool.
_NOT_FOR_THE_MODEL = {"place_order"}
# Inputs that code fills in, or that make no sense in this chat.
_FILLED_IN_BY_CODE = {"max_total", "start_new_cart", "city", "limit"}
_WORDS = {"type": "array", "items": {"type": "string"}}
_ONLY_IN_THIS_CHAT = [
    {
        "name": "ask_user",
        "description": "Ask the user one short question and wait. Only when the request gives "
        "nothing to go on, or could mean two different things.",
        "parameters": {
            "type": "object",
            "properties": {
                "question": {"type": "string"},
                "options": {**_WORDS, "description": "2 to 4 short answers to tap"},
            },
            "required": ["question", "options"],
        },
    },
    {
        "name": "avoid_allergens",
        "description": "Remember something the user can't eat, for the rest of the chat. Call it "
        "when they mention an allergy that the app has not told you about.",
        "parameters": {
            "type": "object",
            "properties": {"allergens": _WORDS},
            "required": ["allergens"],
        },
    },
]


async def for_the_model() -> list[dict]:
    """Our MCP tools in OpenAI's format, plus two that only exist in this chat."""
    functions = []
    for tool in await mcp.list_tools():
        if tool.name in _NOT_FOR_THE_MODEL:
            continue
        inputs = {
            # Model APIs differ in how much of JSON Schema they take. The tools check limits anyway.
            name: {key: schema[key] for key in ("type", "description", "enum") if key in schema}
            for name, schema in tool.parameters["properties"].items()
            if name not in _FILLED_IN_BY_CODE
        }
        required = tool.parameters.get("required", [])
        schema = {"type": "object", "properties": inputs, "required": required}
        functions.append({"name": tool.name, "description": tool.description, "parameters": schema})
    return [{"type": "function", "function": f} for f in [*functions, *_ONLY_IN_THIS_CHAT]]
