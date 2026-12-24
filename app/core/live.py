"""Tells open pages at once that something has changed, so that they need not ask all the time.

It is kept in memory, as we run one server. And it carries no news itself: whoever hears of a change
reads the database again, so nothing here can show anybody something wrong.
"""

import asyncio
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import RuleError

_KEY = "whose cart or order has changed"
_MOST = 60  # open pages for one cart. Twenty friends with three each are fine, a script is not.
_listeners: dict[str, set[asyncio.Event]] = {}


def changed(session: AsyncSession, user_id: str) -> None:
    """Something of this user's is different, once the transaction has gone through."""
    session.info.setdefault(_KEY, set()).add(user_id)


def tell(session: AsyncSession) -> None:
    """Called after every commit."""
    for user_id in session.info.pop(_KEY, ()):
        for something_new in _listeners.get(user_id, ()):
            something_new.set()


def check_room(user_id: str, keep_free: int = 0) -> None:
    if len(_listeners.get(user_id, ())) >= _MOST - keep_free:
        raise RuleError("SLOW_DOWN", "This is open in too many places. Close some of them.", 429)


@contextmanager
def listening(user_id: str) -> Iterator[asyncio.Event]:
    something_new = asyncio.Event()
    _listeners.setdefault(user_id, set()).add(something_new)
    try:
        yield something_new
    finally:
        _listeners[user_id].discard(something_new)
        if not _listeners[user_id]:
            del _listeners[user_id]
