"""The weather in our cities, from MET Norway (https://api.met.no): free, without a key, and under
CC BY 4.0, so we name it wherever we tell the weather.

The weather is an extra, so nobody ever waits for it, and nothing fails without it. The rules of
MET Norway shape this file:

- It wants to know which site is asking. So without an address of our own there is no weather.
- For a place in India, one answer has to last for three hours. It is a forecast by the hour, so we
  keep the next day of it and tell the hour that it is now.

A request holds the coordinates of a city, and nothing about any user.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Literal, NamedTuple

import httpx2

from app.config import get_settings
from app.core import clock
from app.core.moods import Weather
from app.core.places import AREAS, centre

logger = logging.getLogger(__name__)

READ_AGAIN = timedelta(hours=3)
LOOK_AGAIN = timedelta(minutes=10)  # for a city whose forecast is old or missing
TOO_OLD = timedelta(hours=24)
_SERVICE = "https://api.met.no/weatherapi/locationforecast/2.0/complete"
# In °C, as it feels. At 20 much of India takes out its sweaters.
_HOT, _COLD = 34, 20
_NOT_AS_EXPECTED = (ValueError, TypeError, LookupError, AttributeError, OverflowError)
# What one sees above, as the web app paints it.
Looks = Literal["clear", "cloudy", "overcast", "fog", "rain", "storm"]


class Reading(NamedTuple):
    city: str
    degrees: int
    kind: Weather | None  # None if it is neither wet, hot nor cold
    looks: Looks | None = None

    def __str__(self) -> str:
        if self.kind == "rain":
            return f"It's raining in {self.city}, {self.degrees}°"
        return f"It's {self.degrees}° in {self.city}"

    @property
    def and_who_says_so(self) -> str:
        return f"{self}, says MET Norway."


class Forecast(NamedTuple):
    read_at: datetime
    hours: list[tuple[datetime, Reading]]  # when each one starts


_forecasts: dict[str, Forecast] = {}


def now_in(city: str) -> Reading | None:
    """None if nobody knows."""
    forecast, now = _forecasts.get(city), clock.now()
    if forecast is None or now - forecast.read_at > TOO_OLD:
        return None
    begun = [reading for starts, reading in forecast.hours if starts <= now]
    return begun[-1] if begun else forecast.hours[0][1]


def in_words(city: str) -> str:
    """For people who ask for it."""
    outside = now_in(city)
    return outside.and_who_says_so if outside else f"I can't see the weather in {city} right now."


async def keep_reading() -> None:
    """Runs in the background, as long as the server does."""
    while get_settings().app_url:
        await read_what_is_old()
        await asyncio.sleep(LOOK_AGAIN.total_seconds())


async def read_what_is_old() -> None:
    who_asks = {"User-Agent": f"Twiggy/1.0 {get_settings().app_url}"}
    try:
        async with httpx2.AsyncClient(timeout=10, headers=who_asks) as http:
            for city in AREAS:
                known = _forecasts.get(city)
                if known and clock.now() - known.read_at < READ_AGAIN:
                    continue
                lat, lng = centre(city)
                where = {"lat": f"{lat:.2f}", "lon": f"{lng:.2f}"}
                reply = await http.get(_SERVICE, params=where)
                reply.raise_for_status()
                _forecasts[city] = Forecast(clock.now(), _hours(city, reply.json()))
    except (httpx2.HTTPError, *_NOT_AS_EXPECTED) as error:
        # The other cities wait too, as a service in trouble is left alone for a while.
        logger.info("No weather: %s %s", type(error).__name__, error)


def _hours(city: str, answer: dict) -> list[tuple[datetime, Reading]]:
    until = clock.now() + TOO_OLD
    steps = answer["properties"]["timeseries"]
    hours = [(datetime.fromisoformat(step["time"]), step["data"]) for step in steps]
    kept = [(starts, _reading(city, data)) for starts, data in hours if starts <= until]
    if not kept:
        raise ValueError("no hours in this forecast")
    return kept


def _reading(city: str, data: dict) -> Reading:
    air = data["instant"]["details"]
    degrees = float(air["air_temperature"])
    feels = float(air.get("apparent_air_temperature", degrees))
    sky = (data.get("next_1_hours") or data["next_6_hours"])["summary"]["symbol_code"]
    if "rain" in sky or "sleet" in sky:  # such as "heavyrainshowersandthunder_day"
        kind = "rain"
    else:
        kind = "heat" if feels >= _HOT else "cold" if feels <= _COLD else None
    return Reading(city, round(degrees), kind, _looks(sky))


def _looks(sky: str) -> Looks:
    """From MET Norway's names, such as "partlycloudy_night" or "lightrainandthunder"."""
    if "thunder" in sky:
        return "storm"
    if "rain" in sky or "sleet" in sky:
        return "rain"
    if sky == "fog":
        return "fog"
    if sky == "cloudy" or "snow" in sky:
        return "overcast"
    return "cloudy" if sky.startswith("partlycloudy") else "clear"
