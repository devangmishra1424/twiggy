"""The sky of a city: when the sun rises and sets there, and the weather, if we know it.

The web app paints it behind the greeting and turns dark at night. The sun is worked out here, with
NOAA's equations (https://gml.noaa.gov/grad/solcalc/solareqns.PDF), which are good to a couple of
minutes. So it needs no service, and there is a sky even without any weather.
"""

import math
from datetime import UTC, date, datetime, timedelta

from pydantic import BaseModel

from app.core import clock, weather
from app.core.errors import RuleError
from app.core.moods import Weather
from app.core.places import AREAS, centre, city_key


class Sky(BaseModel):
    city: str
    sunrise: datetime  # today's
    sunset: datetime
    looks: weather.Looks | None  # None if nobody knows
    feels: Weather | None  # wet, hot or cold, or None for neither
    degrees: int | None


def over(city: str) -> Sky:
    name = {known.lower(): known for known in AREAS}.get(city_key(city))
    if not name:
        refusal = f"Twiggy doesn't deliver there. Choose from: {', '.join(AREAS)}."
        raise RuleError("UNKNOWN_CITY", refusal, 422)
    sunrise, sunset = sun_of(clock.now().astimezone(clock.INDIA).date(), *centre(name))
    outside = weather.now_in(name)
    return Sky(
        city=name,
        sunrise=sunrise,
        sunset=sunset,
        looks=outside.looks if outside else None,
        feels=outside.kind if outside else None,
        degrees=outside.degrees if outside else None,
    )


def sun_of(day: date, lat: float, lng: float) -> tuple[datetime, datetime]:
    """When the sun rises and sets on that day, in UTC. Not for the far north or south."""
    year = 2 * math.pi * (day.timetuple().tm_yday - 1) / 365  # how far round the sun we are
    # How many minutes the sun is ahead of a clock, and how far it stands north of the equator.
    ahead = 229.18 * (
        0.000075
        + 0.001868 * math.cos(year)
        - 0.032077 * math.sin(year)
        - 0.014615 * math.cos(2 * year)
        - 0.040849 * math.sin(2 * year)
    )
    north = (
        0.006918
        - 0.399912 * math.cos(year)
        + 0.070257 * math.sin(year)
        - 0.006758 * math.cos(2 * year)
        + 0.000907 * math.sin(2 * year)
        - 0.002697 * math.cos(3 * year)
        + 0.00148 * math.sin(3 * year)
    )
    # Half of the day, in degrees of the sun's way. 90.833 is the horizon, as the air bends light.
    half = math.degrees(
        math.acos(
            math.cos(math.radians(90.833)) / (math.cos(math.radians(lat)) * math.cos(north))
            - math.tan(math.radians(lat)) * math.tan(north)
        )
    )
    noon = 720 - 4 * lng - ahead  # in minutes after midnight, UTC
    midnight = datetime(day.year, day.month, day.day, tzinfo=UTC)
    return (
        midnight + timedelta(minutes=noon - 4 * half),
        midnight + timedelta(minutes=noon + 4 * half),
    )
