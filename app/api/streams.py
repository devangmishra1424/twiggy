"""Server-sent events: how something is now, and again whenever it changes."""

import asyncio
import time
from collections.abc import AsyncIterator, Awaitable, Callable

import anyio
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.core import live
from app.core.errors import RuleError

# A line without any news. The web app takes a longer silence for a broken connection, and some
# proxies close one.
SIGN_OF_LIFE_EVERY = 10  # seconds


async def follow(
    owner: str,
    look: Callable[[], Awaitable[BaseModel]],
    look_again_in: Callable[[BaseModel], float | None],
    keep_free: int = 0,
) -> StreamingResponse:
    """Sends what `look` finds at every change to the cart or an order of `owner`, and when the
    clock alone can have changed it: after `look_again_in` seconds. None ends it.

    There is a limit to open pages for one owner. `keep_free` leaves some of it to others."""
    live.check_room(owner, keep_free)
    await look()  # before the reply starts, so that an unknown order is still a 404
    return StreamingResponse(_events(owner, look, look_again_in), media_type="text/event-stream")


async def _events(owner, look, look_again_in) -> AsyncIterator[str]:
    with live.listening(owner) as something_new:
        while True:
            something_new.clear()  # before the look, so that no change falls between the two
            try:
                # A look that has begun always ends. Cutting it off, because a page was closed at
                # that moment, would cost a connection to the database.
                with anyio.CancelScope(shield=True):
                    now = await look()
            except RuleError:
                return  # whoever follows this asks again, and gets the reason
            yield f"data: {now.model_dump_json()}\n\n"
            wait = look_again_in(now)
            if wait is None:
                return
            until = time.monotonic() + wait
            while not something_new.is_set() and (left := until - time.monotonic()) > 0:
                try:
                    await asyncio.wait_for(something_new.wait(), min(left, SIGN_OF_LIFE_EVERY))
                except TimeoutError:
                    yield ": still here\n\n"
