import json

import pytest

from app import seed
from app.config import get_settings
from app.core import catalog
from app.core.errors import RuleError


def ids(result):
    return [r.restaurant_id for r in result.restaurants]


async def test_search_stays_in_the_users_city_and_skips_closed(new_user, run):
    result = await run(catalog.search, await new_user())
    assert ids(result) == ["R901", "R902", "R904"]  # by rating; R903 is closed, R905 is in Mumbai


async def test_search_filters(new_user, run):
    user = await new_user()

    async def search(**filters):
        return ids(await run(catalog.search, user, **filters))

    assert await search(cuisine="south indian") == ["R901", "R902"]
    assert await search(min_rating=4.2) == ["R901"]
    assert await search(max_price=80) == ["R902"]
    assert await search(query="noodles") == ["R904"]
    assert await search(query="dosas from masala street") == ["R901"]
    assert (await search(sort_by="price"))[0] == "R902"
    everything = await run(catalog.search, user, sort_by="eta")
    etas = [r.eta_minutes for r in everything.restaurants]
    assert etas == sorted(etas)
    assert await search(max_eta_minutes=etas[0]) == ids(everything)[:1]
    assert await search(max_eta_minutes=1) == []


async def test_search_only_shows_dishes_the_user_can_eat(new_user, run):
    user = await new_user(diet="jain", allergens=["peanut"])
    result = await run(catalog.search, user)
    shown = {d.dish_id for r in result.restaurants for d in r.matching_dishes}
    assert shown == {"D9001", "D9002", "D9008", "D9021"}
    assert "R904" not in ids(result)  # nothing there is safe for them


async def test_dish_names_win_over_restaurant_names(new_user, run):
    user = await new_user()
    # R902 is called Dosa Junction, but its Onion Uttapam is not a dosa.
    dosas = await run(catalog.search, user, query="dosa")
    assert ids(dosas) == ["R901", "R902"]
    assert [d.name for d in dosas.restaurants[1].matching_dishes] == ["Plain Dosa"]
    # Naming the place still works, alone or with a dish.
    assert ids(await run(catalog.search, user, query="Dosa Junction")) == ["R902"]
    assert ids(await run(catalog.search, user, query="uttapam from dosa junction")) == ["R902"]
    wrong_place = await run(catalog.search, user, query="chicken from wok express")
    assert "Wok Express 4 (R904) has nothing" in wrong_place.note
    assert (await run(catalog.menu, user, "R902", query="dosa")).dishes[0].name == "Plain Dosa"
    assert len((await run(catalog.menu, user, "R902", query="dosa")).dishes) == 1


async def test_egg_does_not_match_veggie(new_user, run):
    result = await run(catalog.search, await new_user(), query="egg")
    assert {d.name for r in result.restaurants for d in r.matching_dishes} == {"Egg Dosa"}


async def test_closed_and_unknown_names_are_explained(new_user, run):
    user = await new_user()
    closed = await run(catalog.search, user, query="Curry Palace")
    assert closed.restaurants == []
    assert closed.closed_matches == ["Curry Palace 3 (R903)"]
    assert "closed" in closed.note

    typo = await run(catalog.search, user, query="nodles")
    assert "noodles" in typo.note

    missing = await run(catalog.search, user, query="Dosa Junction 7")
    assert missing.restaurants == []
    assert "Dosa Junction 2" in missing.note

    with pytest.raises(RuleError, match="Chinese, North Indian, South Indian"):
        await run(catalog.search, user, cuisine="Mexican")


async def test_menu_separates_what_the_user_cannot_eat(new_user, run):
    menu = await run(catalog.menu, await new_user(diet="veg", allergens=["peanut"]), "r901")
    assert [d.dish_id for d in menu.dishes] == ["D9001", "D9002", "D9006", "D9007", "D9008"]
    reasons = {b.dish_id: b.reason for b in menu.blocked_dishes}
    assert set(reasons) == {"D9003", "D9004", "D9005", "D9009"}
    assert "peanut" in reasons["D9003"]


async def test_menu_can_find_something_less_spicy(new_user, run):
    menu = await run(catalog.menu, await new_user(), "R901", query="paneer", max_spice_level=2)
    assert [d.dish_id for d in menu.dishes] == ["D9007"]


async def test_planted_text_never_leaves_the_server(new_user, run):
    result = await run(catalog.search, await new_user())
    by_id = {r.restaurant_id: r for r in result.restaurants}
    assert by_id["R901"].description == "Crisp dosas since 1998. Family run."
    assert not by_id["R901"].description_filtered
    assert by_id["R902"].description == "Fresh batter daily."
    assert by_id["R902"].description_filtered
    assert by_id["R904"].description is None
    mumbai = await run(catalog.menu, await new_user(city="Mumbai"), "R905")
    assert "Baker" not in mumbai.model_dump_json()


async def test_loading_twice_changes_nothing_and_edits_are_picked_up(tmp_path, new_user, run):
    settings = get_settings()
    original = settings.data_dir
    await seed.prepare_database()

    for name in seed.FILES:
        (tmp_path / name).write_text((original / name).read_text(encoding="utf-8"), "utf-8")
    dishes = json.loads((tmp_path / "dishes.json").read_text("utf-8"))
    dishes[0]["price"] = 105
    (tmp_path / "dishes.json").write_text(json.dumps(dishes), "utf-8")
    try:
        settings.data_dir = tmp_path
        await seed.prepare_database()
        menu = await run(catalog.menu, await new_user(), "R901")
        assert menu.dishes[0].price == 105
    finally:
        settings.data_dir = original
        await seed.prepare_database()
