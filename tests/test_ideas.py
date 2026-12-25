"""What the search box and Genie suggest to someone who has not said anything yet."""

from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import pytest

from app.core import clock, ideas, recommend


async def ideas_of(me) -> list[str]:
    return (await me.get("/api/ideas"))["messages"]


@pytest.fixture(autouse=True)
def dinner(monkeypatch):
    monkeypatch.setattr(recommend, "meal_now", lambda: "dinner")


async def test_ideas_for_this_person_and_this_hour(chat, monkeypatch):
    me = await chat(budget=250)
    assert await ideas_of(me) == [
        "A light dinner",
        "Spicy under ₹250",
        "Plan a dinner for four",
        "Surprise me",
    ]
    monkeypatch.setattr(recommend, "meal_now", lambda: "breakfast")
    first, _, together, _ = await ideas_of(me)
    assert (first, together) == ("A light breakfast", "Plan a breakfast for four")
    assert "Spicy under ₹300" in await ideas_of(await chat(budget=2000))
    assert "Spicy under ₹300" in await ideas_of(await chat())


async def test_each_idea_leads_to_food(chat):
    for profile in ({}, {"diet": "jain"}, {"allergens": ["soy", "dairy"]}, {"budget": 110}):
        suggested = await ideas_of(await chat(**profile))
        assert suggested[-1] == "Surprise me"
        for idea in suggested:
            answer = await (await chat(**profile)).say(idea)
            dishes, meals = answer.last("dishes"), answer.last("meals")
            fits = dishes["exact"] if dishes else meals and not meals["note"]
            assert fits, f"{idea} for {profile}"
            assert bool(meals) == idea.startswith("Plan"), idea


async def test_each_search_finds_something(chat, outside):
    for profile in ({}, {"diet": "jain"}, {"allergens": ["soy", "dairy"]}, {"city": "Mumbai"}):
        for kind in (None, "rain", "heat", "cold"):
            outside(kind)
            me = await chat(**profile)
            now = await me.get("/api/ideas")
            assert len(now["searches"]) <= 4, now
            first = now["searches"][0]
            if kind and kind in first:
                q = urlencode({"q": first})
                read_as = (await me.get(f"/api/dishes?{q}"))["understood_as"]
                assert f"good in the {kind}" in read_as, (profile, now)
            for idea in now["searches"]:
                found = await me.get("/api/dishes?" + urlencode({"q": idea}))
                assert found["dish_ids"] and "don't say" not in (found["note"] or ""), idea


async def test_ideas_for_the_weather(chat, outside, monkeypatch):
    me = await chat()
    assert (await me.get("/api/ideas"))["weather"] is None
    outside("rain")
    now = await me.get("/api/ideas")
    assert now["weather"] == {"kind": "rain", "says": "It's raining in Bengaluru, 21°"}
    for_the_rain = "Hot and crispy for the rain"
    assert now["searches"][:3] == [for_the_rain, "A light dinner", "Spicy under ₹300"]
    assert now["messages"][0] == for_the_rain and not any("Spicy" in m for m in now["messages"])
    answer = await me.say(for_the_rain)
    assert "Dosa" in next(iter(answer.cart)) and "good in the rain" in answer.text

    outside("cold", 9)
    nothing_warm = await me.get("/api/ideas")  # the only dal here is from a closed restaurant
    assert nothing_warm["weather"] == {"kind": "cold", "says": "It's 9° in Bengaluru"}
    assert nothing_warm["searches"][0] == "A light dinner"
    in_mumbai = await (await chat(city="Mumbai")).get("/api/ideas")
    assert in_mumbai["weather"] == {"kind": "cold", "says": "It's 9° in Mumbai"}
    assert in_mumbai["searches"][0] == "Something warm for this cold"

    outside(None, 26)  # a mild day has ideas too, if there is such food
    now = await me.get("/api/ideas")
    assert now["weather"] == {"kind": None, "says": "It's 26° in Bengaluru"}
    assert now["searches"][0] == "A light dinner"  # there is no street food here
    monkeypatch.setitem(ideas._FOR_THE_WEATHER, None, ["South Indian for this weather"])
    now = await me.get("/api/ideas")
    assert now["searches"][0] == now["messages"][0] == "South Indian for this weather"
    answer = await me.say("South Indian for this weather")
    assert answer.text.startswith("It's 26° in Bengaluru, says MET Norway.")
    assert answer.last("dishes") or answer.cart


async def test_only_ideas_that_suit_them(chat):
    # Every dish with some spice has peanut, dairy or meat in it.
    veg = await chat(diet="veg", allergens=["peanut", "dairy", "soy"])
    assert not [idea for idea in await ideas_of(veg) if "Spicy" in idea]
    assert not [idea for idea in await ideas_of(await chat(budget=100)) if "Spicy" in idea]


async def test_their_usual_comes_first(chat):
    me = await chat()
    order_id = await me.order({"D9001": 2})
    assert (await ideas_of(me))[0] == "My usual"
    assert (await me.say("My usual")).cart == {"Rava Upma": 1}
    await me.post(f"/api/orders/{order_id}/cancel", {})
    assert "My usual" not in await ideas_of(me)


def test_there_is_an_idea_for_every_hour(monkeypatch):
    monkeypatch.undo()
    midnight = datetime(2026, 12, 23, tzinfo=UTC)
    meals = set()
    for hour in range(24):
        monkeypatch.setattr(clock, "now", lambda now=midnight + timedelta(hours=hour): now)
        meals.add(recommend.meal_now())
    assert meals == ideas._FOR_THE_HOUR.keys()
