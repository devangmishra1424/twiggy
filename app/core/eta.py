"""Delivery time: ETA = prep_minutes + travel time from the restaurant to the user."""

from math import asin, ceil, cos, radians, sin, sqrt

EARTH_RADIUS_KM = 6371
ROAD_FACTOR = 1.3  # roads are longer than a straight line
CITY_SPEED_KMH = 20  # a scooter in city traffic


def distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Straight-line (haversine) distance."""
    dlat, dlng = radians(lat2 - lat1), radians(lng2 - lng1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlng / 2) ** 2
    return 2 * EARTH_RADIUS_KM * asin(sqrt(a))


def travel_minutes(lat1: float, lng1: float, lat2: float, lng2: float) -> int:
    km = distance_km(lat1, lng1, lat2, lng2) * ROAD_FACTOR
    return max(1, ceil(km / CITY_SPEED_KMH * 60))
