"""Whole meals for several people, and the step that puts one of them in the cart.

The small catalogue has two kitchens in Bengaluru with something for a group: Masala Street 1 with
nine dishes, and Dosa Junction 2 with two."""

from functools import partial

import pytest

from app.core import cart, catalog, plan


@pytest.fixture
def meals_for(new_user, run):
    async def make(group, *, profile=None, **wishes):
        user = await new_user(**profile or {})

        async def planned(session):
            return await plan.plan(partial(catalog.search, session, user), group, **wishes)

        return await run(planned)

    return make


def portions(meal):
    return sum(dish.quantity for dish in meal.dishes)


def names(meal):
    return {dish.name for dish in meal.dishes}


async def test_everyone_gets_a_portion_and_nobody_the_same(meals_for):
    planned = await meals_for({"nonveg": 4})
    assert planned.note is None
    for meal in planned.meals:
        assert portions(meal) == 4
        assert meal.total == sum(dish.price * dish.quantity for dish in meal.dishes)
        assert meal.eta_minutes == max(dish.eta_minutes for dish in meal.dishes)
    street = next(meal for meal in planned.meals if meal.restaurant_id == "R901")
    assert [dish.quantity for dish in street.dishes] == [1, 1, 1, 1]


async def test_two_sizes_of_one_dish_are_no_variety(meals_for):
    street = next(m for m in (await meals_for({"nonveg": 6})).meals if m.restaurant_id == "R901")
    assert len([name for name in names(street) if name.startswith("Rava Upma")]) <= 1


async def test_a_small_menu_gives_some_dishes_twice(meals_for):
    planned = await meals_for({"nonveg": 5})
    junction = next(meal for meal in planned.meals if meal.restaurant_id == "R902")
    assert sorted(dish.quantity for dish in junction.dishes) == [2, 3]


async def test_there_is_something_for_everyone(meals_for):
    planned = await meals_for({"nonveg": 1, "jain": 1, "eggetarian": 1, "veg": 1})
    assert planned.meals
    for meal in planned.meals:
        for eats, accepts in (("jain", {"veg"}), ("veg", {"veg"}), ("eggetarian", {"veg", "egg"})):
            theirs = [dish for dish in meal.dishes if dish.picked_for == eats]
            assert all(dish.veg_type in accepts for dish in theirs)
            assert eats != "jain" or all(dish.jain_friendly for dish in theirs)
        # Whoever eats the least is served first, so nobody else can take the only dish for them.
        assert meal.dishes[0].picked_for == "jain"


async def test_everyone_gets_an_equal_share_of_the_budget(meals_for):
    planned = await meals_for({"nonveg": 3}, max_total=400)
    assert planned.note is None
    for meal in planned.meals:
        assert meal.total <= 400
        assert all(dish.price <= 133 for dish in [*meal.dishes, *meal.others])
        assert meal.each * 3 >= meal.total > (meal.each - 1) * 3


@pytest.mark.parametrize(
    ("wishes", "note"),
    [
        ({"max_total": 90}, "No kitchen can feed 2 people for ₹90. These come closest."),
        (
            {"max_eta_minutes": 1},
            "No kitchen can feed 2 people within 1 min. These come closest.",
        ),
        (
            {"max_total": 90, "max_eta_minutes": 1},
            "No kitchen can feed 2 people for ₹90 within 1 min. These come closest.",
        ),
        (
            {"food": "Chinese", "max_spice_level": 0},
            "No kitchen can feed 2 people with food that is mild enough. These come closest.",
        ),
    ],
)
async def test_what_comes_closest_says_why(meals_for, wishes, note):
    planned = await meals_for({"nonveg": 2}, **wishes)
    assert planned.note == note
    assert planned.meals


async def test_what_comes_closest_is_the_cheapest(meals_for):
    planned = await meals_for({"nonveg": 2}, max_total=90)
    assert names(planned.meals[0]) == {"Plain Dosa", "Onion Uttapam"}
    assert planned.meals[0].best_at[0] == "Lowest price"
    totals = [meal.total for meal in planned.meals]
    assert totals == sorted(totals)


async def test_only_the_limit_that_is_in_the_way_is_given_up(meals_for):
    planned = await meals_for({"nonveg": 2}, max_total=5000, max_eta_minutes=1)
    assert planned.note == "No kitchen can feed 2 people within 1 min. These come closest."


async def test_nothing_is_better_than_something_wrong(meals_for):
    profile = {"allergens": ["gluten", "soy"]}
    planned = await meals_for({"jain": 1, "nonveg": 1}, food="Chinese", profile=profile)
    assert planned.meals == []
    assert planned.note == "No open kitchen has something for all of you."


async def test_rules_hold_for_every_dish(meals_for):
    planned = await meals_for(
        {"nonveg": 5}, rules="no dairy, no peanut", profile={"allergens": ["egg"]}
    )
    inside = {
        tag
        for meal in planned.meals
        for dish in [*meal.dishes, *meal.others]
        for tag in dish.allergens
    }
    assert planned.meals and not inside & {"dairy", "peanut", "egg"}


# --- What a meal is good at ---


async def test_every_advantage_is_named_once(meals_for):
    meals = (await meals_for({"nonveg": 2})).meals
    named = [advantage for meal in meals for advantage in meal.best_at]
    assert sorted(named) == ["Best match", "Here first", "Lowest price"]
    assert min(meals, key=lambda meal: meal.total).best_at.count("Lowest price") == 1
    assert min(meals, key=lambda meal: meal.eta_minutes).best_at.count("Here first") == 1
    assert "Best match" in meals[0].best_at


async def test_the_only_meal_has_no_rival(meals_for):
    planned = await meals_for({"nonveg": 2}, food="Chinese")
    assert [meal.best_at for meal in planned.meals] == [[]]


# --- Over REST ---


@pytest.fixture
def ask(http, eval_token):
    async def get(query, **profile):
        token = await eval_token(**profile)
        headers = {"Authorization": f"Bearer {token}"}
        return await http.get(f"/api/meals?{query}", headers=headers)

    return get


async def test_guests_get_nothing_that_the_account_may_not_order(ask):
    meals = (await ask("nonveg=2&jain=1", diet="veg")).json()["meals"]
    dishes = [dish for meal in meals for dish in meal["dishes"]]
    assert dishes and {dish["veg_type"] for dish in dishes} == {"veg"}
    assert {dish["picked_for"] for dish in dishes} == {"veg", "jain"}


async def test_all_wishes_arrive(ask):
    query = "nonveg=2&max_total=400&max_spice=1&without=dairy&without=egg&cuisine=South%20Indian"
    reply = (await ask(query)).json()
    assert reply["people"] == 2 and reply["note"] is None and reply["meals"]
    for meal in reply["meals"]:
        assert meal["cuisine"] == "South Indian" and meal["total"] <= 400
        for dish in meal["dishes"]:
            assert dish["spice_level"] <= 1
            assert not {"dairy", "egg"} & set(dish["allergens"])
    late = (await ask("nonveg=2&max_eta=1")).json()
    assert "within 1 min" in late["note"]


@pytest.mark.parametrize("query", ["", "nonveg=0", "veg=12&nonveg=9", "nonveg=21", "veg=-1"])
async def test_a_group_has_1_to_20_people(ask, query):
    assert (await ask(query)).status_code == 422


async def test_an_unknown_allergen_is_not_ignored(ask):
    assert (await ask("nonveg=2&without=sesame")).status_code == 422


# --- Into the cart ---


async def test_the_meal_becomes_the_cart(http, eval_token):
    headers = {"Authorization": f"Bearer {await eval_token()}"}
    meal = {"D9001": 2, "d9009": 1}
    filled = (await http.put("/api/cart", json={"dishes": meal}, headers=headers)).json()
    assert {line["dish_id"]: line["quantity"] for line in filled["items"]} == {
        "D9001": 2,
        "D9009": 1,
    }
    assert filled["total"] == 290 and filled["restaurant_id"] == "R901"
    again = await http.put("/api/cart", json={"dishes": meal}, headers=headers)
    assert again.json()["items"] == filled["items"]  # nothing to replace, so nothing to ask

    other = {"dishes": {"D9021": 1}}
    asked = await http.put("/api/cart", json=other, headers=headers)
    assert asked.status_code == 409 and asked.json()["error"]["code"] == "CART_NOT_EMPTY"
    replaced = await http.put("/api/cart", json=other | {"start_new_cart": True}, headers=headers)
    assert [line["dish_id"] for line in replaced.json()["items"]] == ["D9021"]


@pytest.mark.parametrize(
    ("dishes", "code"),
    [
        ({"D9001": 1, "D9003": 1}, "ALLERGEN_BLOCKED"),
        ({"D9001": 1, "D9005": 1}, "DIET_BLOCKED"),
        ({"D9031": 1}, "RESTAURANT_CLOSED"),
        ({"D9051": 1}, "DIET_BLOCKED"),
        ({"D9001": 1, "D9021": 1}, "DIFFERENT_RESTAURANT"),
        ({"D9001": 1, "D0000": 1}, "UNKNOWN_DISH"),
    ],
)
async def test_all_of_a_meal_or_none_of_it(new_user, run, dishes, code):
    user = await new_user(diet="veg", allergens=["peanut"])
    before = await run(cart.change_cart, user, "D9002", 2)
    with pytest.raises(cart.RuleError) as refusal:
        await run(cart.fill_cart, user, dishes, start_new_cart=True)
    assert refusal.value.code == code
    assert await run(cart.cart_view, user) == before


@pytest.mark.parametrize(
    "dishes", [{}, {"D9001": 0}, {"D9001": 51}, {f"D{n}": 1 for n in range(9001, 9022)}]
)
async def test_what_is_no_meal(http, eval_token, dishes):
    headers = {"Authorization": f"Bearer {await eval_token()}"}
    assert (
        await http.put("/api/cart", json={"dishes": dishes}, headers=headers)
    ).status_code == 422
