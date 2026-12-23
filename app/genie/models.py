"""The free models behind Genie, tried one after the other.

They all speak OpenAI's chat format, so one small client is enough. A model that is out of quota,
slow or broken rests for a while and the next one takes over, also halfway through an answer.
"""

import copy
import json
import logging
import re
import time
from asyncio import timeout
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import NamedTuple

import httpx2

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

_ADDRESSES = {
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
    "groq": "https://api.groq.com/openai/v1",
}
_LONGEST_ANSWER_SECONDS = 30
# A free server that says nothing for this long is not going to be quick.
_WAITING = httpx2.Timeout(5, read=12)

# Some models write "Kadai Paneer" and "₹ 200" with characters that only look like a space or a
# hyphen, and every check of their words would miss that. The last four can't be seen at all.
_PLAIN = {
    **dict.fromkeys([0xA0, *range(0x2000, 0x200B), 0x202F, 0x205F, 0x3000], " "),
    **dict.fromkeys([0x2010, 0x2011], "-"),
    **dict.fromkeys([0xAD, 0x200B, 0x2060, 0xFEFF], ""),
}

OnText = Callable[[str], None]


class Model(NamedTuple):
    provider: str
    name: str
    address: str
    key: str


@dataclass
class Reply:
    """What a model answered: text, tool calls or both."""

    model: str
    text: str = ""
    calls: list[dict] = field(default_factory=list)
    tokens_in: int = 0
    tokens_out: int = 0

    def as_message(self) -> dict:
        """The answer in the form the same model wants it back.

        Google puts a signature inside each tool call and refuses the next request without it, so
        a call goes back with everything that was in it.
        """
        message: dict = {"role": "assistant"}
        if self.text:
            message["content"] = self.text
        if self.calls:
            message["tool_calls"] = self.calls
        return message


class NoModel(Exception):
    """Every model is resting or failed, or there are no keys."""


class _Failed(Exception):
    def __init__(self, reason: str, rest_seconds: float):
        super().__init__(reason)
        self.rest_seconds = rest_seconds


class Models:
    def __init__(self, models: list[Model], client: httpx2.AsyncClient | None = None):
        self.models = models
        self._client = client or httpx2.AsyncClient(timeout=_WAITING)
        self._resting: dict[Model, float] = {}
        self._failures_in_a_row: Counter[Model] = Counter()

    def awake(self) -> list[Model]:
        now = time.monotonic()
        return [m for m in self.models if self._resting.get(m, 0) <= now]

    async def ask(
        self,
        messages_for: Callable[[str], list[dict]],
        tools: list[dict],
        new_text: Callable[[], OnText],
        seconds: float,
    ) -> Reply:
        """The first complete answer that any model gives within this time.

        `messages_for` gets the name of the model. `new_text` is called each time a model starts,
        and returns the function that takes its words.
        """
        until = time.monotonic() + seconds
        for model in self.awake():
            left = until - time.monotonic()
            if left < 1:
                break
            reply = Reply(model.name)
            try:
                async with timeout(min(left, _LONGEST_ANSWER_SECONDS)):
                    await self._stream(model, messages_for(model.name), tools, new_text(), reply)
            except (_Failed, httpx2.HTTPError, TimeoutError) as problem:
                self._let_rest(model, problem)
                continue
            del self._failures_in_a_row[model]
            if reply.text or reply.calls:
                return reply
        raise NoModel

    def _let_rest(self, model: Model, problem: Exception) -> None:
        self._failures_in_a_row[model] += 1
        rest = getattr(problem, "rest_seconds", 30)
        if self._failures_in_a_row[model] >= 3:
            rest = max(rest, 300)
        self._resting[model] = time.monotonic() + rest
        logger.warning("%s rests for %.0f s: %r", model.name, rest, problem)

    async def _stream(
        self, model: Model, messages: list[dict], tools: list[dict], on_text: OnText, reply: Reply
    ) -> None:
        body = {
            "model": model.name,
            "messages": messages,
            **({"tools": _tools_for(model, tools)} if tools else {}),
            "reasoning_effort": "low",
            "max_tokens": 1500,  # includes the thinking
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        async with self._client.stream(
            "POST",
            f"{model.address}/chat/completions",
            headers={"Authorization": f"Bearer {model.key}"},
            json=body,
        ) as response:
            if response.status_code != 200:
                problem = (await response.aread()).decode(errors="replace")
                raise _failure(response.status_code, response.headers, problem)
            async for line in response.aiter_lines():
                if not line.startswith("data:") or line.endswith("[DONE]"):
                    continue
                try:
                    chunk = json.loads(line[5:])
                    _read_chunk(chunk, reply, on_text)
                except (AttributeError, KeyError, TypeError, ValueError) as wrong:
                    raise _Failed(f"can't read {line[:200]!r}: {wrong!r}", 30) from wrong


def _tools_for(model: Model, tools: list[dict]) -> list[dict]:
    """Some models send null for an input they leave out. Groq refuses such a call, unless the
    type allows it. Google refuses a type that does."""
    if model.provider != "groq":
        return tools
    tools = copy.deepcopy(tools)
    for tool in tools:
        inputs = tool["function"]["parameters"]
        for name, schema in inputs["properties"].items():
            if name not in inputs["required"]:
                schema["type"] = [schema["type"], "null"]
                if "enum" in schema:
                    schema["enum"] = [*schema["enum"], None]
    return tools


def _read_chunk(chunk: dict, reply: Reply, on_text: OnText) -> None:
    if problem := chunk.get("error") or (chunk.get("x_groq") or {}).get("error"):
        raise _failure(500, {}, str(problem))
    if usage := chunk.get("usage") or (chunk.get("x_groq") or {}).get("usage"):
        reply.tokens_in = usage.get("prompt_tokens") or 0
        reply.tokens_out = (usage.get("total_tokens") or 0) - reply.tokens_in
    for choice in chunk.get("choices") or []:
        delta = choice.get("delta") or {}
        if text := (delta.get("content") or "").translate(_PLAIN):
            reply.text += text
            on_text(text)
        for part in delta.get("tool_calls") or []:
            _add_part(reply.calls, part)


def _add_part(calls: list[dict], part: dict) -> None:
    """Some servers send a tool call in pieces. Others send it whole, and give several calls the
    same index or no id. Only the first piece of a call has a name."""
    said = part.get("function") or {}
    index, new_id = part.pop("index", None), part.get("id")
    current = calls[index] if index is not None and index < len(calls) else (calls or [None])[-1]
    if current is None or (said.get("name") and (not new_id or new_id != current["id"])):
        current = {**part, "id": new_id or f"call_{len(calls)}", "type": "function"}
        current["function"] = {"name": said.get("name") or "", "arguments": ""}
        calls.append(current)
    current["function"]["arguments"] += said.get("arguments") or ""


def _failure(status: int, headers, problem: str) -> _Failed:
    """How long to leave a model alone depends on what went wrong."""
    reason = f"{status} {' '.join(problem.split())[:300]}"
    if status == 429:
        named = headers.get("retry-after") or next(
            iter(re.findall(r'"retryDelay":\s*"(\d+)', problem)), "60"
        )
        rest = float(named) if re.fullmatch(r"\d+(\.\d+)?", named) else 60
        used_up = re.search(r"per ?day|\((?:RPD|TPD)\)", problem, re.IGNORECASE)
        return _Failed(reason, max(rest, 3600) if used_up else max(rest, 5))
    if status in (401, 403, 404):  # a wrong key or a retired model won't fix itself
        return _Failed(reason, 3600)
    # A 400 is about this one request, so the next message may well work.
    return _Failed(reason, 0 if status == 400 else 30)


def models_from(settings: Settings) -> list[Model]:
    """Reads "gemini:gemini-3.5-flash-lite,groq:openai/gpt-oss-120b". No key, no model."""
    chain = []
    for entry in filter(None, (part.strip() for part in settings.genie_models.split(","))):
        provider, _, name = entry.partition(":")
        address = _ADDRESSES.get(provider) or settings.other_base_url.rstrip("/")
        key = {"gemini": settings.gemini_api_key, "groq": settings.groq_api_key}.get(
            provider, settings.other_api_key
        )
        if address and key:
            chain.append(Model(provider, name, address, key))
    return chain


_models: Models | None = None


def current() -> Models:
    global _models
    if _models is None:
        _models = Models(models_from(get_settings()))
        names = ", ".join(m.name for m in _models.models)
        logger.info("Genie's models: %s", names or "none, so it orders with plain rules only")
    return _models
