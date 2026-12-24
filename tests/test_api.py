"""REST: accounts, the grader's token endpoint, and privacy between users."""

import asyncio
import json
import secrets

import httpx
import pytest
from sqlalchemy import event

from app import db
from app.config import get_settings
from app.core import accounts, guests
from app.core.views import OrderStatus

# A new address each run, because a Postgres test database outlives the run.
EMAIL = f"asha-{secrets.token_hex(4)}@example.com"
ASHA = {
    "email": EMAIL.upper(),
    "password": "correct horse",
    "name": "Asha",
    "city": "Bangalore",
    "address": "4 MG Road",
    "diet": "veg",
    "allergens": ["peanut"],
    "budget": 500,
}


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="session")
async def asha(base_url):
    async with httpx.AsyncClient(base_url=base_url) as client:
        reply = await client.post("/api/auth/signup", json=ASHA)
    assert reply.status_code == 201, reply.text
    return reply.json()


async def test_sign_up_log_in_and_log_out(http, asha):
    assert asha["user"]["email"] == EMAIL
    assert asha["user"]["city"] == "Bengaluru"
    assert "password" not in str(asha)

    again = await http.post("/api/auth/signup", json=ASHA)
    assert again.json()["error"]["code"] == "EMAIL_TAKEN"

    good = {"email": EMAIL, "password": "correct horse"}
    token = (await http.post("/api/auth/login", json=good)).json()["token"]
    assert (await http.get("/api/me", headers=bearer(token))).json()["name"] == "Asha"
    assert (await http.post("/api/auth/logout", headers=bearer(token))).status_code == 204
    assert (await http.get("/api/me", headers=bearer(token))).status_code == 401
    # Logging out of one device leaves the others alone.
    assert (await http.get("/api/me", headers=bearer(asha["token"]))).status_code == 200


async def test_a_guest_needs_no_form(http):
    people = (await http.get("/api/meta")).json()["people"]
    assert [p["key"] for p in people] == ["asha", "meera", "zoya"]  # Rohan lives elsewhere
    assert "password" not in str(people)
    one, two = [
        (await http.post("/api/auth/guest", json={"like": "asha"})).json() for _ in range(2)
    ]
    assert one["user"] == two["user"]
    assert one["user"]["diet"] == "veg" and one["user"]["allergens"] == ["peanut"]
    assert one["user"]["area"] == "Indiranagar" and one["user"]["email"] is None
    # Same profile, but each has a cart of their own.
    await http.post("/api/cart", json={"dish_id": "D9001"}, headers=bearer(one["token"]))
    cart = await http.get("/api/cart", headers=bearer(two["token"]))
    assert cart.json()["items"] == []
    # They come with what they had lately, as far as this small catalogue has it.
    before = await http.get("/api/orders", headers=bearer(one["token"]))
    assert [(o["status"], o["items"][0]["name"], o["total"]) for o in before.json()] == [
        ("DELIVERED", "Veg Hakka Noodles", 170)
    ]
    assert (await http.get("/api/orders", headers=bearer(two["token"]))).json() != before.json()
    nobody = await http.post("/api/auth/guest", json={"like": "rohan"})
    assert nobody.status_code == 404 and "asha, meera, zoya" in nobody.json()["error"]["message"]


async def test_a_shared_test_login_starts_with_its_own_profile(http):
    login = {"email": "asha@example.com", "password": "twiggy-demo"}
    first = (await http.post("/api/auth/login", json=login)).json()
    changed = {"diet": "nonveg", "allergens": [], "city": "Mumbai", "address": "1 Hill Road"}
    await http.patch("/api/me", json=changed, headers=bearer(first["token"]))
    second = (await http.post("/api/auth/login", json=login)).json()
    assert second["user"] == first["user"]
    assert first["user"]["diet"] == "veg" and first["user"]["city"] == "Bengaluru"
    before = await http.get("/api/orders", headers=bearer(second["token"]))
    assert before.json()[-1]["items"][0]["name"] == "Veg Hakka Noodles"
    await guests.create_test_logins()  # at the next start of the server
    assert (await http.post("/api/auth/login", json=login)).status_code == 200


async def test_tokens_stop_working(new_user, run, move_clock):
    user = await new_user()
    token = await run(accounts.issue_token, user, "eval", 7)
    assert (await run(accounts.user_for_token, token)).id == user.id
    move_clock(days=7)
    assert await run(accounts.user_for_token, token) is None


@pytest.mark.parametrize("email", [EMAIL, "nobody@example.com"], ids=["known", "unknown"])
async def test_wrong_login_gives_nothing_away(http, asha, email):
    reply = await http.post("/api/auth/login", json={"email": email, "password": "wrong"})
    assert reply.status_code == 401
    assert reply.json()["error"]["message"] == "Wrong email or password."


async def test_profile_update_changes_only_what_is_sent(http, asha):
    headers = bearer(asha["token"])
    before = (await http.get("/api/me", headers=headers)).json()

    async def change(**fields):
        return (await http.patch("/api/me", json=fields, headers=headers)).json()

    # An address in the old city can't stay when the city changes.
    assert (await change(city="Mumbai"))["error"]["code"] == "NEW_ADDRESS_NEEDED"
    after = await change(city="Mumbai", address="5 Hill Road")
    assert after["city"] == "Mumbai" and after["lat"] != before["lat"]
    assert after["diet"] == "veg" and after["allergens"] == ["peanut"]
    after = await change(city="Bengaluru", address="12 Lake View", budget=None)
    assert after["budget"] is None and after["lat"] == before["lat"]


async def test_an_area_gives_the_address_real_coordinates(http, asha):
    headers = bearer(asha["token"])
    areas = (await http.get("/api/meta")).json()["cities"]["Bengaluru"]
    assert "Indiranagar" in areas
    moved = await http.patch("/api/me", json={"area": "Indiranagar"}, headers=headers)
    assert (moved.json()["lat"], moved.json()["lng"]) == (12.9719, 77.6412)
    unknown = await http.patch("/api/me", json={"area": "Bandra West"}, headers=headers)
    assert unknown.json()["error"]["code"] == "UNKNOWN_AREA"


@pytest.mark.parametrize("diet", ["veg", "jain", "eggetarian", "nonveg"])
async def test_eval_token_matches_the_brief(http, diet):
    profile = {"diet": diet, "allergens": ["dairy", "tree_nut"], "city": "Mumbai", "budget": 500}
    reply = await http.post("/api/eval/token", json=profile)
    assert reply.status_code == 200
    assert list(reply.json()) == ["token"]
    me = (await http.get("/api/me", headers=bearer(reply.json()["token"]))).json()
    assert {k: me[k] for k in profile} == profile


@pytest.mark.parametrize(
    ("sent", "stored"),
    [
        ({"diet": "Vegetarian", "city": "bangalore"}, {"diet": "veg", "city": "Bengaluru"}),
        ({"diet": "non-veg", "allergens": "Peanuts, milk"}, {"allergens": ["dairy", "peanut"]}),
        ({"allergens": ["Tree nuts"]}, {"allergens": ["tree_nut"]}),
        ({"allergens": ["nuts"]}, {"allergens": ["peanut", "tree_nut"]}),
        ({"allergens": None, "budget": None}, {"allergens": [], "budget": None}),
        ({"budget": "500"}, {"budget": 500}),
        ({"budget": 0}, {"budget": None}),
        ({"budget": 5_000_000}, {"budget": 5_000_000}),
        ({"diet": None, "allergens": ["None"], "city": ""}, {"diet": "nonveg", "allergens": []}),
        (None, {"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": None}),
        ({}, {"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": None}),
    ],
)
async def test_eval_token_understands_other_spellings(http, sent, stored):
    token = (await http.post("/api/eval/token", json=sent)).json()["token"]
    me = (await http.get("/api/me", headers=bearer(token))).json()
    assert {k: me[k] for k in stored} == stored


async def test_an_allergen_we_can_not_check_is_refused(http):
    reply = await http.post("/api/eval/token", json={"allergens": ["sesame"]})
    assert reply.status_code == 422 and "sesame" in reply.text


async def test_eval_token_gives_a_new_user_every_time(eval_token, http):
    first, second = await eval_token(), await eval_token()
    await http.post("/api/cart", json={"dish_id": "D9001"}, headers=bearer(first))
    assert (await http.get("/api/cart", headers=bearer(second))).json()["items"] == []


@pytest.mark.parametrize(
    "bad", [{"diet": "keto"}, {"allergens": ["sesame"]}, {"city": "Paris"}, {"budget": -5}]
)
async def test_eval_token_refuses_what_we_cannot_honour(http, bad):
    reply = await http.post("/api/eval/token", json={"diet": "veg", "city": "Mumbai", **bad})
    assert reply.status_code == 422


async def test_ordering_over_rest(http, eval_token):
    headers = bearer(await eval_token(diet="veg", allergens=["peanut"]))

    query = {"q": "dosa", "veg": True, "sort_by": "rating"}
    found = await http.get("/api/restaurants", params=query, headers=headers)
    assert found.json()["restaurants"][0]["restaurant_id"] == "R901"
    menu = await http.get("/api/restaurants/R901/menu", params={"max_spice": 0}, headers=headers)
    assert [d["dish_id"] for d in menu.json()["dishes"]] == ["D9001"]

    refused = await http.post("/api/cart", json={"dish_id": "D9003"}, headers=headers)
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "ALLERGEN_BLOCKED"

    await http.post("/api/cart", json={"dish_id": "D9001", "quantity": 2}, headers=headers)
    shown = (await http.post("/api/orders/preview", headers=headers)).json()
    body = {"confirmation_id": shown["confirmation_id"]}
    placed = (await http.post("/api/orders", json=body, headers=headers)).json()
    order_id = placed["order"]["order_id"]
    assert placed["order"]["total"] == 200

    assert (await http.get("/api/orders", headers=headers)).json()[0]["order_id"] == order_id
    cancelled = await http.post(f"/api/orders/{order_id}/cancel", headers=headers)
    assert cancelled.json()["status"] == "CANCELLED"

    stranger = bearer(await eval_token())
    assert (await http.get(f"/api/orders/{order_id}", headers=stranger)).status_code == 404


async def test_ordering_again_over_rest(http, eval_token):
    headers = bearer(await eval_token())

    async def send(path: str, body: dict) -> dict:
        return (await http.post(path, json=body, headers=headers)).json()

    for dish in ("D9001", "D9003"):
        await send("/api/cart", {"dish_id": dish})
    shown = await send("/api/orders/preview", {})
    placed = await send("/api/orders", {"confirmation_id": shown["confirmation_id"]})
    order = f"/api/orders/{placed['order_id']}"
    await send("/api/cart", {"dish_id": "D9021"})

    refused = (await send(f"{order}/change", {}))["error"]
    assert refused["code"] == "CART_NOT_EMPTY"
    assert refused["message"] == "Your cart already has food from Dosa Junction 2."
    await http.patch("/api/me", json={"allergens": ["peanut"]}, headers=headers)
    filled = await send(f"{order}/change", {"start_new_cart": True})
    assert [line["dish_id"] for line in filled["cart"]["items"]] == ["D9001"]
    # The web app shows these texts, so there is no id in them and no advice for an assistant.
    assert filled["left_out"] == [
        "Peanut Podi Dosa contains peanut, which is on your allergy list. It can't be ordered."
    ]
    assert (await http.get(order, headers=headers)).json()["status"] == "CANCELLED"
    # Pressed twice: the cart is right already.
    assert (await send(f"{order}/again", {}))["cart"] == filled["cart"]


async def test_the_search_box(http, eval_token):
    headers = bearer(await eval_token(allergens=["peanut"]))

    async def search(words: str) -> dict:
        return (await http.get("/api/dishes", params={"q": words}, headers=headers)).json()

    dosas = await search("dosa, cheapest first")
    assert dosas["dish_ids"] == ["D9021", "D9004", "D9006", "D9007", "D9005"]
    assert "dosa" in dosas["understood_as"] and dosas["closest"] == [] and dosas["note"] is None
    [blocked] = dosas["blocked_matches"]
    assert blocked["name"] == "Peanut Podi Dosa" and "peanut" in blocked["reason"]
    # The same dishes as in the search for assistants, and in the same order.
    found = await http.get("/api/restaurants", params={"q": "dosa"}, headers=headers)
    first = found.json()["restaurants"][0]["matching_dishes"][0]["dish_id"]
    assert (await search("dosa"))["dish_ids"][0] == first

    nothing = await search("dosa under 50")
    assert nothing["dish_ids"] == [] and nothing["closest"][0] == "D9021"
    assert nothing["note"] == "Dishes like this exist, but the cheapest costs ₹80."
    assert (await search("surprise me"))["note"] is None  # advice to assistants


async def test_notes_and_reasons_are_worded_for_people(http, eval_token):
    headers = bearer(await eval_token(allergens=["peanut"], budget=150))
    everything = (await http.get("/api/catalogue", headers=headers)).json()
    [dish] = [dish for dish in everything["dishes"] if dish["blocked"]]
    assert dish["blocked"] == "contains peanut, which is on your allergy list"
    found = await http.get("/api/dishes", params={"q": "dosa"}, headers=headers)
    assert found.json()["blocked_matches"][0]["reason"] == dish["blocked"]

    order = {"dish_id": "D9001", "quantity": 2}
    over = "This is ₹50 over your ₹150 budget."
    assert (await http.post("/api/cart", json=order, headers=headers)).json()["note"] == over
    assert (await http.get("/api/cart", headers=headers)).json()["note"] == over
    async with http.stream("GET", "/api/cart/live", headers=headers) as live:
        first = await anext(live.aiter_lines())
    assert json.loads(first.removeprefix("data: "))["cart"]["note"] == over


async def test_refusals_are_worded_for_people(http, eval_token):
    headers = bearer(await eval_token(allergens=["peanut"]))
    refused = await http.post("/api/cart", json={"dish_id": "D9003"}, headers=headers)
    assert refused.json()["error"]["message"] == (
        "Peanut Podi Dosa contains peanut, which is on your allergy list. It can't be ordered."
    )
    await http.post("/api/cart", json={"dish_id": "D9001"}, headers=headers)
    shown = (await http.post("/api/orders/preview", headers=headers)).json()
    body = {"confirmation_id": shown["confirmation_id"]}
    placed = (await http.post("/api/orders", json=body, headers=headers)).json()
    again = (await http.post("/api/orders", json=body, headers=headers)).json()["error"]
    assert again["code"] == "CONFIRMATION_USED" and again["order_id"] == placed["order_id"]


async def test_live_tracking(http, eval_token, monkeypatch):
    # At this speed the ten minute dish leaves the kitchen after 0.1 seconds.
    monkeypatch.setattr(get_settings(), "order_sim_speed", 6000)
    headers = bearer(await eval_token())
    await http.post("/api/cart", json={"dish_id": "D9001"}, headers=headers)
    shown = (await http.post("/api/orders/preview", headers=headers)).json()
    body = {"confirmation_id": shown["confirmation_id"]}
    order_id = (await http.post("/api/orders", json=body, headers=headers)).json()["order_id"]

    seen = []
    live = http.stream("GET", f"/api/orders/{order_id}/live", headers=headers)
    async with asyncio.timeout(10), live as reply:  # the stream has to end by itself
        assert reply.headers["content-type"].startswith("text/event-stream")
        assert "gzip" in reply.request.headers["accept-encoding"]
        assert "content-encoding" not in reply.headers  # compressing would hold events back
        async for line in reply.aiter_lines():
            if line.startswith("data: "):
                seen.append(json.loads(line.removeprefix("data: "))["status"])
    assert seen[-1] == "DELIVERED"
    assert seen == [s for s in OrderStatus if s in seen]  # in order, none twice

    stranger = bearer(await eval_token())
    assert (await http.get(f"/api/orders/{order_id}/live", headers=stranger)).status_code == 404


@pytest.mark.parametrize("headers", [{}, bearer("twg_made_up")])
async def test_everything_needs_a_token(http, headers):
    for path in ("/api/me", "/api/cart", "/api/restaurants", "/api/orders"):
        assert (await http.get(path, headers=headers)).status_code == 401


@pytest.mark.parametrize(
    "body",
    [
        b"{",
        b"[" * 5000 + b"]" * 5000,
        b'{"email": "a@example.com", "password": "\\ud800"}',
        b'{"email": "\\ud800", "password": "correct horse"}',
        b'{"email": 5, "password": "my secret"}',
    ],
    ids=["not json", "deep", "broken password", "broken email", "wrong type"],
)
async def test_odd_input_gets_a_plain_refusal(http, body):
    reply = await http.post("/api/auth/login", content=body)
    assert reply.status_code in (400, 422)
    assert set(reply.json()["error"]) == {"code", "message"}
    assert "secret" not in reply.text  # an error must not repeat what was sent


async def test_text_that_postgres_can_not_store(http, eval_token):
    headers = bearer(await eval_token())
    reply = await http.patch("/api/me", json={"name": "A\0B"}, headers=headers)
    assert reply.status_code in (200, 422)  # SQLite accepts it
    reply = await http.post("/api/cart", json={"dish_id": "D9001\0"}, headers=headers)
    assert reply.status_code in (404, 422)


async def test_huge_requests_are_refused_unread(http):
    async def endless():
        for _ in range(1000):
            yield b" " * 1024

    for body in (b" " * 100_000, endless()):
        reply = await http.post("/api/eval/token", content=body)
        assert reply.status_code == 413


async def test_a_database_that_does_not_answer(http, eval_token, monkeypatch):
    token = await eval_token()

    def broken():
        raise OSError("connection refused")

    monkeypatch.setattr(db, "engine", broken)
    reply = await http.get("/api/cart", headers=bearer(token))
    assert reply.status_code == 503 and reply.json()["error"]["code"] == "TRY_AGAIN"
    assert "refused" not in reply.text


async def test_health_check_does_not_wake_the_database(http):
    statements = []
    listener = event.listens_for(db.engine().sync_engine, "before_cursor_execute")
    listener(lambda *args: statements.append(args[2]))
    for method in ("GET", "HEAD"):  # uptime monitors often send HEAD
        assert (await http.request(method, "/healthz")).status_code == 200
    assert statements == []
