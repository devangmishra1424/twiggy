"""The weather is an extra: it may help to choose, and nobody waits for it or fails without it."""

import asyncio
import json
from contextlib import asynccontextmanager
from datetime import timedelta
from types import SimpleNamespace

import httpx2
import pytest

from app import main
from app.config import Settings, get_settings
from app.core import catalog, clock, moods, places, weather
from app.core.wishes import read_wishes
from tests.scripted_model import call

HERE = "Bengaluru"
CITIES = len(places.AREAS)


def hour(sky="partlycloudy_day", degrees=26.4, feels=27.0) -> dict:
    air = {"air_temperature": degrees, "apparent_air_temperature": feels}
    return {"instant": {"details": air}, "next_1_hours": {"summary": {"symbol_code": sky}}}


def forecast(*hours: dict) -> dict:
    """By the hour, from this one on. After the last one it stays the same."""
    first = clock.now().replace(minute=0, second=0, microsecond=0)
    steps = [
        {
            "time": f"{first + timedelta(hours=n):%Y-%m-%dT%H:%M:%SZ}",
            "data": hours[min(n, len(hours) - 1)],
        }
        for n in range(60)
    ]
    return {"type": "Feature", "properties": {"meta": {}, "timeseries": steps}}


class Service:
    """Stands in for MET Norway."""

    def __init__(self):
        self.requests: list[httpx2.Request] = []
        self.reply = httpx2.Response(200, json=forecast(hour()))
        self.fails_after = 1000

    def says(self, *hours: dict) -> None:
        self.reply = httpx2.Response(200, json=forecast(*hours))

    def answer(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        if len(self.requests) > self.fails_after:
            return httpx2.Response(503)
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


@pytest.fixture
def service(monkeypatch):
    it, client = Service(), httpx2.AsyncClient
    transport = httpx2.MockTransport(it.answer)
    monkeypatch.setattr(httpx2, "AsyncClient", lambda **kw: client(transport=transport, **kw))
    monkeypatch.setattr(get_settings(), "app_url", "https://twiggy.example")
    monkeypatch.setattr(weather, "_forecasts", {})
    return it


async def look() -> weather.Reading | None:
    await weather.read_what_is_old()
    return weather.now_in(HERE)


async def test_one_request_for_each_city_and_nothing_about_anyone(service):
    assert weather.now_in(HERE) is None
    assert str(await look()) == "It's 26° in Bengaluru"
    assert [weather.now_in(city).city for city in places.AREAS] == [*places.AREAS]
    assert len(service.requests) == CITIES
    request = service.requests[0]
    assert dict(request.url.params) == {"lat": "12.97", "lon": "77.60"}
    assert request.headers["user-agent"] == "Twiggy/1.0 https://twiggy.example"
    assert "authorization" not in request.headers


@pytest.mark.parametrize(
    ("now", "kind", "says"),
    [
        (hour("lightrain", 21.4), "rain", "It's raining in Bengaluru, 21°"),
        (
            hour("heavyrainshowersandthunder_night", feels=40),
            "rain",
            "It's raining in Bengaluru, 26°",
        ),
        (hour("sleet", 2, -1), "rain", "It's raining in Bengaluru, 2°"),
        (hour("fog"), None, "It's 26° in Bengaluru"),
        (hour(degrees=33, feels=34), "heat", "It's 33° in Bengaluru"),
        (hour(degrees=33, feels=33.9), None, "It's 33° in Bengaluru"),
        (hour(degrees=21.2, feels=20), "cold", "It's 21° in Bengaluru"),
        (hour(degrees=21.2, feels=20.1), None, "It's 21° in Bengaluru"),
        (hour("snow", -0.4, -3), "cold", "It's 0° in Bengaluru"),
    ],
)
async def test_what_kind_of_weather_it_is(service, now, kind, says):
    service.says(now)
    outside = await look()
    assert (outside.kind, str(outside)) == (kind, says)


async def test_it_can_do_without_the_newest_fields(service):
    """How it feels was added in August, and further ahead there are only steps of six hours."""
    now = hour(degrees=36)
    del now["instant"]["details"]["apparent_air_temperature"]
    now["next_6_hours"] = now.pop("next_1_hours")
    service.says(now)
    assert (await look()).kind == "heat"


async def test_it_tells_the_hour_that_it_is_now(service, move_clock):
    service.says(hour(), hour(degrees=25), hour("rain", 22))
    assert str(await look()) == "It's 26° in Bengaluru"
    move_clock(hours=1)
    assert str(await look()) == "It's 25° in Bengaluru"
    move_clock(hours=1)
    assert str(await look()) == "It's raining in Bengaluru, 22°"
    assert len(service.requests) == CITIES  # all from one answer


async def test_one_answer_lasts_for_three_hours(service, move_clock):
    """That is what MET Norway asks for, for places outside the Nordic countries."""
    await look()
    move_clock(hours=2, minutes=59)
    await look()
    assert len(service.requests) == CITIES
    move_clock(minutes=2)
    service.says(hour(degrees=30))
    assert (await look()).degrees == 30 and len(service.requests) == 2 * CITIES


BROKEN = [
    httpx2.ConnectTimeout("too slow"),
    httpx2.Response(403),
    httpx2.Response(503, json=forecast(hour())),
    httpx2.Response(200, text="<html>"),
    httpx2.Response(200, json=[]),
    httpx2.Response(200, json={"properties": {"timeseries": []}}),
    httpx2.Response(200, json={"properties": {"timeseries": [{"time": "now", "data": hour()}]}}),
    httpx2.Response(200, json={"properties": {"timeseries": [{"time": "2026-12-24", "data": {}}]}}),
    httpx2.Response(200, json=forecast({"instant": None})),
    httpx2.Response(200, json=forecast(hour(degrees=None))),
    httpx2.Response(200, text=json.dumps(forecast(hour(degrees=float("inf"))))),
]


@pytest.mark.parametrize("reply", BROKEN)
async def test_nothing_fails_without_it(service, reply):
    service.reply = reply
    assert await look() is None
    assert len(service.requests) == 1  # a service in trouble is left alone for a while
    service.says(hour())
    assert (await look()).degrees == 26


async def test_only_a_missing_city_is_asked_for_again(service):
    service.fails_after = 2
    await look()
    assert [bool(weather.now_in(city)) for city in places.AREAS] == [True, True, *[False] * 4]
    service.fails_after = 1000
    await look()
    assert all(weather.now_in(city) for city in places.AREAS)
    assert len(service.requests) == 3 + 4


async def test_the_servers_log_says_why_there_is_none(base_url, service, caplog):
    service.reply = httpx2.Response(429)
    assert await look() is None
    assert "No weather: HTTPStatusError" in caplog.text and "429" in caplog.text


async def test_a_forecast_lasts_for_a_day(service, move_clock):
    service.says(*[hour(degrees=n) for n in range(40)])
    assert (await look()).degrees == 0
    service.reply = httpx2.Response(503)
    move_clock(hours=23, minutes=50)
    assert (await look()).degrees in (23, 24)
    move_clock(minutes=20)
    assert await look() is None


async def test_it_is_read_as_long_as_the_server_runs(service, move_clock, monkeypatch):
    class Stopped(Exception):
        pass

    naps = []

    async def sleep(seconds: float) -> None:
        naps.append(seconds)
        move_clock(seconds=seconds)
        if len(naps) == 19:  # a little more than three hours
            raise Stopped

    monkeypatch.setattr(weather, "asyncio", SimpleNamespace(sleep=sleep))
    with pytest.raises(Stopped):
        await weather.keep_reading()
    assert len(service.requests) == 2 * CITIES


async def test_the_server_starts_and_ends_it(monkeypatch):
    seen = []

    @asynccontextmanager
    async def nothing(*_):
        yield

    async def reading() -> None:
        seen.append("starts")
        try:
            await asyncio.Event().wait()
        finally:
            seen.append("ends")

    async def done() -> None: ...

    monkeypatch.setattr(main, "mcp_app", SimpleNamespace(lifespan=nothing))
    monkeypatch.setattr(main, "prepare_database", done)
    monkeypatch.setattr(main, "db", SimpleNamespace(close=done))
    monkeypatch.setattr(weather, "keep_reading", reading)
    async with main.lifespan(main.app):
        await asyncio.sleep(0)
        assert seen == ["starts"]
    await asyncio.sleep(0)
    assert seen == ["starts", "ends"]


async def test_without_an_address_there_is_no_weather(service, monkeypatch):
    monkeypatch.setattr(get_settings(), "app_url", "")
    await weather.keep_reading()
    assert not service.requests


def test_render_names_the_address_by_itself(monkeypatch):
    monkeypatch.delenv("APP_URL", raising=False)
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://twiggy.onrender.example")
    assert Settings(_env_file=None).app_url == "https://twiggy.onrender.example"
    monkeypatch.setenv("APP_URL", "https://twiggy.example")
    assert Settings(_env_file=None).app_url == "https://twiggy.example"


# --- What it does to a search ---


async def names(run, user, query: str) -> tuple[list[str], str | None, str | None]:
    found = await run(catalog.matching_dishes, user, query)
    by_id = {d.dish_id: d.name for d in (await run(catalog.catalogue, user)).dishes}
    return sorted({by_id[i] for i in found.dish_ids}), found.understood_as, found.note


async def test_a_search_for_the_weather(new_user, run, outside):
    user = await new_user(diet="veg")
    dosas = ["Paneer Butter Dosa", "Paneer Masala Dosa", "Peanut Podi Dosa", "Plain Dosa"]
    dishes, read_as, note = await names(run, user, "something hot and crispy for the rain")
    assert (dishes, read_as, note) == (dosas, "crispy, good in the rain", None)
    outside("rain")
    dishes, read_as, note = await names(run, user, "what's good in this weather?")
    assert (dishes, read_as) == (dosas, "good in the rain")
    assert note == "It's raining in Bengaluru, 21°, says MET Norway."


async def test_without_such_weather_everything_stays(new_user, run, outside, monkeypatch):
    user = await new_user()
    every, _, _ = await names(run, user, "")
    dishes, read_as, note = await names(run, user, "something for this weather")
    assert dishes == every and read_as is None
    assert note.startswith("The weather in Bengaluru is not known right now.")
    outside(None, 26)
    dishes, _, note = await names(run, user, "something for this weather")
    assert dishes == every
    assert note.startswith("It's 26° in Bengaluru, says MET Norway. That goes with any food.")


async def test_what_they_name_counts_more(new_user, run):
    user = await new_user()
    dishes, read_as, _ = await names(run, user, "it's raining and I want an upma")
    assert dishes == ["Rava Upma"] and read_as == "upma"
    dishes, read_as, note = await names(run, user, "a crispy upma")
    assert dishes == ["Rava Upma"] and read_as == "upma" and "'crispy'" in note
    # Each word is about one of the two, and nobody can tell which.
    dishes, _, _ = await names(run, user, "a crispy plain dosa and a soft upma")
    assert dishes == ["Plain Dosa", "Rava Upma"]
    dishes, read_as, _ = await names(run, user, "something soft and crispy")
    assert dishes == ["Rava Upma"] and read_as == "soft"


async def test_the_weather_moves_a_dish_up_and_is_a_reason(new_user, run, outside):
    user = await new_user(city="Chennai")

    async def first() -> tuple[str, list[str]]:
        dish = (await run(catalog.catalogue, user)).dishes[0]
        return dish.name, dish.why

    assert (await first())[0] != "Lemon Rice (Special)"
    outside("heat", 38)
    name, why = await first()
    assert name == "Lemon Rice (Special)" and "Good in this heat" in why
    # Their own words count more than the sky.
    found = await run(catalog.search, user, query="it's raining, something nice")
    dish = found.restaurants[0].matching_dishes[0]
    assert "Vada" in dish.name and "Good in the rain" in dish.why


async def test_the_menu_of_a_restaurant_too(new_user, run, outside):
    outside("heat", 38)
    user = await new_user(city="Chennai")
    menu = await run(catalog.menu, user, "R906", query="something for this weather")
    assert [dish.name for dish in menu.dishes] == ["Lemon Rice (Special)"]
    assert menu.note == "It's 38° in Chennai, says MET Norway."


# --- In the chat ---


async def test_genie_tells_the_weather(chat, outside):
    me = await chat()
    outside("rain")
    it_rains = "It's raining in Bengaluru, 21°, says MET Norway."
    answer = await me.say("what's the weather like?")
    assert answer.text.startswith(it_rains) and answer.tools == []
    await me.say("plain dosa")
    answer = await me.say("is it raining?")  # and the order still waits for a yes
    assert answer.text.startswith(it_rains) and answer.text.endswith("Shall I place this order?")
    assert (await me.say("yes")).last("order")


@pytest.mark.parametrize(
    "said",
    [
        "what should I eat in this weather?",
        "something for this weather",
        "aaj ke mausam ke liye kuch",
    ],
)
async def test_genie_finds_food_for_this_weather(chat, outside, said):
    me = await chat(diet="veg")
    outside("rain")
    answer = await me.say(said)
    assert answer.text.count("It's raining in Bengaluru") == 1
    assert all("Dosa" in dish["name"] for dish in answer.last("dishes")["dishes"]), answer.text
    outside(None, 26)
    assert "It's 26° in Bengaluru" in (await (await chat()).say(said)).text
    answer = await (await chat()).say(f"what's the weather like? {said}")
    assert answer.text.count("It's 26° in Bengaluru") == 1


async def test_genie_does_not_make_up_the_weather(chat, model):
    me = await chat()
    answer = await me.say("what should I eat in this weather?")
    assert answer.text.startswith("I can't see the weather in Bengaluru right now.")
    assert answer.last("dishes")["dishes"]


async def test_a_model_knows_the_weather_when_we_do(chat, model, outside):
    me = await chat()
    a_search = call("search_restaurants", query="dosa")
    model.will(a_search, "The Plain Dosa is the best one.")
    await me.say("a dosa for my zorblax")
    assert "°" not in model.saw()
    outside("cold", 9)
    model.will(a_search, "The Plain Dosa is the best one.")
    await me.say("something else for my zorblax")
    assert "It's 9° in Bengaluru." in model.saw()


# --- The words ---


@pytest.mark.parametrize(
    ("text", "wishes"),
    [
        ("it's raining", {"weather": "rain"}),
        ("rainy evening, what should I eat", {"weather": "rain"}),
        ("it's not raining", {}),
        ("it's so hot today", {"weather": "heat"}),
        ("a hot day", {"weather": "heat"}),
        ("bahut garmi hai", {"weather": "heat"}),
        ("it's so hot, give me something light", {"weather": "heat", "dishes": ["light"]}),
        ("it's freezing", {"weather": "cold"}),
        ("it's cold outside, something warm", {"weather": "cold", "like": ["warm"]}),
        ("bahut thand hai, kuch garam", {"weather": "cold", "like": ["garam"]}),
        ("something for this weather", {"weather": "now"}),
        ("in this rainy weather", {"weather": "rain"}),
        ("it's raining, what suits this weather?", {"weather": "rain"}),
        ("it's raining and so cold", {"weather": "rain"}),
        # How food is served, and not how spicy it is.
        ("something hot and crispy", {"like": ["crispy"]}),
        ("it's raining, something hot", {"weather": "rain"}),
        (
            "no peanuts, something hot and crispy for the rain",
            {"weather": "rain", "like": ["crispy"], "avoid_allergens": ["peanut"]},
        ),
        ("it's cold today, something hot and spicy", {"weather": "cold", "min_spice_level": 3}),
        ("something cold", {"like": ["cooling"]}),
        ("a steaming hot dosa", {"dishes": ["dosa"]}),
        # Everything else that is hot is spicy, and nothing else here is about the weather.
        ("something hot", {"min_spice_level": 3}),
        ("it's too hot", {"min_spice_level": 3}),
        ("a hot evening snack", {"dishes": ["snack"], "min_spice_level": 3}),
        ("I can't take the heat", {"max_spice_level": 1}),
        ("I have a cold", {}),
        ("chilly paneer", {"dishes": ["chilli paneer"]}),
        ("my train is late", {}),
    ],
)
def test_words_for_the_weather(text, wishes):
    vocabulary = {"dosa", "light", "snack", "chilli", "paneer"}
    found = read_wishes(text, vocabulary).model_dump(exclude_defaults=True)
    found.pop("corrected", None)
    assert found == wishes


def test_every_word_and_every_weather_has_dishes():
    assert set(moods.WORDS.values()) == moods._LIKE.keys()
    assert moods._GOOD_IN.keys() == moods.WHY.keys()
    assert moods.is_like("Medu Vada (Large)", "crunchy") and not moods.is_like(
        "Rava Upma", "crispy"
    )
    assert moods.is_like("Chole Bhature", "heavy") and not moods.is_like("Jeera Rice", "filling")
