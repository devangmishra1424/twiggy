"""One web server for everything: the REST API under /api and the MCP server at /mcp."""

import asyncio
import logging
from contextlib import asynccontextmanager
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app import db, web
from app.api import account_routes, chat_routes, ordering_routes, together_routes
from app.core import weather
from app.core.errors import RuleError, explain_bad_input
from app.core.wording import for_person
from app.genie import ears
from app.mcp_server.server import mcp_app
from app.seed import prepare_database

# Without this, only warnings get into the log. Our own messages also say which models Genie has,
# and why there is no weather.
logging.basicConfig(format="%(levelname)s:     %(message)s")
logging.getLogger("app").setLevel(logging.INFO)


class ServeMcp:
    """Hands /mcp and /mcp/ to the MCP server directly.

    Mounting it the usual way answers one of the two with a redirect, and many HTTP clients drop
    the Authorization header when they follow one.

    It also fills in the two content headers. This endpoint only takes and gives JSON, so a quick
    script or curl command that forgets them should not be turned away.
    """

    def __init__(self, app: ASGIApp, mcp_app: ASGIApp):
        self.app = app
        self.mcp_app = mcp_app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["path"] in ("/mcp", "/mcp/"):
            headers = [h for h in scope["headers"] if h[0] not in (b"accept", b"content-type")]
            headers.append((b"accept", b"application/json, text/event-stream"))
            headers.append((b"content-type", b"application/json"))
            scope = {**scope, "path": "/mcp", "raw_path": b"/mcp", "headers": headers}
            await self.mcp_app(scope, receive, send)
        else:
            await self.app(scope, receive, send)


class LimitBody:
    """Refuses a huge request before it fills the server's 512 MB of memory.

    The MCP library has its own limit and checks the token first.
    """

    MAX_BYTES = 64 * 1024
    MAX_BYTES_OF = {"/api/chat/speech": ears.MOST_BYTES}

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        size, most = 0, self.MAX_BYTES_OF.get(scope.get("path"), self.MAX_BYTES)

        async def counted() -> Message:
            nonlocal size
            message = await receive()
            size += len(message.get("body", b""))
            if size > most:
                raise HTTPException(413, "This request is too large.")
            return message

        await self.app(scope, counted, send)


@asynccontextmanager
async def lifespan(_: FastAPI):
    await prepare_database()
    outside = asyncio.create_task(weather.keep_reading())
    async with mcp_app.lifespan(mcp_app):
        yield
    outside.cancel()
    await db.close()


app = FastAPI(title="Twiggy", version="1.0.0", lifespan=lifespan)
app.include_router(account_routes.router)
app.include_router(ordering_routes.router)
app.include_router(together_routes.router)
app.include_router(chat_routes.router)

app.add_middleware(LimitBody)
app.add_middleware(GZipMiddleware)
app.add_middleware(ServeMcp, mcp_app=mcp_app)
# Browser-based MCP clients call from other origins. That is safe here because we use bearer
# tokens and no cookies, so another site can't act as a logged-in user.
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"], max_age=3600
)


def _error(code: str, message: str, status: int, **details: str) -> JSONResponse:
    """Every error from the REST API has this shape."""
    return JSONResponse({"error": {"code": code, "message": message, **details}}, status)


@app.exception_handler(RuleError)
async def show_refusal(_: Request, refusal: RuleError) -> JSONResponse:
    message = for_person(refusal.message) or refusal.message  # the web app shows it as it is
    return _error(refusal.code, message, refusal.http_status, **refusal.details)


@app.exception_handler(RequestValidationError)
async def show_bad_input(_: Request, error: RequestValidationError) -> JSONResponse:
    # The first part of each location only says "body" or "query".
    problems = [{**p, "loc": p["loc"][1:]} for p in error.errors()]
    return _error("BAD_INPUT", explain_bad_input(problems), 422)


@app.exception_handler(UnicodeEncodeError)
async def show_bad_text(_: Request, __: UnicodeEncodeError) -> JSONResponse:
    """JSON can hold half a character ("\\ud800"), which can't be hashed, stored or sent."""
    return _error("BAD_INPUT", "This contains broken characters.", 422)


@app.exception_handler(HTTPException)
async def show_http_error(_: Request, error: HTTPException) -> JSONResponse:
    return _error(HTTPStatus(error.status_code).name, error.detail, error.status_code)


@app.api_route("/healthz", methods=["GET", "HEAD"], include_in_schema=False)
async def healthz() -> dict:
    """For uptime pings. It must not touch the database.

    A ping every ten minutes keeps the web host awake. If it woke the database too, it would use
    up Neon's free monthly compute hours before the review window ends.
    """
    return {"status": "ok"}


web.serve(app)  # last, because it answers every other address
