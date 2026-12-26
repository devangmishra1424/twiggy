"""The sky that the web app paints: the sun of each city, and the weather when we know it."""

from datetime import date, datetime

import pytest

from app.core import clock, places, sky, weather


def in_india(moment: datetime) -> str:
    return f"{moment.astimezone(clock.INDIA):%H:%M}"


@pytest.mark.parametrize(
    ("city", "day", "rises", "sets"),
    [  # as published for these days, to a minute or two
        ("Bengaluru", date(2026, 12, 21), "06:37", "17:58"),
        ("Bengaluru", date(2026, 6, 21), "05:54", "18:47"),
        ("Delhi", date(2026, 12, 21), "07:10", "17:29"),
        ("Delhi", date(2026, 6, 21), "05:24", "19:22"),
        ("Mumbai", date(2026, 6, 21), "06:01", "19:19"),
    ],
)
def test_when_the_sun_rises_and_sets(city, day, rises, sets):
    sunrise, sunset = sky.sun_of(day, *places.centre(city))
    for found, published in ((sunrise, rises), (sunset, sets)):
        wanted = datetime.combine(day, datetime.strptime(published, "%H:%M").time(), clock.INDIA)
        assert abs((found - wanted).total_seconds()) <= 3 * 60, in_india(found)


async def test_the_sky_of_every_city(http, outside):
    outside(None)
    for city in places.AREAS:
        above = (await http.get("/api/sky", params={"city": city})).json()
        assert above["city"] == city
        sunrise, sunset = (datetime.fromisoformat(above[one]) for one in ("sunrise", "sunset"))
        today = clock.now().astimezone(clock.INDIA).date()
        assert {moment.astimezone(clock.INDIA).date() for moment in (sunrise, sunset)} == {today}
        assert 10 * 3600 < (sunset - sunrise).total_seconds() < 14 * 3600


async def test_other_names_of_a_city_work(http):
    above = (await http.get("/api/sky", params={"city": " bangalore "})).json()
    assert above["city"] == "Bengaluru"
    assert (await http.get("/api/sky")).json()["city"] == "Bengaluru"


async def test_a_city_we_do_not_deliver_to(http):
    reply = await http.get("/api/sky", params={"city": "Jaipur"})
    assert reply.status_code == 422
    assert reply.json()["error"]["code"] == "UNKNOWN_CITY"


async def test_without_weather_there_is_still_a_sky(http, monkeypatch):
    monkeypatch.setattr(weather, "_forecasts", {})
    above = (await http.get("/api/sky")).json()
    assert above["looks"] is above["feels"] is above["degrees"] is None
    assert above["sunrise"] < above["sunset"]


async def test_the_weather_is_in_it(http, outside):
    outside("rain", 22)
    above = (await http.get("/api/sky")).json()
    assert (above["feels"], above["degrees"]) == ("rain", 22)


@pytest.mark.parametrize(
    ("symbol", "looks"),
    [
        ("clearsky_day", "clear"),
        ("fair_night", "clear"),
        ("partlycloudy_day", "cloudy"),
        ("cloudy", "overcast"),
        ("fog", "fog"),
        ("lightrain", "rain"),
        ("heavyrainshowers_night", "rain"),
        ("sleet", "rain"),
        ("snow", "overcast"),
        ("lightrainandthunder", "storm"),
        ("heavyrainshowersandthunder_day", "storm"),
    ],
)
def test_how_met_norways_words_look(symbol, looks):
    assert weather._looks(symbol) == looks
