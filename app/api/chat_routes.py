"""Genie's chat: one message goes in, and the answer comes back as it is made.

The answer is a stream of server-sent events, each a JSON object with a `type`:

- `text`: the next piece of the answer. All pieces together are all of it, so a client that shows
  no cards needs nothing else.
- `tool`: a tool call, once when it starts and again when it ends.
- `dishes`, `meals`, `cart`, `preview`, `order`: cards, straight from the tools and never from a
  model. `dishes` can come twice. The later cards replace the earlier ones, and the first card is
  the dish that the text speaks of. `meals` are whole meals for several people.
- `together`: the shared cart, with the link and the names of friends. The text has neither.
- `question`: answers to tap. `noted`: an allergy or diet that now holds for this chat.
- `done`: the end, with the time and the tokens it took.
"""

import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, StringConstraints

from app import db
from app.api.deps import Bearer, CurrentUser, RateLimit
from app.config import get_settings
from app.core.errors import RuleError
from app.genie import agent, ears, memory
from app.genie.memory import ChatLine

router = APIRouter(prefix="/api/chat", tags=["genie"])
logger = logging.getLogger(__name__)
LONGEST_ANSWER_SECONDS = 90
few_messages = RateLimit(get_settings().chat_messages_per_minute)
few_recordings = RateLimit(10)

_answering: set[str] = set()  # users whose message is being answered now
_tasks: set[asyncio.Task] = set()  # asyncio itself doesn't keep running tasks alive


class NewMessage(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class Words(BaseModel):
    text: str  # empty if nobody spoke
    is_sure: bool  # false if a person should look at it first


class Conversation(BaseModel):
    lines: list[ChatLine]
    answering: bool  # true while the last message is still being answered


@router.get("")
async def read_chat(user: CurrentUser) -> Conversation:
    # Asked before the lines are read. An answer that is saved in between would be missing in them,
    # and with "not answering" nobody would look again.
    answering = user.id in _answering
    async with db.reading() as session:
        _, lines = await memory.load(session, user)
    return Conversation(lines=lines, answering=answering)


@router.delete("", status_code=204)
async def start_new_chat(user: CurrentUser) -> None:
    """Forgets the conversation. The cart stays."""
    _check_not_answering(user.id)
    async with db.transaction() as session:
        await memory.forget(session, user)


@router.post("", dependencies=[Depends(few_messages)])
async def send_message(new: NewMessage, user: CurrentUser, bearer: Bearer) -> StreamingResponse:
    _check_not_answering(user.id)
    _answering.add(user.id)
    try:
        now = await agent.begin(user, new.message)
    except BaseException:
        _answering.discard(user.id)
        raise
    events: asyncio.Queue[dict] = asyncio.Queue()
    # Not part of this request, so the answer is finished and kept even if the connection drops.
    task = asyncio.create_task(_answer(now, bearer.credentials, new.message, events))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)
    return StreamingResponse(
        _stream(events), media_type="text/event-stream", headers={"Cache-Control": "no-cache"}
    )


@router.post("/speech", dependencies=[Depends(few_recordings)])
async def write_down(request: Request, _: CurrentUser, language: ears.Language = "en") -> Words:
    """Turns a recording into words, for a browser that can't. Sends nothing to Genie yet.

    The body is the recording itself, as WebM, Ogg, MP4 or WAV.
    """
    kind = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    if kind not in ears.FORMATS:
        raise RuleError("BAD_INPUT", f"Send a recording: {', '.join(ears.FORMATS)}.", 415)
    heard = await ears.words_in(await request.body(), kind, language)
    return Words(text=heard.text, is_sure=heard.is_sure)


def _check_not_answering(user_id: str) -> None:
    """One message at a time, so that two quick clicks on "Yes" can't get in each other's way."""
    if user_id in _answering:
        raise RuleError("STILL_ANSWERING", "Genie is still answering your last message.")


async def _stream(events: asyncio.Queue[dict]) -> AsyncIterator[str]:
    while True:
        event = await events.get()
        yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
        if event["type"] == "done":
            return


async def _answer(now: agent.Situation, token: str, said: str, events: asyncio.Queue) -> None:
    started, sent = time.monotonic(), []

    def emit(kind: str, data: dict) -> None:
        sent.append({"type": kind, **data})
        events.put_nowait(sent[-1])

    turn = None
    try:
        async with asyncio.timeout(LONGEST_ANSWER_SECONDS):
            turn = await agent.answer(now, token, said, emit)
    except Exception:
        logger.exception("Genie could not answer")
        emit("text", {"text": "\n\nSomething went wrong on my side. Please try that again."})
    done = {
        "ms": round(1000 * (time.monotonic() - started)),
        "models": [
            {"name": r.model, "tokens_in": r.tokens_in, "tokens_out": r.tokens_out}
            for r in (turn.replies if turn else [])
        ],
        "no_model": turn.no_model if turn else False,
    }
    try:
        await _keep(now, sent, done, turn.memory if turn else None)
    finally:
        _answering.discard(now.user.id)
        emit("done", done)


async def _keep(
    now: agent.Situation, sent: list[dict], done: dict, remembered: memory.Memory | None
) -> None:
    """Saves the answer with its cards. After a failure Genie remembers what it did before, so a
    "yes" can be said again. A confirmation id works only once, so that is safe."""
    calls = {e["id"]: e for e in sent if e["type"] == "tool"}  # how each call ended
    cards = [e for e in sent if e["type"] not in ("tool", "text")]
    line = ChatLine(
        role="genie",
        text="".join(e["text"] for e in sent if e["type"] == "text").strip(),
        events=[*calls.values(), *cards, {"type": "done", **done}],
    )
    for last_try in (False, True):
        try:
            async with db.transaction() as session:
                await memory.save(session, now.user, line, remembered)
            return
        except RuleError:  # a dropped connection. The second try opens a new one.
            if last_try:
                logger.exception("Genie's answer was not saved")
