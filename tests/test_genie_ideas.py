"""What Genie suggests to someone who has not said anything yet."""

from datetime import UTC, datetime, timedelta

import pytest

from app.core import clock, recommend
from app.genie import ideas


async def ideas_of(me) -> list[str]:
    return await me.get("/api/chat/ideas")


@pytest.fixture(autouse=True)
def dinner(monkeypatch):
    monkeypatch.setattr(recommend, "meal_now", lambda: "dinner")


async def test_ideas_for_this_person_and_this_hour(chat, monkeypatch):
    me = await chat(budget=250)
    assert await ideas_of(me) == [
        "A light dinner that comes fast",
        "Something spicy under ₹250",
        "Plan a dinner for four",
        "Surprise me",
    ]
    monkeypatch.setattr(recommend, "meal_now", lambda: "breakfast")
    first, _, together, _ = await ideas_of(me)
    assert (first, together) == ("A light breakfast that comes fast", "Plan a breakfast for four")
    assert "Something spicy under ₹300" in await ideas_of(await chat(budget=2000))
    assert "Something spicy under ₹300" in await ideas_of(await chat())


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


async def test_only_ideas_that_suit_them(chat):
    # Every dish with some spice has peanut, dairy or meat in it.
    veg = await chat(diet="veg", allergens=["peanut", "dairy", "soy"])
    assert not [idea for idea in await ideas_of(veg) if "spicy" in idea]
    assert "Something spicy under ₹100" not in await ideas_of(await chat(budget=100))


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
