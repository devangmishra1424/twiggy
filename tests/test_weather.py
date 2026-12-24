"""The weather is an extra: it may help to choose, and nobody waits for it or fails without it."""

import json

import httpx2
import pytest

from app.config import get_settings
from app.core import catalog, moods, places, weather
from app.core.wishes import read_wishes
from tests.scripted_model import call

HERE = "Bengaluru"


def current(code=1, degrees=26.4, feels=27.0) -> dict:
    return {"weather_code": code, "temperature_2m": degrees, "apparent_temperature": feels}


class Service:
    """Stands in for Open-Meteo."""

    def __init__(self):
        self.requests: list[httpx2.Request] = []
        self.reply = httpx2.Response(200, json=self.everywhere())

    @staticmethod
    def everywhere(**now) -> list[dict]:
        return [{"latitude": 1.0, "current": current(**now)} for _ in places.AREAS]

    def answer(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


@pytest.fixture
def service(monkeypatch):
    it, client = Service(), httpx2.AsyncClient
    transport = httpx2.MockTransport(it.answer)
    monkeypatch.setattr(httpx2, "AsyncClient", lambda **kw: client(transport=transport, **kw))
    monkeypatch.setattr(get_settings(), "weather_url", "https://weather.example/now")
    for name, value in (("_readings", {}), ("_read_at", None), ("_next_try", None)):
        monkeypatch.setattr(weather, name, value)
    return it


async def look() -> weather.Reading | None:
    """What is known once the reading that this may start has ended."""
    weather.now_in(HERE)
    if weather._running:
        await weather._running
    return weather.now_in(HERE)


async def test_one_request_for_every_city_and_nothing_about_anyone(service):
    assert weather.now_in(HERE) is None  # nobody waits for it
    await weather._running
    assert str(weather.now_in(HERE)) == "It's 26° in Bengaluru"
    assert {city: weather.now_in(city).city for city in places.AREAS} == {
        c: c for c in places.AREAS
    }
    [request] = service.requests
    asked = dict(request.url.params)
    assert asked.keys() == {"latitude", "longitude", "current"}
    assert asked["latitude"].split(",")[0] == "12.97" and asked["latitude"].count(",") == 5
    assert "authorization" not in request.headers


@pytest.mark.parametrize(
    ("now", "kind", "says"),
    [
        ({"code": 61, "degrees": 21.4}, "rain", "It's raining in Bengaluru, 21°"),
        ({"code": 95, "feels": 40}, "rain", "It's raining in Bengaluru, 26°"),
        ({"code": 45}, None, "It's 26° in Bengaluru"),  # fog
        ({"degrees": 33, "feels": 34}, "heat", "It's 33° in Bengaluru"),
        ({"degrees": 33, "feels": 33.9}, None, "It's 33° in Bengaluru"),
        ({"degrees": 19.2, "feels": 18}, "cold", "It's 19° in Bengaluru"),
        ({"code": 71, "degrees": -0.4, "feels": -3}, "cold", "It's 0° in Bengaluru"),
    ],
)
async def test_what_kind_of_weather_it_is(service, now, kind, says):
    service.reply = httpx2.Response(200, json=service.everywhere(**now))
    outside = await look()
    assert (outside.kind, str(outside)) == (kind, says)


async def test_it_is_read_again_after_half_an_hour(service, move_clock):
    await look()
    move_clock(minutes=29)
    await look()
    assert len(service.requests) == 1
    move_clock(minutes=2)
    service.reply = httpx2.Response(200, json=service.everywhere(degrees=30))
    assert weather.now_in(HERE).degrees == 26  # still the old one, as nobody waits
    assert (await look()).degrees == 30 and len(service.requests) == 2


BROKEN = [
    httpx2.ConnectTimeout("too slow"),
    httpx2.Response(503, json=[{"current": current()}] * 6),
    httpx2.Response(200, text="<html>"),
    httpx2.Response(200, json={"error": True}),
    httpx2.Response(200, json=[]),
    httpx2.Response(200, json=[{"current": {}}] * 6),
    httpx2.Response(200, json=[{"current": current(degrees=None)}] * 6),
    httpx2.Response(200, text=json.dumps([{"current": current(degrees=float("inf"))}] * 6)),
]


@pytest.mark.parametrize("reply", BROKEN)
async def test_nothing_fails_without_it(service, move_clock, reply):
    service.reply = reply
    assert await look() is None and await look() is None
    assert len(service.requests) == 1  # a service in trouble is left alone for a while
    move_clock(minutes=6)
    service.reply = httpx2.Response(200, json=service.everywhere())
    assert (await look()).degrees == 26


async def test_the_servers_log_says_why_there_is_none(base_url, service, caplog):
    service.reply = httpx2.Response(429)
    assert await look() is None
    assert "No weather: HTTPStatusError" in caplog.text and "429" in caplog.text


async def test_old_weather_is_no_weather(service, move_clock):
    await look()
    service.reply = httpx2.Response(503)
    move_clock(minutes=100)
    assert (await look()).degrees == 26
    move_clock(minutes=30)
    assert await look() is None


async def test_it_can_be_turned_off(service, monkeypatch):
    monkeypatch.setattr(get_settings(), "weather_url", "")
    assert await look() is None and not service.requests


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
    assert note == "It's raining in Bengaluru, 21°, says Open-Meteo.com."


async def test_without_such_weather_everything_stays(new_user, run, outside, monkeypatch):
    user = await new_user()
    every, _, _ = await names(run, user, "")
    dishes, read_as, note = await names(run, user, "something for this weather")
    assert dishes == every and read_as is None
    assert note.startswith("The weather in Bengaluru is not known right now.")
    outside(None, 26)
    dishes, _, note = await names(run, user, "something for this weather")
    assert dishes == every
    assert note.startswith("It's 26° in Bengaluru, says Open-Meteo.com. Any food will do.")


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
    assert menu.note == "It's 38° in Chennai, says Open-Meteo.com."


# --- In the chat ---


async def test_genie_tells_the_weather(chat, outside):
    me = await chat()
    outside("rain")
    it_rains = "It's raining in Bengaluru, 21°, says Open-Meteo.com."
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
