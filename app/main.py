"""One web server for everything: the REST API under /api and the MCP server at /mcp."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app import db
from app.api import account_routes, ordering_routes
from app.core.errors import RuleError
from app.mcp_server.server import mcp
from app.seed import prepare_database

mcp_app = mcp.http_app(
    path="/mcp",
    # All state is in the database, so any request can follow a restart.
    stateless_http=True,
    # Plain JSON replies. Our tools answer at once, and some proxies hold back event streams.
    json_response=True,
    # This guard is for unprotected servers on localhost. Here every call needs a bearer token,
    # and behind a hosting proxy the guard would reject the public hostname.
    host_origin_protection=False,
)


class ServeMcp:
    """Hands /mcp and /mcp/ to the MCP server directly.

    Mounting it the usual way answers one of the two with a redirect, and many HTTP clients drop
    the Authorization header when they follow one.

    It also fills in the Accept header. We always reply in JSON, so a simple script that forgets
    the header should not get a 406.
    """

    def __init__(self, app: ASGIApp, mcp_app: ASGIApp):
        self.app = app
        self.mcp_app = mcp_app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["path"] in ("/mcp", "/mcp/"):
            headers = [(k, v) for k, v in scope["headers"] if k != b"accept"]
            headers.append((b"accept", b"application/json, text/event-stream"))
            scope = {**scope, "path": "/mcp", "raw_path": b"/mcp", "headers": headers}
            await self.mcp_app(scope, receive, send)
        else:
            await self.app(scope, receive, send)


@asynccontextmanager
async def lifespan(_: FastAPI):
    await prepare_database()
    async with mcp_app.lifespan(mcp_app):
        yield
    await db.close()


app = FastAPI(title="Twiggy", version="1.0.0", lifespan=lifespan)
app.include_router(account_routes.router)
app.include_router(ordering_routes.router)

app.add_middleware(GZipMiddleware)
app.add_middleware(ServeMcp, mcp_app=mcp_app)
# Browser-based MCP clients call from other origins. That is safe here because we use bearer
# tokens and no cookies, so another site can't act as a logged-in user.
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"], max_age=3600
)


@app.exception_handler(RuleError)
async def show_refusal(_: Request, refusal: RuleError) -> JSONResponse:
    return JSONResponse(
        {"error": {"code": refusal.code, "message": refusal.message}}, refusal.http_status
    )


@app.api_route("/healthz", methods=["GET", "HEAD"], include_in_schema=False)
async def healthz() -> dict:
    """For uptime pings. It must not touch the database.

    A ping every ten minutes keeps the web host awake. If it woke the database too, it would use
    up Neon's free monthly compute hours before the review window ends.
    """
    return {"status": "ok"}
