"""Stands in for the model servers of Google and Groq, and talks to Genie like the web app.

With a script we decide what the "model" says, so a test can try what a confused or manipulated
model might do.
"""

import json
import re

import httpx
import httpx2

# Ids, tool names and advice to assistants. None of it may reach a person.
_FOR_ASSISTANTS = re.compile(
    r"\b[DR]\d{4}\b|\bR9\d\d\b|\bcnf_|\w_\w|\b[Tt]h(?:e|is) user\b|\b[A-Z]{4,}_"
)


def call(tool: str, **arguments) -> dict:
    """A tool call in a scripted answer."""
    return {"name": tool, "arguments": json.dumps(arguments)}


class ScriptedModel:
    def __init__(self):
        self.script: list = []
        self.requests: list[dict] = []

    def will(self, *answers) -> None:
        """What the model answers, one after the other: a text, a tool call, a list of these, a
        status code, or a function that gets the request and returns one of them."""
        self.script += answers

    def saw(self) -> str:
        """Everything the model has read in its last request."""
        return json.dumps(self.requests[-1]["messages"], ensure_ascii=False)

    async def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(json.loads(request.content))
        answer = self.script.pop(0) if self.script else 503
        if callable(answer):
            answer = answer(self.requests[-1])
        if isinstance(answer, httpx2.Response):
            return answer
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, int):
            return httpx2.Response(answer, text="scripted failure")
        return httpx2.Response(200, text=stream(answer if isinstance(answer, list) else [answer]))


def stream(parts: list[str | dict]) -> str:
    """The parts of one answer as server-sent events, with the text word by word."""
    deltas = []
    for number, part in enumerate(parts):
        if isinstance(part, str):
            deltas += [{"content": word} for word in re.findall(r"\s*\S+", part)]
        else:
            whole = {"index": number, "id": f"call_{number}", "type": "function", "function": part}
            deltas.append({"tool_calls": [whole]})
    chunks = [{"choices": [{"delta": delta}]} for delta in deltas]
    chunks.append({"choices": [], "usage": {"prompt_tokens": 1000, "total_tokens": 1050}})
    return "".join(f"data: {json.dumps(chunk)}\n\n" for chunk in chunks) + "data: [DONE]\n\n"


class Answer:
    """One answer of Genie, as the web app gets it."""

    def __init__(self, events: list[dict]):
        self.events = events
        self.text = "".join(e["text"] for e in events if e["type"] == "text")

    def last(self, kind: str) -> dict | None:
        return next((e for e in reversed(self.events) if e["type"] == kind), None)

    @property
    def tools(self) -> list[str]:
        """The finished tool calls: a name, or "name: CODE" for one that was refused."""
        done = [e for e in self.events if e["type"] == "tool" and e["status"] != "running"]
        return [e["name"] + ("" if e["status"] == "ok" else f": {e['status']}") for e in done]

    def sent(self, tool: str) -> dict:
        """The inputs of the last call of this tool."""
        calls = [e for e in self.events if e["type"] == "tool" and e["name"] == tool]
        return calls[-1]["arguments"]

    @property
    def cart(self) -> dict[str, int]:
        return {i["name"]: i["quantity"] for i in (self.last("cart") or {"items": []})["items"]}


class Chat:
    def __init__(self, http: httpx.AsyncClient, token: str):
        self.http, self.headers = http, {"Authorization": f"Bearer {token}"}

    async def say(self, message: str) -> Answer:
        body = {"message": message}
        reply = await self.http.post("/api/chat", json=body, headers=self.headers, timeout=60)
        assert reply.status_code == 200, reply.text
        assert reply.headers["content-type"].startswith("text/event-stream")
        lines = [line for line in reply.text.split("\n\n") if line]
        events = [json.loads(line.removeprefix("data: ")) for line in lines]
        assert events[-1]["type"] == "done"
        answer = Answer(events)
        assert not _FOR_ASSISTANTS.search(answer.text), answer.text
        return answer

    async def get(self, path: str):
        return (await self.http.get(path, headers=self.headers)).json()

    async def cart(self) -> dict[str, int]:
        return {line["name"]: line["quantity"] for line in (await self.get("/api/cart"))["items"]}

    async def post(self, path: str, body: dict) -> dict:
        reply = await self.http.post(path, json=body, headers=self.headers)
        assert reply.status_code == 200, reply.text
        return reply.json()

    async def order(self, dishes: dict[str, int]) -> str:
        """An order from the pages, without Genie. Returns its id."""
        for dish_id, quantity in dishes.items():
            await self.post("/api/cart", {"dish_id": dish_id, "quantity": quantity})
        shown = await self.post("/api/orders/preview", {})
        placed = await self.post("/api/orders", {"confirmation_id": shown["confirmation_id"]})
        return placed["order_id"]
