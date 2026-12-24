"""How the built web app is served."""

import pytest

from app import web


@pytest.fixture
def built(tmp_path, monkeypatch):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<title>Twiggy</title>")
    (dist / "assets" / "app-123.js").write_text("plain")
    (dist / "assets" / "app-123.js.br").write_bytes(b"packed")
    (dist / "icon.svg").write_text("<svg/>")
    (tmp_path / "secret.txt").write_text("secret")
    monkeypatch.setattr(web, "BUILT", dist)


async def test_every_page_is_the_same_file(http, built):
    for path in ("/", "/orders", "/restaurants/R001", "/orders/ORD-1"):
        reply = await http.get(path)
        assert reply.status_code == 200 and "Twiggy" in reply.text
        assert reply.headers["content-type"].startswith("text/html")
        assert reply.headers["cache-control"] == "no-cache"
        assert "default-src 'self'" in reply.headers["content-security-policy"]


async def test_scripts_are_kept_by_the_browser(http, built):
    plain = await http.get("/assets/app-123.js", headers={"Accept-Encoding": "identity"})
    assert plain.text == "plain" and "immutable" in plain.headers["cache-control"]
    assert plain.headers["content-type"].startswith("text/javascript")
    packed = await http.head("/assets/app-123.js", headers={"Accept-Encoding": "gzip, br"})
    assert packed.headers["content-encoding"] == "br"
    assert packed.headers["content-type"].startswith("text/javascript")
    # After a new version, an old page asks for files that are gone. HTML would confuse it.
    assert (await http.get("/assets/app-122.js")).status_code == 404
    assert (await http.get("/icon.svg")).headers["content-type"].startswith("image/svg")


async def test_nothing_else_is_served(http, built):
    for path in ("/../secret.txt", "/%2e%2e/secret.txt", "/..%2fsecret.txt"):
        assert "secret" not in (await http.get(path)).text
    for method in ("GET", "POST"):
        reply = await http.request(method, "/api/nothing")
        assert reply.status_code == 404 and reply.json()["error"]["code"] == "NOT_FOUND"


async def test_programs_get_no_page(http, built):
    """An MCP client that finds a web page where it looks for a log-in can't make sense of it."""
    for path in (
        "/.well-known/oauth-protected-resource",
        "/.well-known/oauth-protected-resource/mcp",
        "/.well-known/oauth-authorization-server",
        "/mcp/nothing",
        "/robots.txt",
        "/favicon.ico",
    ):
        reply = await http.get(path)
        assert reply.status_code == 404 and reply.json()["error"]["code"] == "NOT_FOUND", path


async def test_without_a_build(http, tmp_path, monkeypatch):
    monkeypatch.setattr(web, "BUILT", tmp_path)
    reply = await http.get("/")
    assert reply.status_code == 404 and "not built yet" in reply.json()["error"]["message"]
    assert (await http.get("/docs")).status_code == 200
