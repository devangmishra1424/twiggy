"""ETA = prep_minutes + travel time. The expected numbers here are worked out by hand."""

import pytest

from app.core import cart, catalog, eta


@pytest.mark.parametrize(
    ("degrees_north", "minutes"),
    [
        (0, 1),  # next door still takes a minute
        (0.01, 4),  # 1.11 km in a straight line, 1.45 km by road, 3.5 minutes at 25 km/h
        (0.1, 35),  # 11.1 km, 14.5 km, 34.7 minutes
    ],
)
def test_travel_time(degrees_north, minutes):
    assert eta.travel_minutes(12.97, 77.59, 12.97 + degrees_north, 77.59) == minutes


async def test_eta_is_prep_plus_travel(new_user, run):
    user = await new_user()
    # The centre of Bengaluru's four test restaurants is (12.985, 77.615). R901 is 3.18 km away.
    travel = 10
    menu = await run(catalog.menu, user, "R901")
    assert {d.dish_id: d.eta_minutes - d.prep_minutes for d in menu.dishes}.popitem()[1] == travel
    # The kitchen cooks side by side, so the slowest dish (18 minutes) sets the time.
    await run(cart.change_cart, user, "D9001")
    assert (await run(cart.change_cart, user, "D9002")).eta_minutes == 18 + travel
