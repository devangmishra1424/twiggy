"""Serves the web app, which `npm run build` puts into web/dist.

Its pages, such as /orders, exist only in the browser. So every address that could be one of them
gets the same file, and that shows the right thing.
"""

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse

from app.config import ROOT

BUILT = ROOT / "web" / "dist"
# Spelled out, because Windows can have other ideas, and a browser runs no script of another type.
_TYPES = {
    ".css": "text/css",
    ".html": "text/html",
    ".ico": "image/x-icon",
    ".js": "text/javascript",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".webmanifest": "application/manifest+json",
    ".webp": "image/webp",
    ".woff2": "font/woff2",
}
_PAGE = {
    "Cache-Control": "no-cache",  # it names the files of the newest version
    # The login token is in the browser's storage, so no other script may run on our pages.
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; object-src 'none'; "
    "base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
    "Referrer-Policy": "same-origin",
}
_FOREVER = {"Cache-Control": "public, max-age=31536000, immutable"}  # the name has a checksum
_ONE_DAY = {"Cache-Control": "public, max-age=86400"}
_EVERY_METHOD = ["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]


def serve(app: FastAPI) -> None:
    app.add_api_route("/api/{path:path}", _nothing, methods=_EVERY_METHOD, include_in_schema=False)
    app.add_api_route("/{path:path}", _file, methods=["GET", "HEAD"], include_in_schema=False)


async def _nothing(path: str) -> None:
    raise HTTPException(404, "There is nothing at this address. See /docs for all of them.")


async def _file(request: Request, path: str) -> FileResponse:
    file = (BUILT / path).resolve()
    is_file = file.is_relative_to(BUILT) and file.is_file()
    if not is_file:
        first = path.partition("/")[0]
        if first == "assets":  # from a page of an older version
            raise HTTPException(404, "This file is gone. Reload the page.")
        # Such as /robots.txt, or /.well-known, where MCP clients look for a way to log in.
        if first == "mcp" or "." in first:
            await _nothing(path)
        file = BUILT / "index.html"
        if not file.is_file():
            raise HTTPException(404, "The web app is not built yet. See the README, or try /docs.")
    headers = _FOREVER if path.startswith("assets/") else _ONE_DAY if is_file else _PAGE
    headers = headers | {"X-Content-Type-Options": "nosniff"}
    media_type = _TYPES.get(file.suffix)
    # The build has compressed them already. The free host's small CPU would need a while.
    accepted = request.headers.get("accept-encoding", "")
    for encoding, ending in (("br", ".br"), ("gzip", ".gz")):
        packed = file.with_name(file.name + ending)
        if encoding in accepted and packed.is_file():
            packing = {"Content-Encoding": encoding, "Vary": "Accept-Encoding"}
            return FileResponse(packed, headers=headers | packing, media_type=media_type)
    return FileResponse(file, headers=headers, media_type=media_type)
