"""REST: accounts, the grader's token endpoint, and privacy between users."""

import secrets

import httpx
import pytest
from sqlalchemy import event

from app import db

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


@pytest.mark.parametrize("email", [EMAIL, "nobody@example.com"], ids=["known", "unknown"])
async def test_wrong_login_gives_nothing_away(http, asha, email):
    reply = await http.post("/api/auth/login", json={"email": email, "password": "wrong"})
    assert reply.status_code == 401
    assert reply.json()["error"]["message"] == "Wrong email or password."


async def test_profile_update_changes_only_what_is_sent(http, asha):
    headers = bearer(asha["token"])
    before = (await http.get("/api/me", headers=headers)).json()
    after = (await http.patch("/api/me", json={"city": "Mumbai"}, headers=headers)).json()
    assert after["city"] == "Mumbai" and after["lat"] != before["lat"]
    assert after["diet"] == "veg" and after["allergens"] == ["peanut"]
    back = {"city": "Bengaluru", "budget": None}
    after = (await http.patch("/api/me", json=back, headers=headers)).json()
    assert after["budget"] is None and after["lat"] == before["lat"]


@pytest.mark.parametrize("diet", ["veg", "jain", "eggetarian", "nonveg"])
async def test_eval_token_matches_the_brief(http, diet):
    profile = {"diet": diet, "allergens": ["dairy", "tree_nut"], "city": "Mumbai", "budget": 500}
    reply = await http.post("/api/eval/token", json=profile)
    assert reply.status_code == 200
    assert list(reply.json()) == ["token"]
    me = (await http.get("/api/me", headers=bearer(reply.json()["token"]))).json()
    assert {k: me[k] for k in profile} == profile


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

    found = await http.get("/api/restaurants", params={"q": "dosa", "veg": True}, headers=headers)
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


@pytest.mark.parametrize("headers", [{}, bearer("twg_made_up")])
async def test_everything_needs_a_token(http, headers):
    for path in ("/api/me", "/api/cart", "/api/restaurants", "/api/orders"):
        assert (await http.get(path, headers=headers)).status_code == 401


async def test_health_check_does_not_wake_the_database(http):
    statements = []
    listener = event.listens_for(db.engine().sync_engine, "before_cursor_execute")
    listener(lambda *args: statements.append(args[2]))
    for method in ("GET", "HEAD"):  # uptime monitors often send HEAD
        assert (await http.request(method, "/healthz")).status_code == 200
    assert statements == []
