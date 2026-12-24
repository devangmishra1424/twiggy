"""A meal for several people, planned in the chat, without a model.

The small catalogue has three open kitchens in Bengaluru: Masala Street 1 with nine dishes, and
Dosa Junction 2 and Wok Express 4 with two each. So nobody ever sees more than three meals."""

import pytest

from app.core import menus

ORDER = "Shall I place this order?"
WHICH = "Which one shall I take?"
STREET, JUNCTION, WOK = "Masala Street 1", "Dosa Junction 2", "Wok Express 4"


def meals_in(answer) -> dict[str, dict]:
    return {meal["restaurant_name"]: meal for meal in answer.last("meals")["meals"]}


def portions(meal: dict) -> dict[str, int]:
    return {dish["name"]: dish["quantity"] for dish in meal["dishes"]}


async def test_a_plan_from_the_first_word_to_the_order(chat):
    me = await chat()
    answer = await me.say("plan a dinner for 4 under 900")
    assert answer.tools == ["search_restaurants"] and answer.cart == {}
    assert answer.text == (
        f"Here are three meals for 4 people within ₹900, each from one kitchen. {WHICH}"
    )
    shown = answer.last("meals")
    assert (shown["people"], shown["eaters"], shown["note"]) == (4, {"nonveg": 4}, None)
    assert set(meals_in(answer)) == {STREET, JUNCTION, WOK}
    assert all(sum(portions(meal).values()) == 4 for meal in shown["meals"])
    assert not any("others" in meal for meal in shown["meals"])

    meal = shown["meals"][1]
    answer = await me.say("the second one")
    assert answer.cart == portions(meal) and answer.text.endswith(ORDER)
    assert answer.last("preview")["total"] == meal["total"]
    assert (await me.say("yes")).last("order")["total"] == meal["total"]


async def test_a_change_after_they_have_chosen(chat):
    """The same kitchen, if it can do that. The number of people is no number of portions."""
    me = await chat()
    await me.say("plan a dinner for 4")
    await me.say(f"the one from {JUNCTION}")
    answer = await me.say("make it for 5")
    assert answer.text.startswith("This is for 5 people.") and answer.text.endswith(ORDER)
    assert answer.cart == {"Plain Dosa": 3, "Onion Uttapam": 2}
    assert (await me.say("we are 3")).cart == {"Plain Dosa": 2, "Onion Uttapam": 1}
    answer = await me.say("something cheaper")
    assert answer.cart == {"Plain Dosa": 3} and answer.text.endswith(ORDER)
    # Nobody else can feed three people for less than ₹240.
    answer = await me.say("something cheaper")
    assert answer.text.startswith("No kitchen can feed 3 people for less. These come closest.")
    assert answer.cart == {}  # it stays as it was, until they take one of them


async def test_friends_who_join_or_drop_out(chat):
    me = await chat()
    await me.say("plan a dinner for 4, one of us is vegetarian")
    answer = await me.say("two more are coming, and one of them is a vegetarian")
    assert "for 6 people (2 vegetarian, 4 non-veg)" in answer.text
    assert "for 5 people (2 vegetarian, 3 non-veg)" in (await me.say("one can't come")).text
    # Someone who comes with an allergy eats from the same table.
    answer = await me.say("my sister is joining us, she is allergic to soy")
    assert "for 6 people" in answer.text
    assert not [
        dish["name"]
        for meal in answer.last("meals")["meals"]
        for dish in meal["dishes"]
        if "soy" in dish["allergens"]
    ]


async def test_cheaper_is_about_each_of_them(chat):
    """So more people may cost more. But what they named for all of them stays the limit."""
    me = await chat()
    first = (await me.say("plan a dinner for 3 under 600")).last("meals")["meals"]
    answer = await me.say("something cheaper")
    assert " for 3 people for less" in answer.text and "No kitchen" not in answer.text
    lowest = min(meal["each"] for meal in first)
    meals = (await me.say("one more person")).last("meals")["meals"]
    assert meals and all(meal["total"] < 4 * lowest for meal in meals)
    assert max(meal["total"] for meal in meals) > min(meal["total"] for meal in first)
    answer = await me.say("we are 9")
    assert answer.text.startswith("No kitchen can feed 9 people for ₹600.")
    assert "Something cheaper" in answer.last("question")["options"]
    assert " for 9 people within ₹2,000, " in (await me.say("okay, up to 2000")).text


async def test_nothing_is_cheaper_than_the_cheapest(chat):
    me = await chat()
    await me.say("plan a dinner for 3")
    for _ in range(5):
        answer = await me.say("something cheaper")
        if answer.text.startswith("No kitchen can feed 3 people for less."):
            break
    assert answer.last("meals")["meals"]
    assert "Something cheaper" not in answer.last("question")["options"]
    assert "No kitchen" not in (await me.say("one more person")).text  # that limit is gone


async def test_something_else_takes_the_place_of_the_first_choice(chat):
    me = await chat()
    await me.say("plan a dinner for 3")
    await me.say("the cheapest one")
    answer = await me.say("something else")
    assert answer.text.startswith("You have seen all that fits. Here are the first ones again.")
    answer = await me.say(f"the meal from {WOK}")
    assert answer.cart == portions({"dishes": answer.last("preview")["items"]})
    assert answer.last("preview")["restaurant_name"] == WOK and answer.text.endswith(ORDER)


async def test_something_else_shows_what_they_have_not_seen(chat, monkeypatch):
    monkeypatch.setattr("app.genie.meals._AT_ONCE", 1)
    me = await chat()
    first = await me.say("plan a dinner for 4")
    assert first.text.endswith("Shall I take it?")
    seen = [*meals_in(first)]
    for words in ("something else", "none of these"):
        seen += meals_in(await me.say(words))
    assert sorted(seen) == [JUNCTION, STREET, WOK]
    assert (await me.say("show me more")).text.startswith("You have seen all that fits.")


@pytest.mark.parametrize(
    ("said", "place"),
    [
        ("1", 0),
        ("the first one", 0),
        ("the last one", 2),
        ("number 3", 2),
        ("doosra wala", 1),
        (f"The meal from {WOK}", WOK),
        ("I'll take the one from Wok Express", WOK),
        ("the cheapest", JUNCTION),
        ("the one that comes first", JUNCTION),
        ("the best rated one", STREET),
        ("you choose", 0),
        ("the best one", 0),
        ("the one with noodles", WOK),
        ("the chinese one", WOK),
    ],
)
async def test_which_meal_they_mean(chat, said, place):
    me = await chat()
    shown = meals_in(await me.say("plan a dinner for 4"))
    meal = shown[place] if isinstance(place, str) else [*shown.values()][place]
    answer = await me.say(said)
    assert answer.cart == portions(meal) and answer.text.endswith(ORDER)


async def test_what_is_no_choice_yet(chat):
    me = await chat()
    await me.say("plan a dinner for 4")
    assert (await me.say("yes")).text == WHICH
    assert (await me.say("hmm")).text == WHICH
    assert (await me.say("the fifth one")).text == f"I only showed 3. {WHICH}"
    answer = await me.say("which one is the cheapest?")
    assert answer.cart == {} and answer.text == (
        f"The meal from {JUNCTION}, for ₹380. It takes about 17 minutes. Shall I take it?"
    )
    assert (await me.say("yes")).cart == {"Plain Dosa": 2, "Onion Uttapam": 2}


async def test_no_to_all_of_them(chat):
    me = await chat()
    await me.say("plan a dinner for 4")
    assert (await me.say("no")).text == "Okay. What should be different?"
    assert "for 4 people within ₹390" in (await me.say("under 390")).text


async def test_how_many_eat(chat):
    me = await chat()
    answer = await me.say("plan a dinner")
    assert answer.text == "How many of you eat?" and answer.tools == []
    assert answer.last("question")["options"] == ["Two of us", "Four of us", "Six of us"]
    answer = await me.say("Four of us")
    assert answer.text.startswith("Here are three meals for 4 people")
    # Never two open questions in a row.
    me = await chat()
    await me.say("plan a dinner")
    answer = await me.say("my whole family")
    assert answer.text.startswith("Then I plan for 4.\n\nHere are three meals for 4 people")


async def test_more_people_than_one_plan_can_feed(chat):
    answer = await (await chat()).say("plan a dinner for 30")
    assert answer.text.startswith(
        "I can plan for up to 20 people at once, so this is for that many.\n\nHere are"
    )
    assert answer.last("meals")["people"] == 20


async def test_everyone_finds_something(chat):
    me = await chat()
    answer = await me.say("plan a dinner for 4, one of us is Jain and one is vegetarian")
    assert "4 people (1 Jain, 1 vegetarian, 2 non-veg), each" in answer.text
    assert answer.last("meals")["eaters"] == {"jain": 1, "veg": 1, "nonveg": 2}
    for meal in answer.last("meals")["meals"]:
        eats = [dish["veg_type"] for dish in meal["dishes"] for _ in range(dish["quantity"])]
        assert eats.count("veg") >= 2
    # That there is one more who eats less does not make the others eat less.
    answer = await me.say("two of us are jain")
    assert "4 people (2 Jain, 1 vegetarian, 1 non-veg)" in answer.text


async def test_a_diet_for_all_of_them(chat):
    answer = await (await chat()).say("plan a jain dinner for 3")
    assert "3 people (all Jain)" in answer.text
    for meal in answer.last("meals")["meals"]:
        assert all(menus.current().dish[d["dish_id"]].jain_friendly for d in meal["dishes"])


async def test_friends_who_eat_more_than_the_user(chat):
    """ "I'm vegetarian" is about one plate here, but about every dish after that."""
    me = await chat()
    answer = await me.say("I'm vegetarian, my two friends eat non-veg. Plan a dinner")
    assert "3 people (1 vegetarian, 2 non-veg)" in answer.text
    assert "Prawn Fried Rice" in portions(meals_in(answer)[WOK])
    assert (await me.say(f"the one from {WOK}")).cart["Prawn Fried Rice"]
    await me.say("yes")
    answer = await me.say("prawn fried rice")
    assert answer.cart == {} and "not vegetarian" in answer.text


async def test_the_profile_counts_for_everyone(chat):
    me = await chat(diet="veg", allergens=["soy"])
    answer = await me.say("plan a dinner for 4, two of us eat chicken")
    assert answer.text.startswith(
        "Your profile says you eat vegetarian food, so I keep to that. You can change it in your "
        "profile."
    )
    shown = answer.last("meals")["meals"]
    assert {dish["veg_type"] for meal in shown for dish in meal["dishes"]} == {"veg"}
    assert WOK not in meals_in(answer)  # its noodles have soy


async def test_what_has_to_stay_out(chat):
    me = await chat()
    answer = await me.say("plan a dinner for 4, my son is allergic to peanuts")
    assert answer.last("noted")["allergens"] == ["peanut"]
    answer = await me.say("and no dairy please")
    inside = {a for m in meals_in(answer).values() for d in m["dishes"] for a in d["allergens"]}
    assert answer.last("noted")["allergens"] == ["dairy", "peanut"]
    assert not inside & {"dairy", "peanut"}
    answer = await me.say("no upma")
    assert "Rava Upma" not in portions(meals_in(answer)[STREET])
    # Code asks if it can't be sure, and the plan goes on after that.
    me = await chat()
    answer = await me.say("plan a dinner for 4, my doctor warned me about soy")
    assert answer.text == "Do you want soy, or should I leave it out?" and answer.tools == []
    answer = await me.say("leave it out")
    assert answer.last("noted")["allergens"] == ["soy"] and WOK not in meals_in(answer)


async def test_limits_add_up_and_the_last_word_counts(chat):
    me = await chat()
    await me.say("plan a dinner for 4 under 700")
    answer = await me.say("within 20 minutes")
    assert "4 people within ₹700 in 20 minutes" in answer.text
    answer = await me.say("150 a head")
    assert "4 people at up to ₹150 each in 20 minutes" in answer.text
    assert all(meal["total"] <= 600 for meal in answer.last("meals")["meals"])
    answer = await me.say("less spicy")
    assert "in 20 minutes with spice " in answer.text


async def test_only_one_cuisine_or_one_place(chat):
    me = await chat()
    answer = await me.say("chinese for 4")
    assert [*meals_in(answer)] == [WOK]
    assert answer.text.endswith(f"from {WOK}. Shall I take it?")
    answer = await me.say("south indian then")
    assert {*meals_in(answer)} == {STREET, JUNCTION}
    answer = await me.say(f"from {WOK} please")
    assert [*meals_in(answer)] == [WOK]


async def test_nobody_has_what_they_feel_like(chat):
    me = await chat()
    answer = await me.say("plan a biryani dinner for 4")
    assert "biryani" in answer.text.split("\n\n")[0] and len(meals_in(answer)) == 3
    answer = await me.say("plan a pizza party for 4")
    assert answer.text.startswith("No menu mentions 'pizza'.\n\nHere are three meals")
    nobody = await chat(diet="jain", allergens=["egg", "dairy", "gluten"], city="Mumbai")
    answer = await nobody.say("plan a dinner for 4")
    assert answer.text == "No open kitchen has something for all of you. What should be different?"


async def test_a_new_plan_forgets_the_limits_but_not_who_eats(chat):
    me = await chat()
    await me.say("plan a dinner for 4 under 390, one of us is jain")
    answer = await me.say("plan a lunch for 3")
    assert "3 people (1 Jain, 2 non-veg), each" in answer.text and "₹" not in answer.text


async def test_a_cart_that_they_filled_is_never_replaced_unasked(chat):
    me = await chat()
    await me.post("/api/cart", {"dish_id": "D9001", "quantity": 2})
    await me.say("plan a dinner for 3")
    answer = await me.say(f"the one from {JUNCTION}")
    assert answer.text == (
        f"Your cart has food from {STREET}, and an order comes from one restaurant. Shall I empty "
        f"it and add the meal from {JUNCTION}?"
    )
    assert answer.cart == {}  # nothing has changed, so there is no new cart
    assert (await me.say("yes, switch")).cart == {"Plain Dosa": 2, "Onion Uttapam": 1}
    # From the same kitchen, the meal comes on top of what is there.
    me = await chat()
    await me.post("/api/cart", {"dish_id": "D9008"})
    meal = meals_in(await me.say("plan a dinner for 3"))[STREET]
    answer = await me.say(f"the one from {STREET}")
    assert answer.cart == portions(meal) | {"Party Thali": portions(meal).get("Party Thali", 0) + 1}


async def test_single_dishes_after_a_plan(chat):
    me = await chat()
    await me.say("plan a dinner for 4")
    # They wanted food for four, so four portions of this.
    assert (await me.say("rava upma please")).cart == {"Rava Upma": 4}
    me = await chat()
    await me.say("plan a dinner for 4")
    assert (await me.say("two plain dosas")).cart == {"Plain Dosa": 2}
    # The plan is over, so this is about the dosas.
    assert (await me.say("make it three")).cart == {"Plain Dosa": 3}


async def test_a_dish_of_the_meal_can_go_and_another_can_come(chat):
    me = await chat()
    await me.say("plan a dinner for 4")
    cart = (await me.say(f"the one from {JUNCTION}")).cart
    assert (await me.say("remove the uttapam")).cart == {"Plain Dosa": cart["Plain Dosa"]}
    assert (await me.say("make it 5")).cart == {"Plain Dosa": 5}


async def test_dinner_for_four_and_no_idea(chat):
    me = await chat()
    answer = await me.say("dinner for 4 people")
    assert answer.last("question")["options"][-1] == "A mix for everyone"
    answer = await me.say("A mix for everyone")
    assert answer.text.startswith("Here are three meals for 4 people")

    me = await chat()
    await me.say("dinner for 4 people")
    answer = await me.say("two more are coming, one of them is jain")
    assert " for 6 people (1 Jain, 5 non-veg)" in answer.text


async def test_questions_about_the_meals(chat):
    me = await chat()
    await me.say("plan a dinner for 4")
    answer = await me.say("is there shellfish in them?")
    assert answer.tools == [] and answer.text == (
        "Prawn Fried Rice contains shellfish.\n\nThe menu lists no shellfish in the others.\n\n"
        f"{WHICH}"
    )
    place = 1 + [*meals_in(await me.say("plan a dinner for 4"))].index(WOK)
    answer = await me.say(f"is number {place} vegetarian?")
    assert "Veg Hakka Noodles is vegetarian.\n\nPrawn Fried Rice is not vegetarian." in answer.text
    answer = await me.say("are they spicy?")
    facts = "₹380, spice 1 of 5, no listed allergens, about 17 minutes."
    assert f"The meal from {JUNCTION}: {facts}" in answer.text
    assert answer.text.endswith(WHICH) and answer.cart == {}
    assert (await me.say(f"the one from {JUNCTION}")).cart == {"Plain Dosa": 2, "Onion Uttapam": 2}


async def test_in_hinglish_and_in_hindi(chat):
    me = await chat()
    answer = await me.say("4 log ke liye khana plan karo, ek jain hai")
    assert "4 people (1 Jain, 3 non-veg)" in answer.text
    assert (await me.say("kuch aur dikhao")).last("meals")
    assert (await me.say("pehla wala")).text.endswith(ORDER)


async def test_thanks_and_a_new_chat(chat):
    me = await chat()
    await me.say("plan a dinner for 4, one of us is jain")
    assert (await me.http.delete("/api/chat", headers=me.headers)).status_code == 204
    assert "Jain" not in (await me.say("plan a dinner for 4")).text
