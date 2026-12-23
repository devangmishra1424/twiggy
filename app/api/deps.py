"""Shared pieces for the REST routes: who is calling, and how often."""

import time
from collections import defaultdict, deque
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app import db
from app.core import accounts
from app.core.errors import RuleError
from app.models import User

_bearer = HTTPBearer(auto_error=False, description="A token from /api/auth or /api/eval/token")
Bearer = Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]


async def current_user(bearer: Bearer) -> User:
    """The user comes from the token and nowhere else. No route accepts a user id."""
    if bearer is None:
        raise RuleError("LOGIN_REQUIRED", "Send 'Authorization: Bearer <token>'.", http_status=401)
    async with db.transaction() as session:
        user = await accounts.user_for_token(session, bearer.credentials)
    if user is None:
        raise RuleError("BAD_TOKEN", "This token is wrong or has expired.", http_status=401)
    return user


CurrentUser = Annotated[User, Depends(current_user)]


class RateLimit:
    """At most `per_minute` calls from one address. Kept in memory, as we run one server."""

    def __init__(self, per_minute: int):
        self.per_minute = per_minute
        self._calls: dict[str, deque[float]] = defaultdict(deque)

    async def __call__(self, request: Request) -> None:
        now = time.monotonic()
        if len(self._calls) > 10_000:
            self.forget()
        calls = self._calls[request.client.host if request.client else "unknown"]
        while calls and calls[0] < now - 60:
            calls.popleft()
        if len(calls) >= self.per_minute:
            raise RuleError("SLOW_DOWN", "Too many requests. Try again in a minute.", 429)
        calls.append(now)

    def forget(self) -> None:
        self._calls.clear()
