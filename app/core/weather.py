"""The weather in our cities, from Open-Meteo (https://open-meteo.com): free, without a key, and
under CC BY 4.0, so we name it wherever we tell the weather.

It is an extra, so nobody ever waits for it, and nothing fails without it. Whoever asks gets what
was read last. If that is half an hour old, a new reading starts in the background. The request
holds the coordinates of six cities, and nothing about any user.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import NamedTuple

import httpx2

from app.config import get_settings
from app.core import clock
from app.core.moods import Weather
from app.core.places import AREAS

logger = logging.getLogger(__name__)

READ_AGAIN = timedelta(minutes=30)
TRY_AGAIN = timedelta(minutes=5)  # after a reading that failed
TOO_OLD = timedelta(hours=2)
_ASK_FOR = "temperature_2m,apparent_temperature,weather_code"
# Codes of the World Meteorological Organization: drizzle, rain, showers, thunderstorms.
_RAIN = {*range(51, 68), *range(80, 83), *range(95, 100)}
# In °C, as it feels. Below 18 the south of India takes out its sweaters.
_HOT, _COLD = 34, 18
_NOT_AS_EXPECTED = (ValueError, TypeError, KeyError, OverflowError)


class Reading(NamedTuple):
    city: str
    degrees: int
    kind: Weather | None  # None if it is neither wet, hot nor cold

    def __str__(self) -> str:
        if self.kind == "rain":
            return f"It's raining in {self.city}, {self.degrees}°"
        return f"It's {self.degrees}° in {self.city}"

    @property
    def and_who_says_so(self) -> str:
        return f"{self}, says Open-Meteo.com."


_readings: dict[str, Reading] = {}
_read_at: datetime | None = None
_next_try: datetime | None = None
_running: asyncio.Task | None = None


def now_in(city: str) -> Reading | None:
    """None if nobody knows."""
    refresh_if_old()
    is_recent = _read_at is not None and clock.now() - _read_at < TOO_OLD
    return _readings.get(city) if is_recent else None


def in_words(city: str) -> str:
    """For people who ask for it."""
    outside = now_in(city)
    return outside.and_who_says_so if outside else f"I can't see the weather in {city} right now."


def refresh_if_old() -> None:
    global _next_try, _running
    now = clock.now()
    if get_settings().weather_url and (_next_try is None or now >= _next_try):
        _next_try = now + TRY_AGAIN
        _running = asyncio.create_task(_refresh())


async def _refresh() -> None:
    global _readings, _read_at, _next_try
    centres = {city: _middle(list(areas.values())) for city, areas in AREAS.items()}
    asked = {
        "latitude": ",".join(f"{lat:.2f}" for lat, _ in centres.values()),
        "longitude": ",".join(f"{lng:.2f}" for _, lng in centres.values()),
        "current": _ASK_FOR,
    }
    try:
        async with httpx2.AsyncClient(timeout=5) as http:
            reply = await http.get(get_settings().weather_url, params=asked)
        reply.raise_for_status()
        answers = reply.json()
        _readings = {
            city: _reading(city, answer["current"])
            for city, answer in zip(centres, answers, strict=True)
        }
    except (httpx2.HTTPError, httpx2.InvalidURL, *_NOT_AS_EXPECTED) as error:
        logger.info("No weather: %s %s", type(error).__name__, error)
    else:
        _read_at = clock.now()
        _next_try = _read_at + READ_AGAIN


def _middle(points: list[tuple[float, float]]) -> tuple[float, float]:
    return sum(lat for lat, _ in points) / len(points), sum(lng for _, lng in points) / len(points)


def _reading(city: str, current: dict) -> Reading:
    degrees = float(current["temperature_2m"])
    feels = float(current["apparent_temperature"])
    if int(current["weather_code"]) in _RAIN:
        kind = "rain"
    else:
        kind = "heat" if feels >= _HOT else "cold" if feels <= _COLD else None
    return Reading(city, round(degrees), kind)
