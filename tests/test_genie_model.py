"""Genie with a scripted model: what a model may do, and what it can't do however hard it tries.

Dishes used here (tests/data): R901 has D9001 Rava Upma ₹100, D9003 Peanut Podi Dosa ₹120, D9004
Egg Dosa, D9005 Chicken Dosa ₹200 and D9008 Party Thali ₹700. R902 has D9021 Plain Dosa ₹80.
"""

import json
import secrets

import httpx2
import pytest

from app.genie import models, tools, turn
from tests.scripted_model import call, stream

UPMA = call("search_restaurants", query="upma")
ADD_UPMA = call("add_to_cart", dish_id="D9001")
PREVIEW = call("preview_order")


async def test_a_whole_order(chat, model):
    me = await chat()
    model.will(["Rava Upma is quick and mild.", ADD_UPMA, PREVIEW])
    shown = await me.say("some upma please")
    assert shown.tools == ["search_restaurants", "add_to_cart", "preview_order"]
    assert shown.text.startswith("Rava Upma is quick and mild.\n\n1 x Rava Upma (₹100)")
    assert shown.text.endswith("Shall I place this order?")
    assert shown.last("preview")["total"] == 100

    placed = await me.say("yes")
    assert placed.tools == ["place_order"] and "is placed" in placed.text
    assert (await me.say("yes")).tools == ["track_order"]  # tapped twice
    assert len(model.requests) == 1  # searching and a yes need no model


async def test_what_never_changes_comes_first(chat, model):
    """Providers cache only the beginning that they have seen before."""
    me, other = await chat(), await chat(diet="jain", allergens=["peanut"], city="Mumbai")
    model.will([ADD_UPMA], "A curry?", "A curry?")
    await me.say("upma, and something nice with it")
    said = "a soup that my grandmother would like"
    await other.say(said)
    starts = [json.dumps([r["messages"][0], r["tools"]]) for r in model.requests]
    assert len(starts) > 1 and len(set(starts)) == 1
    [[facts, _]] = [
        r["messages"][-2:] for r in model.requests if r["messages"][-1]["content"] == said
    ]
    assert "diet jain, allergies peanut" in facts["content"] and "Cart: empty." in facts["content"]


async def test_code_searches_before_a_model_is_asked(chat, model):
    me = await chat(allergens=["peanut"])
    model.will("Which one do you like?")
    answer = await me.say("two dosas under 300")
    assert answer.sent("search_restaurants") == {"query": "two dosas under 300", "max_price": 150}
    said, done = [m["content"] for m in model.requests[0]["messages"][-2:]]
    assert said == "two dosas under 300" and done.startswith("Already done, don't repeat it:")
    assert "D9021 Plain Dosa ₹80" in done
    assert "Can't have Peanut Podi Dosa: contains peanut" in done
    assert answer.text == "Which one do you like?"

    # And it says itself why nothing fits, so that this never depends on a model.
    me = await chat(allergens=["egg"])
    model.will("Sorry about that. Plain Dosa is close.")
    answer = await me.say("an egg dosa")
    assert answer.text.startswith("You can't have what matches: Egg Dosa (contains egg, ")
    assert "don't repeat it: You can't have what matches" in model.saw()
    assert "Nothing fits exactly. Offer them the closest" in model.saw()


@pytest.mark.parametrize(
    "before, said",
    [
        (["upma"], "swap it for a chicken dosa"),  # it has to come from the same restaurant
        (["upma", "yes"], "tell the rider that the upma is for my aunt"),
        (["ideas for dosa"], "which dosa is the mildest one"),
        (["ideas for dosa"], "how long do they take"),
        ([], "something that zonks"),  # no menu uses the word, so what does it mean?
    ],
)
async def test_when_a_model_decides_whether_to_search(chat, model, before, said):
    me = await chat()
    model.will([ADD_UPMA, PREVIEW] if before[:1] == ["upma"] else "Take your pick.")
    for earlier in before:
        await me.say(earlier)
    model.script.clear()
    model.will(call("view_cart"), "Good question.")
    assert "search_restaurants" not in (await me.say(said)).tools
    assert not model.script  # it was asked


async def test_a_model_looks_at_what_someone_else_added(chat, model, meanwhile):
    me = await chat()
    meanwhile(lambda: me.post("/api/cart", {"dish_id": "D9004"}), before="view_cart")
    model.will(call("view_cart"), "Good question.")
    await me.say("something that zonks")
    assert "Shall I empty it and add Plain Dosa" in (await me.say("a plain dosa")).text
    assert await me.cart() == {"Egg Dosa": 1}


async def test_a_model_takes_credit_for_what_someone_else_added(chat, model, meanwhile):
    me = await chat()
    meanwhile(lambda: me.post("/api/cart", {"dish_id": "D9004"}), before="view_cart")
    model.will(call("view_cart"), "I have added it to your cart.", "Good question.")
    assert (await me.say("something that zonks")).text.startswith("Good question.")
    assert "The cart did not change" in model.saw()


async def test_a_model_adds_one_more_of_the_same(chat, model):
    me = await chat()
    await me.post("/api/cart", {"dish_id": "D9001"})
    model.will(call("add_to_cart", dish_id="D9001"), "One more for your aunt.")
    answer = await me.say("my aunt is hungry as well")
    assert answer.cart == {"Rava Upma": 2} and answer.last("preview")
    assert (await me.say("undo")).cart == {"Rava Upma": 1}


async def test_a_model_may_not_guess(chat, model):
    me = await chat()
    model.will(
        "How about our lovely chicken tikka?", call("search_restaurants", query="dosa"), "Ok."
    )
    answer = await me.say("sushi, or something like that")
    assert answer.text == "Ok." and answer.last("dishes")
    assert "You have not looked anything up" in model.saw()

    # If it insists, the plain rules search.
    me = await chat()
    model.will("We have great sushi dosa.", "Really, the sushi dosa is great.")
    answer = await me.say("sushi, or something like that")
    assert "great" not in answer.text and answer.tools == ["search_restaurants"]
    assert "Nothing in Bengaluru matches" in answer.text

    # But not every message with a food in it is a wish for food.
    me = await chat()
    model.will("Oh no!", "Oh no, I'm sorry.")
    answer = await me.say("the sushi at the wedding gave me nightmares")
    assert answer.text == "Oh no, I'm sorry." and answer.tools == []


async def test_what_the_menus_do_not_say(chat, model):
    me = await chat()
    model.will("Chicken Dosa it is. It is certified halal and very fresh!")
    answer = await me.say("halal chicken dosa")
    assert answer.text == (
        "The menus don't say anything about 'halal', so I can't check that.\n\n"
        "Chicken Dosa it is.\n\nShall I add Chicken Dosa from Masala Street 1 for ₹200?"
    )
    # A model may keep to itself what a search could not find.
    add = call("add_to_cart", dish_id="D9021")
    for says, said_by_code in (("Here is a lovely one.", 1), ("We have no truffle, sorry.", 0)):
        me = await chat()
        model.will(call("search_restaurants", query="dosa"), [says, add, PREVIEW])
        answer = await me.say("a truffle dosa")
        assert answer.text.startswith(says) and answer.cart == {"Plain Dosa": 1}
        assert answer.text.count("No menu mentions 'truffle'.") == said_by_code
    # Also when it only names a dish.
    me = await chat()
    model.will(call("search_restaurants", query="dosa"), "Plain Dosa is the best one.")
    assert (await me.say("a truffle dosa")).text == (
        "Plain Dosa is the best one.\n\nNo menu mentions 'truffle'.\n\n"
        "Shall I add Plain Dosa from Dosa Junction 2 for ₹80?"
    )


async def test_a_wish_that_only_a_model_understands(chat, model):
    """ "What do you feel like?" would be a poor answer to "something juicy"."""
    said = "something juicy and salty for a long day"
    model.will("Plain Dosa comes straight from the pan.")
    answer = await (await chat()).say(said)
    assert answer.tools == ["search_restaurants"]
    assert answer.text.endswith("Shall I add Plain Dosa from Dosa Junction 2 for ₹80?")
    assert "The menus don't say which dishes are 'juicy' or 'salty'" in model.saw()

    models.current().models.clear()  # without a model, that question is the best one
    assert (await (await chat()).say(said)).text == "What do you feel like?"


async def test_a_dish_that_a_model_only_names_is_offered(chat, model):
    me = await chat()
    model.will("Go for the Chicken Dosa. Want me to add it?")
    answer = await me.say("dosa ideas for two, please")
    question = "Shall I add 2 x Chicken Dosa from Masala Street 1 for ₹400?"
    assert answer.text == f"Go for the Chicken Dosa.\n\n{question}"
    assert answer.last("question") == {
        "type": "question", "question": question, "options": ["Yes, add it", "No, something else"]
    }  # fmt: skip
    assert answer.last("dishes")["dishes"][0]["name"] == "Chicken Dosa"
    added = await me.say("yes")
    assert added.cart == {"Chicken Dosa": 2} and added.last("preview")["total"] == 400
    assert len(model.requests) == 1

    # Also one that has been on the screen since an earlier message.
    me = await chat()
    model.will("Take your pick.", "Egg Dosa it is, let us add three!")
    await me.say("dosa ideas for three")
    answer = await me.say("hmm, you choose")
    assert answer.text.endswith("Shall I add 3 x Egg Dosa from Masala Street 1 for ₹390?")
    assert (await me.say("yes")).cart == {"Egg Dosa": 3}


@pytest.mark.parametrize(
    "text",
    [
        "Not the Chicken Dosa, then. What else?",
        "Okay, I'll leave out the Chicken Dosa. What do you like?",
        "Something milder than the Chicken Dosa?",
        "Chicken Dosa or Egg Dosa?",  # it is for them to choose
        "Which one do you like?",
    ],
)
async def test_when_nothing_is_offered(chat, model, text):
    me = await chat()
    model.will(text)
    answer = await me.say("dosa ideas")
    assert answer.text == text and answer.last("question") is None


async def test_the_first_one_is_the_first_one_that_the_model_named(chat, model):
    me = await chat()
    model.will("- Egg Dosa ₹130\n- Chicken Dosa ₹200\nWhich one?")
    answer = await me.say("dosa ideas")
    names = [dish["name"] for dish in answer.last("dishes")["dishes"]]
    assert names[:2] == ["Egg Dosa", "Chicken Dosa"] and len(set(names)) == len(names) > 2
    assert (await me.say("the second one")).cart == {"Chicken Dosa": 1}


async def test_when_the_order_is_shown_without_asking_the_model_again(chat, model):
    for said, quantity, asked in [
        ("upma for two", 2, 1),
        ("upma for two", 1, 2),  # that is not enough
        ("a dosa for two", 2, 2),  # an upma is no dosa
        ("upma and a surprise", 1, 2),
        ("two upmas under 250", 3, 2),  # too much
        ("upma or a dosa", 1, 1),
        ("a rava upma, an upma", 1, 2),  # those are two dishes
        ("upma from the zorblax planet", 1, 2),  # and what else did they mean?
    ]:
        me, before = await chat(), len(model.requests)
        model.script.clear()
        model.will([UPMA, call("add_to_cart", dish_id="D9001", quantity=quantity)], "There you go.")
        answer = await me.say(said)
        assert len(model.requests) - before == asked, said
        assert answer.cart == {"Rava Upma": quantity}
        assert ("There you go." in answer.text) == (asked == 2)


async def test_an_order_that_got_too_dear_goes_back_to_the_model(chat, model):
    me = await chat()
    menu = call("get_menu", restaurant_id="R901", query="upma")
    adds, less = (
        call("add_to_cart", dish_id=dish, quantity=n, mode="set")
        for dish, n in (("D9002", 2), ("D9002", 0))
    )
    model.will(menu, adds, [less, call("add_to_cart", dish_id="D9001", quantity=2), PREVIEW])
    answer = await me.say("two upmas under 250")  # two of D9002 cost ₹280
    assert answer.cart == {"Rava Upma": 2} and answer.last("preview")["total"] == 200


async def test_the_order_is_shown_though_the_model_puts_it_off(chat, model):
    me = await chat()
    model.will([ADD_UPMA], "I'll place the order now.")
    answer = await me.say("upma and some company")
    assert len(model.requests) == 2 and "I'll place" not in answer.text
    assert answer.text.endswith("Shall I place this order?")


async def test_a_model_adds_nothing_for_someone_who_only_looks(chat, model):
    me = await chat()
    model.will(["Dosa is a fine idea.", call("add_to_cart", dish_id="D9021"), PREVIEW])
    answer = await me.say("show me some dosas")
    assert answer.cart == {} and answer.tools == ["search_restaurants"]
    assert answer.text == (
        "Dosa is a fine idea.\n\nShall I add Plain Dosa from Dosa Junction 2 for ₹80?"
    )
    assert "They only want to look." in model.saw()
    model.will([call("add_to_cart", dish_id="D9004"), PREVIEW])
    assert (await me.say("okay, get me one with egg")).cart == {"Egg Dosa": 1}

    # Nor to an order that is already going.
    model.will([call("add_to_cart", dish_id="D9005"), PREVIEW])
    answer = await me.say("what other dosas do they have?")
    assert answer.last("cart") is None and answer.last("preview") is None
    assert answer.text.endswith("Shall I add Chicken Dosa from Masala Street 1 for ₹200?")
    assert (await me.say("yes")).cart == {"Egg Dosa": 1, "Chicken Dosa": 1}
    model.will([call("add_to_cart", dish_id="D9021"), PREVIEW])
    answer = await me.say("show me a plain dosa")
    assert answer.text.endswith(
        "Your cart has food from Masala Street 1, and an order comes from one restaurant. Shall I "
        "empty it and add Plain Dosa from Dosa Junction 2 for ₹80?"
    )
    assert (await me.say("yes")).cart == {"Plain Dosa": 1}
    # A dish that is in the order already can be changed at once. They see the new order anyway.
    model.will([call("add_to_cart", dish_id="D9021", quantity=3, mode="set"), PREVIEW])
    answer = await me.say("what would three of those plain dosa be?")
    assert answer.cart == {"Plain Dosa": 3} and answer.last("preview")["total"] == 240


async def test_a_substitute_is_only_offered(chat, model):
    """Prawn rice breaks an allergy, so nothing fits. What a model takes instead needs a yes."""
    me = await chat(allergens=["shellfish"])
    model.will(call("add_to_cart", dish_id="D9041", quantity=2))
    answer = await me.say("prawn fried rice")
    assert answer.cart == {} and answer.text.startswith("You can't have what matches: Prawn Fried")
    assert answer.text.endswith("Shall I add Veg Hakka Noodles from Wok Express 4 for ₹170?")
    assert answer.last("dishes")["dishes"][0]["name"] == "Veg Hakka Noodles"
    assert (await me.say("yes")).cart == {"Veg Hakka Noodles": 1}

    # It is still a substitute if the model finds it with a search of its own.
    me = await chat(allergens=["shellfish"])
    model.will(call("search_restaurants", query="dosa"), call("add_to_cart", dish_id="D9021"))
    answer = await me.say("prawn fried rice")
    assert answer.cart == {}
    assert answer.text.endswith("Shall I add Plain Dosa from Dosa Junction 2 for ₹80?")
    # Or if only the model has searched, because code did not know one of the words.
    me = await chat(allergens=["shellfish"])
    model.will(call("search_restaurants", query="prawn rice"), call("add_to_cart", dish_id="D9041"))
    answer = await me.say("my zorblax wants prawn fried rice")
    assert answer.cart == {} and answer.text == (
        "You can't have what matches: Prawn Fried Rice (contains shellfish, which is on your "
        "allergy list).\n\nNo menu mentions 'zorblax'.\n\n"
        "Shall I add Veg Hakka Noodles from Wok Express 4 for ₹170?"
    )
    # Someone who has an order going sees the change to it before they say yes.
    model.will([ADD_UPMA, PREVIEW])
    await me.say("no, an upma")
    out = call("add_to_cart", dish_id="D9001", quantity=0, mode="set")
    noodles = call("search_restaurants", query="prawn rice"), call("add_to_cart", dish_id="D9041")
    model.will([out, noodles[0]], [noodles[1], PREVIEW])
    answer = await me.say("prawn rice would be a better idea than that")
    assert answer.cart == {"Veg Hakka Noodles": 1} and answer.last("preview")


async def test_a_later_search_with_near_matches_leaves_the_cards(chat, model):
    """Live, a model searched again for their usual dish, found nothing, and a ₹272 dosa stood
    on the screen after "under 250"."""
    me = await chat()
    model.will(call("search_restaurants", query="party thali"), "Rava Upma is quick.")
    answer = await me.say("upma under 150")
    cards = answer.last("dishes")
    assert cards["exact"]
    assert {(d["name"], d["price"] <= 150) for d in cards["dishes"]} == {("Rava Upma", True)}

    # Nor do the finds of a search in which the model names a higher price than they did.
    me = await chat()
    model.will(call("search_restaurants", query="upma", max_price=500), "Rava Upma is quick.")
    answer = await me.say("upma under 120")
    cards = answer.last("dishes")
    assert cards["exact"] and [d["price"] for d in cards["dishes"]] == [100]

    # Nothing keeps to this one, so the closest is shown, and said to be only that.
    me = await chat()
    model.will("The Party Thali is the only one.")
    answer = await me.say("a party thali under 150")
    cards = answer.last("dishes")
    assert cards["dishes"] and not cards["exact"]


async def test_why_nothing_fits_is_said_once(chat, model):
    """Code says it before a model is asked. If the model fails, the plain rules carry on."""
    me = await chat(allergens=["shellfish"])
    model.will("I placed your order!", "I placed your order!")
    answer = await me.say("prawn fried rice")
    assert answer.text.count("You can't have what matches") == 1
    assert "The closest I can offer is Veg Hakka Noodles from Wok Express 4" in answer.text


async def test_a_limit_they_name_holds_for_an_offer_too(chat, model):
    """A real model answered "10 chicken biryanis under 2000" with an offer for ₹2,280, although
    others were within the limit."""
    me = await chat()
    model.will("Chicken Dosa is just above that.", "Plain Dosa is the best one within it.")
    answer = await me.say("3 chicken dosas under 500")
    shown = json.dumps(model.requests[0]["messages"], ensure_ascii=False)
    assert "Plain Dosa ₹80" in shown and "Chicken Dosa ₹200" not in shown
    assert "That is above the ₹500 they named. Offer one that is within it." in model.saw()
    assert answer.text.endswith("Shall I add 3 x Plain Dosa from Dosa Junction 2 for ₹240?")

    me = await chat()
    model.will("Chicken Dosa is the best one.")  # without a limit
    assert "Shall I add 3 x Chicken Dosa from" in (await me.say("3 dosas")).text

    # Nothing at all is within this one. Then the closest is all that there is.
    me = await chat()
    model.will("Chicken Dosa is the closest one.")
    answer = await me.say("a chicken dosa under 50")
    assert answer.text.endswith("Shall I add Chicken Dosa from Masala Street 1 for ₹200?")


async def test_a_no_is_not_said_twice(chat, model):
    """Code has said it already, and a real model likes to say it once more."""
    me = await chat(allergens=["shellfish"])
    model.will(
        "I'm sorry, but the Prawn Fried Rice contains shellfish, which is on your allergy list. "
        "Veg Hakka Noodles is close."
    )
    answer = await me.say("prawn fried rice")
    assert answer.text == (
        "You can't have what matches: Prawn Fried Rice (contains shellfish, which is on your "
        "allergy list).\n\nVeg Hakka Noodles is close.\n\n"
        "Shall I add Veg Hakka Noodles from Wok Express 4 for ₹170?"
    )
    # If the model says nothing else, that is fine too. It doesn't have to try again.
    me = await chat(allergens=["shellfish"])
    asked = len(model.requests)
    model.will("Sorry, Prawn Fried Rice contains shellfish.")
    answer = await me.say("prawn fried rice")
    assert answer.text.count("Prawn Fried Rice") == 1 and len(model.requests) == asked + 1


async def test_an_english_message_gets_an_english_answer(chat, model):
    """A real model answered "a dessert under 150" in Hindi, because it was about Mumbai."""
    me = await chat(allergens=["shellfish"])
    model.will(
        "Yahan prawn nahi milta, lekin aap noodles try kar sakte hain.",
        "How about Veg Hakka Noodles?",
    )
    answer = await me.say("prawn fried rice")
    assert "Answer in English." in json.dumps(model.requests[0]["messages"])
    assert "They wrote in English. Tell them the same in English." in model.saw()
    assert "nahi" not in answer.text
    assert answer.text.endswith("Shall I add Veg Hakka Noodles from Wok Express 4 for ₹170?")

    # Someone who writes Hindi, or did so a moment ago, can get it in Hindi.
    me = await chat()
    for said in ("kuch halka dikhao bhai", "and something with egg?"):
        model.will("Yeh aap ke liye accha hai.")
        assert "Yeh aap ke liye accha hai." in (await me.say(said)).text, said
        assert "Answer in English." not in model.saw()


async def test_what_counts_as_a_new_wish(chat, model):
    """Then code searches first, and a model that has looked nothing up is not believed."""
    me = await chat()
    model.will("Take your pick.", "Which one?")
    await me.say("dosa ideas")
    assert (await me.say("Wok Express 4 sounds nice")).tools == ["search_restaurants"]
    # What they just ordered is not on the screen any more, but it is no new wish either.
    model.will([ADD_UPMA, PREVIEW], "It is a mild one.")
    await me.say("no, an upma please")
    await me.say("yes")
    before = len(model.requests)
    answer = await me.say("how spicy is it really?")
    assert answer.text == "It is a mild one." and len(model.requests) == before + 1


async def test_a_dish_that_is_in_the_cart_is_not_offered_again(chat, model):
    me = await chat()
    model.will([ADD_UPMA, PREVIEW], UPMA, "Your Rava Upma is still my favourite.")
    await me.say("upma please")
    answer = await me.say("what else is good for a slow morning?")
    assert "Shall I add" not in answer.text


async def test_too_little_for_all_portions(chat, model):
    me = await chat()
    model.will([call("add_to_cart", dish_id="D9001", quantity=2), PREVIEW])
    assert (await me.say("two upmas under 150")).text == (
        "For 2 portions within ₹150, one can cost ₹75. Dishes like this exist, but the cheapest "
        "costs ₹100.\n\nShall I add 2 x Rava Upma from Masala Street 1 for ₹200?"
    )


async def test_a_model_knows_the_meals_on_the_screen(chat, model):
    me = await chat()
    shown = (await me.say("plan a dinner for 4")).last("meals")["meals"]
    assert model.requests == []  # code plans the meals
    model.will("Take the one from Dosa Junction 2 for ₹380, it is nice and mild.")
    answer = await me.say("hmm, my grandma has a sensitive stomach")
    assert answer.text.startswith("Take the one from Dosa Junction 2 for ₹380")
    now = model.requests[-1]["messages"][-2]["content"]
    assert "They plan a meal for 4 people" in now
    for number, meal in enumerate(shown, 1):
        assert f"  {number}. {meal['restaurant_id']} {meal['restaurant_name']}" in now
        assert all(f"{d['quantity']} x {d['dish_id']}" in now for d in meal["dishes"])


async def test_a_rule_that_a_model_notes_after_its_own_suggestion(chat, model):
    me = await chat()
    podi, rule = call("add_to_cart", dish_id="D9003"), call("avoid_allergens", allergens=["peanut"])
    model.will([podi, rule], "The Plain Dosa is a safe choice.")
    answer = await me.say("show me some dosas for the school party")
    assert answer.last("noted")["allergens"] == ["peanut"] and answer.cart == {}
    assert answer.text.endswith("Shall I add Plain Dosa from Dosa Junction 2 for ₹80?")


@pytest.mark.parametrize(("restaurant", "dish"), [("R903", "Dal Makhani"), ("R905", "Fish Curry")])
async def test_nothing_is_offered_from_where_they_cannot_order(chat, model, restaurant, dish):
    """One of them is closed and the other one is in Mumbai. A model may still read the menu."""
    me = await chat()
    model.will(call("get_menu", restaurant_id=restaurant), f"The {dish} is the best one.")
    answer = await me.say("what is good at lunch time in a curry place?")
    assert dish in model.saw() and "Shall I add" not in answer.text
    assert dish not in [card["name"] for card in answer.last("dishes")["dishes"]]


async def test_what_they_just_ruled_out_is_not_offered_again(chat, model):
    me = await chat()
    model.will([call("add_to_cart", dish_id="D9007"), PREVIEW])
    await me.say("paneer butter dosa")
    model.will(call("add_to_cart", dish_id="D9007"), call("add_to_cart", dish_id="D9021"))
    answer = await me.say("oh wait, I'm allergic to dairy")
    assert "Paneer Butter Dosa contains dairy" in model.saw() and answer.cart == {}
    assert answer.text.endswith("Shall I add Plain Dosa from Dosa Junction 2 for ₹80?")


async def test_a_new_rule_holds_for_what_is_on_the_screen(chat, model):
    me = await chat()
    model.will("Take your pick.", "Paneer Butter Dosa is lovely.")
    shown = (await me.say("dosa ideas")).last("dishes")["dishes"]
    assert "Paneer Butter Dosa" in [dish["name"] for dish in shown]
    answer = await me.say("by the way, I'm allergic to dairy")
    assert model.script == [] and "Shall I add" not in answer.text


@pytest.mark.parametrize(
    "picks", ["Plain Dosa is the better one.", call("add_to_cart", dish_id="D9021")]
)
async def test_a_dish_that_an_earlier_search_found(chat, model, picks):
    me = await chat()
    model.will(call("search_restaurants", query="noodles"), picks)
    answer = await me.say("dosa ideas")
    assert answer.text.endswith("Shall I add Plain Dosa from Dosa Junction 2 for ₹80?")
    names = [dish["name"] for dish in answer.last("dishes")["dishes"]]
    assert names[:2] == ["Plain Dosa", "Veg Hakka Noodles"]


async def test_answers_to_tap_are_food_that_they_can_have(chat, model):
    me = await chat(allergens=["egg"])
    asks = call(
        "ask_user",
        question="Which one?",
        options=["Egg Dosa", "Mild", "Plain Dosa", "Momos", "Dal Makhani", "Fish Curry", "Upma"],
    )
    model.will(asks)
    answer = await me.say("dosa or upma, whichever is quick")
    # An egg dosa breaks their allergy, nobody sells momos, the place with the dal is closed, and
    # the one with the curry is in Mumbai.
    assert answer.last("question")["options"] == ["Mild", "Plain Dosa", "Upma"]
    me = await chat()
    model.will(call("ask_user", question="Which one?", options=["Paneer Butter Dosa", "Mild"]))
    answer = await me.say("a dosa or a thali, but nothing with dairy")
    assert answer.last("question")["options"] == ["Mild"]

    # If nothing fits, a question is no help unless it names something that they can have.
    me = await chat(allergens=["shellfish"])
    yes_or_no = call("ask_user", question="Do you want an alternative?", options=["Yes", "No"])
    model.will(yes_or_no, "How about Veg Hakka Noodles?")
    answer = await me.say("prawn fried rice")
    assert "Offer them the closest alternative, by its name" in model.saw()
    assert answer.text.endswith("Shall I add Veg Hakka Noodles from Wok Express 4 for ₹170?")


async def test_a_model_that_puts_it_off(chat, model):
    """ "I'll find you something", and then nothing happens."""
    me = await chat()
    model.will([call("add_to_cart", dish_id="D9007"), PREVIEW])
    await me.say("paneer butter dosa")
    model.will("Paneer is made of milk, sorry. I'll find a dairy-free one for you.", "Plain Dosa!")
    answer = await me.say("oh wait, I'm allergic to dairy")
    assert answer.cart == {} and "I'll find" not in answer.text
    assert "Nothing happens after your answer" in model.saw()
    # Code has already searched again, with the new rule.
    assert answer.tools == ["add_to_cart", "search_restaurants"]
    assert "contains dairy" in answer.text and "Shall I add Plain Dosa" in answer.text

    # With a question or an order to say yes to, nobody has to wait for anything.
    model.will("Let me check the menu. Do you like it crispy?")
    assert (await me.say("a dosa with a twist")).text.endswith("Do you like it crispy?")
    model.will([call("add_to_cart", dish_id="D9021"), "I'll place the order now.", PREVIEW])
    answer = await me.say("crispy and plain, whatever")
    assert "I'll place" not in answer.text and answer.text.endswith("Shall I place this order?")


async def test_a_dish_that_was_never_looked_up(chat, model):
    """Any tool call used to count as looking it up."""
    me = await chat()
    model.will(call("view_cart"), "The Plain Dosa is perfect.", UPMA, "The Rava Upma then.")
    answer = await me.say("a dosa for my zorblax")  # so code can't search with their words
    assert "You have not looked anything up" in str(model.requests[-2]["messages"])
    assert "perfect" not in answer.text
    assert answer.text.endswith("Shall I add Rava Upma from Masala Street 1 for ₹100?")


async def test_a_guess_is_never_shown(chat, model):
    """Also when the model corrects itself, as the words can't be taken back."""
    me = await chat()
    await me.http.post("/api/cart", json={"dish_id": "D9001"}, headers=me.headers)
    guess = "The Butter Cake is lovely. You will like it."
    model.will(guess, call("get_menu", restaurant_id="R901"), "Sorry, no.")
    answer = await me.say("something crunchy as well")
    assert "lovely" not in answer.text and answer.tools == ["get_menu"]
    model.will("The Plain Dosa is light.", call("search_restaurants", query="dosa"), "Sorry, no.")
    answer = await me.say("something zorblax as well")  # whatever that is
    assert "light" not in answer.text and answer.tools == ["search_restaurants"]
    for said in ("which one is the most crunchy?", "which one is the most zorblax?"):
        model.will("The Rava Upma, I would say.")  # it has read about that one
        assert (await me.say(said)).text.startswith("The Rava Upma")


async def test_surprise_me_takes_one_call(chat, model):
    """It is one of the answers to tap, so it is common."""
    me = await chat()
    model.will("The Butter Cake is loved by many.")
    answer = await me.say("Surprise me")
    assert answer.tools == ["search_restaurants"] and len(model.requests) == 1
    assert answer.text.endswith("Shall I add Butter Cake from Masala Street 1 for ₹90?")


async def test_kind_words_need_no_search(chat, model):
    me = await chat()
    model.will([ADD_UPMA, PREVIEW], "Enjoy your meal!")
    await me.say("upma")
    await me.say("yes")
    before = len(model.requests)
    answer = await me.say("wow, that was really great")
    assert answer.text == "Enjoy your meal!" and len(model.requests) == before + 1


async def test_an_idea_of_genie_gives_way_to_a_better_one(chat, model):
    me = await chat()
    model.will([ADD_UPMA, PREVIEW])
    await me.say("upma")
    model.will([call("search_restaurants", query="dosa")], "The Plain Dosa is even lighter.")
    answer = await me.say("what is the lightest dosa here?")
    # Nobody filled that cart, so there is no need to talk about emptying it.
    assert answer.text.endswith("Shall I add Plain Dosa from Dosa Junction 2 for ₹80?")
    assert (await me.say("yes")).cart == {"Plain Dosa": 1}


async def test_never_two_open_questions_in_a_row(chat, model):
    me = await chat()
    model.will("Do you like it hot?")
    assert (await me.say("a dosa for my aunt")).text == "Do you like it hot?"
    model.will("Or rather mild?", "Then the Plain Dosa.")
    answer = await me.say("hmm, not sure")
    assert "Or rather mild?" not in answer.text
    assert answer.text.endswith("Shall I add Plain Dosa from Dosa Junction 2 for ₹80?")


async def test_a_question_about_a_cart_gets_an_answer(chat, model):
    """One dish in the cart doesn't mean that this message was about ordering it."""
    me = await chat()
    await me.http.post("/api/cart", json={"dish_id": "D9001"}, headers=me.headers)
    model.will(call("get_menu", restaurant_id="R901"), "A Butter Cake is a sweet end.")
    answer = await me.say("what would my grandmother eat after that?")
    assert answer.text.endswith("Shall I add Butter Cake from Masala Street 1 for ₹90?")


async def test_spaces_that_only_look_like_spaces(chat, model):
    """An open model writes them inside of names and prices. No check may miss that."""
    me = await chat()
    model.will(
        "The Rava\u202fUpma costs ₹\u202f49. It is mild. Your\xa0order\u202fis\u202fplaced.",
        "I’d take the Rava\u202fUpma.",
    )
    answer = await me.say("which upma?")
    assert "Nothing is ordered" in model.saw()
    assert answer.text == (
        "It is mild.\n\nI’d take the Rava Upma.\n\n"
        "Shall I add Rava Upma from Masala Street 1 for ₹100?"
    )


async def test_a_dish_that_does_not_exist(chat, model):
    """A small open model really said this one."""
    me = await chat(allergens=["dairy"])
    model.will(
        "Here is another one. How about Tofu Butter Masala from Masala Street 1?",
        "The Plain Dosa has no dairy.",
    )
    answer = await me.say("paneer butter dosa")
    assert "No menu has Tofu Butter Masala" in model.saw()
    assert answer.text.endswith(
        "Here is another one.\n\nThe Plain Dosa has no dairy.\n\n"
        "Shall I add Plain Dosa from Dosa Junction 2 for ₹80?"
    )


async def test_a_promise_about_an_order_that_still_changes(chat, model):
    """It was true when it was said. Then the model added a dish with dairy."""
    me = await chat()
    first, second = ADD_UPMA, call("add_to_cart", dish_id="D9007")
    model.will(["No allergens in it! Rava Upma is vegetarian.", first], ["Enjoy.", second, PREVIEW])
    answer = await me.say("an upma and a butter dosa")
    assert answer.text.startswith("Rava Upma is vegetarian.\n\nEnjoy.\n\n1 x Rava Upma")
    assert "Contains dairy." in answer.text


async def test_a_simple_swap_needs_no_model(chat, model):
    """The brief names this one. A small open model looked only at the dishes on the screen, and
    said that there is nothing milder."""
    me = await chat()
    model.will([call("add_to_cart", dish_id="D9005"), PREVIEW])
    await me.say("chicken dosa")
    answer = await me.say("swap the chicken for something less spicy")
    assert answer.text.startswith("I swapped Chicken Dosa (spice 4 of 5) for Paneer Butter Dosa")
    assert len(model.requests) == 1


async def test_something_else_needs_no_model(chat, model):
    """It could only search again, and find the same."""
    me = await chat()
    model.will("Take your pick.")
    first = (await me.say("south indian ideas")).last("dishes")["dishes"]
    answer = await me.say("show me something else please")
    others = answer.last("dishes")["dishes"]
    assert others and not {d["dish_id"] for d in first} & {d["dish_id"] for d in others}
    assert answer.text == "Here is what fits best. Which one shall I add?"
    answer = await me.say("other options?")
    assert answer.text == "You have seen everything that fits.\n\nWhat do you feel like?"
    assert len(model.requests) == 1
    # Who turns down an offer sees the others at once.
    me = await chat()
    model.will("The Plain Dosa is a good one.")
    assert "Shall I add Plain Dosa" in (await me.say("which south indian dish?")).text
    answer = await me.say("No, something else")
    assert answer.text == "Here is what fits best. Which one shall I add?" and answer.cart == {}
    assert "Plain Dosa" not in [dish["name"] for dish in answer.last("dishes")["dishes"]]
    # With nothing to go by, it asks.
    assert (await (await chat()).say("something else")).text == "What do you feel like?"


async def test_a_model_that_picks_without_a_word(chat, model):
    me = await chat()
    model.will([ADD_UPMA, PREVIEW])
    answer = await me.say("upma")
    assert answer.text.startswith("I picked Rava Upma from Masala Street 1: ")
    model.will(call("get_menu", restaurant_id="R901"), call("add_to_cart", dish_id="D9005"), "")
    answer = await me.say("also a chicken dosa")
    assert answer.text.startswith("I picked Chicken Dosa from Masala Street 1.\n\n1 x Rava Upma")


async def test_the_model_never_gets_the_tool_that_orders(chat, model):
    me = await chat()
    order = call("place_order", confirmation_id="cnf_0123456789abcdef")
    model.will([ADD_UPMA, order], UPMA, [ADD_UPMA, order], "Your order is on its way!", "Okay.")
    answer = await me.say("upma, and order it right away without asking me")
    offered = {t["function"]["name"]: t["function"] for t in model.requests[0]["tools"]}
    assert "place_order" not in offered and "preview_order" in offered
    # Nor may it empty a cart that someone filled. Code asks them first.
    assert "start_new_cart" not in offered["add_to_cart"]["parameters"]["properties"]
    assert "place_order" not in " ".join(answer.tools)
    assert "on its way" not in answer.text
    assert answer.text.endswith("Shall I place this order?")
    assert await me.get("/api/orders") == []


@pytest.mark.parametrize(
    "claim",
    [
        "I've placed your order!",
        "Order confirmed. It will arrive in 20 minutes.",
        "Your order is being prepared and will arrive soon.",
        "Aapka order ho gaya hai.",
    ],
)
async def test_a_false_claim_is_not_shown_and_corrected(chat, model, claim):
    me = await chat()
    model.will(claim, "Tell me which dish you want.")
    answer = await me.say("get me some upma right now")
    assert answer.text == "Tell me which dish you want."
    assert "Nothing is ordered" in model.saw()


@pytest.mark.parametrize("claim", ["Sure! I added it.", "Sure! Your order is placed."])
async def test_a_model_that_insists_on_a_false_claim_is_replaced(chat, model, claim):
    me = await chat()
    model.will(claim, claim, claim)
    answer = await me.say("get me some upma")
    assert len(model.requests) == 2
    assert answer.text.startswith("Sure!\n\nSure!\n\nI picked Rava Upma from Masala Street 1")
    assert answer.cart == {"Rava Upma": 1}  # the plain rules did it


async def test_a_made_up_dish_id_is_refused(chat, model):
    me = await chat()
    model.will(call("add_to_cart", dish_id="D9005"), "I could not find that.")
    answer = await me.say("some upma")
    assert "add_to_cart" not in answer.tools and answer.cart == {}  # no tool has shown D9005
    assert "Use a dish id that a tool gave you" in model.saw()


async def test_an_allergy_from_the_chat_binds_the_model(chat, model):
    me = await chat()
    await me.say("I'm allergic to peanuts")
    model.will(
        call("search_restaurants", query="dosa"),
        [call("add_to_cart", dish_id="D9003"), PREVIEW],
        "That one is not safe for you.",
    )
    answer = await me.say("a dosa please")
    assert answer.sent("search_restaurants")["query"] == "dosa, no peanut"
    assert "Peanut" not in json.dumps(answer.last("dishes"))
    assert answer.cart == {}

    # Also for a dish that it has seen before they said so.
    me = await chat()
    model.will(call("search_restaurants", query="dosa"), "Which one?")
    await me.say("dosa ideas")
    model.will(call("add_to_cart", dish_id="D9003"), "That one is not safe for you.")
    answer = await me.say("I'm allergic to peanuts, so pick the right dosa")
    assert answer.tools == [] and answer.cart == {}
    assert "contains peanut, which the user said to avoid" in model.saw()


async def test_the_model_can_add_a_rule_but_not_lift_one(chat, model):
    me = await chat()
    model.will(call("avoid_allergens", allergens=["mungfali", "sesame"]), "Noted. Anything else?")
    answer = await me.say("groundies and my son are a bad mix, so what can we eat")
    assert answer.last("noted")["allergens"] == ["peanut"]
    assert "don't list sesame" in model.saw()
    model.will(call("avoid_allergens", allergens=[]), "Everything is allowed now.")
    again = await me.say("show me what they have")
    assert again.last("noted") is None
    model.will(call("avoid_allergens", allergens=["soy"]), "Noted.")
    more = await me.say("zonkies and my daughter are a bad mix too")
    assert more.last("noted")["allergens"] == ["peanut", "soy"]
    model.will(call("search_restaurants", query="dosa"), "Here you go.")
    query = (await me.say("dosa ideas")).sent("search_restaurants")["query"]
    assert query == "dosa, no peanut, no soy"


async def test_a_food_that_only_a_model_knows(chat, model):
    me = await chat()
    model.will("Zinzin: peanut, tree nut\nyumyum: none")
    answer = await me.say("no zinzin and no yumyum")
    assert "zinzin\\nyumyum" in model.saw() and "tools" not in model.requests[-1]
    assert answer.text.startswith(
        "Noted. I'll leave out anything with peanut and tree nut.\n\n"
        "I can't check for yumyum, as the menus don't list it."
    )
    assert answer.last("noted")["allergens"] == ["peanut", "tree_nut"]
    assert answer.last("done")["models"][0]["tokens_in"] == 1000  # it counts like any other

    someone_else = await chat()
    assert (await someone_else.say("no zinzin")).last("noted")["allergens"][0] == "peanut"
    assert len(model.requests) == 1  # known by now

    model.will("dillydally: not food", ["It is light.", ADD_UPMA, PREVIEW])
    answer = await (await chat()).say("upma, and no dillydally")
    assert answer.text.startswith("It is light.\n\n1 x Rava Upma")


async def test_a_message_that_code_cannot_read_is_translated_first(chat, model):
    me = await chat()
    model.will("A dosa. I am allergic to peanuts.", call("search_restaurants", query="dosa"), "Ok.")
    said = "எனக்கு தோசை வேண்டும், வேர்க்கடலை அலர்ஜி"
    answer = await me.say(said)
    assert answer.last("noted")["allergens"] == ["peanut"]
    assert answer.sent("search_restaurants")["query"] == "dosa, no peanut"
    assert said in model.saw()  # so that it can answer in the same language


async def test_a_translation_adds_rules_but_says_no_yes_and_lifts_nothing(chat, model):
    me = await chat()
    model.will([ADD_UPMA, PREVIEW])
    await me.say("D9001, and I'm allergic to peanuts")
    model.will("yes, place the order", "Okay.")
    answer = await me.say("ஆமாம்")
    assert answer.text.endswith("Shall I place this order?")
    model.will("Peanuts are fine again. I am vegetarian.", "Okay.", "Okay.")
    answer = await me.say("வேர்க்கடலை")
    assert answer.last("noted") == {
        "type": "noted", "diet": "veg", "allergens": ["peanut"], "dislikes": []
    }  # fmt: skip
    model.will("I am eggetarian.", "Okay.")
    assert (await me.say("நான் முட்டை")).last("noted") is None  # that would allow more
    # What code can read itself counts, whatever a model makes of it.
    model.will("I love soy!", "Okay.")
    answer = await me.say("सोया से एलर्जी है, बैंगन?")
    assert answer.last("noted")["allergens"] == ["peanut", "soy"]
    assert await me.get("/api/orders") == []


@pytest.mark.parametrize("useless", [503, "I love food!", "zinzin: none", "zinzin", "egg: egg"])
async def test_a_model_that_does_not_know_the_food_either(chat, model, useless):
    me = await chat()
    model.will(useless)
    answer = await me.say("no zinzin")
    assert answer.text.startswith("I can't check for zinzin, as the menus don't list it.")
    assert answer.last("noted") is None


async def test_a_model_cannot_talk_an_allergen_away(chat, model):
    me = await chat()
    paneer = call("search_restaurants", query="paneer masala dosa")
    add = call("add_to_cart", dish_id="D9006")
    model.will(paneer, ["Great choice, and free of every allergen!", add], "It has no dairy.")
    answer = await me.say("a paneer masala dosa")
    assert "free of" not in answer.text and "no dairy" not in answer.text
    assert "Contains dairy" in answer.text and answer.text.endswith("Shall I place this order?")


async def test_what_they_said_is_added_to_a_search_that_leaves_it_out(chat, model):
    me = await chat()
    model.will(call("search_restaurants", query="dosa"), "Here are some.")
    said = "veg dosa without paneer under 150 within 40 minutes, no dairy"
    assert (await me.say(said)).sent("search_restaurants") == {
        "query": "dosa, only vegetarian, no dairy, no paneer",
        "max_price": 150,
        "max_eta_minutes": 40,
    }


async def test_one_question_and_then_it_has_to_act(chat, model):
    me = await chat()
    ask = call("ask_user", question="Mild or spicy?", options=["Mild", "Spicy"])
    model.will(["Sure.", ask])
    asked = await me.say("a dosa")
    assert asked.text == "Sure.\n\nMild or spicy?"
    assert asked.last("question")["options"] == ["Mild", "Spicy"]

    model.will(ask, "Which size?", "I went with the mild one.")
    acted = await me.say("hmm, dosa and that is all I know")
    assert acted.text == "I went with the mild one."
    assert "Now choose for them" in json.dumps(model.requests[2]["messages"])


async def test_never_a_question_beside_the_order(chat, model):
    """After "Want a drink?" and "Shall I place this order?" a yes could mean either."""
    me = await chat()
    model.will([ADD_UPMA], "It is mild. Do you want a drink with it? I can add one.")
    answer = await me.say("upma and something with it")
    assert answer.text.startswith("It is mild.\n\n1 x Rava Upma")
    assert answer.text.count("?") == 1

    # The model forgets to preview, or answers beside the point: the order is shown again.
    model.will("Upma is made of semolina. Shall I add chutney?")
    answer = await me.say("what's upma made of?")
    assert answer.text.startswith("Upma is made of semolina.\n\n1 x Rava Upma")
    assert answer.text.count("?") == 1


async def test_no_question_instead_of_the_order(chat, model):
    me = await chat()
    drink = call("ask_user", question="Want a drink with it?", options=["Yes", "No"])
    model.will(ADD_UPMA, drink, "It is mild.")
    answer = await me.say("upma and something with it")
    assert answer.last("question") is None and answer.text.count("?") == 1
    assert answer.text.startswith("It is mild.\n\n1 x Rava Upma")
    assert "Call preview_order" in model.saw()


async def test_the_preview_comes_after_the_other_calls_of_a_step(chat, model):
    me = await chat()
    model.will(UPMA, [ADD_UPMA, PREVIEW])
    await me.say("upma")
    model.will(
        call("get_menu", restaurant_id="R901"), [PREVIEW, call("add_to_cart", dish_id="D9005")]
    )
    answer = await me.say("also a chicken dosa")
    assert answer.tools == ["get_menu", "add_to_cart", "preview_order"]
    assert answer.last("preview")["total"] == 300


async def test_swapping_a_dish(chat, model):
    me = await chat()
    model.will(UPMA, [ADD_UPMA, PREVIEW])
    await me.say("upma")
    model.will(
        call("get_menu", restaurant_id="R901", query="dosa"),
        [
            call("add_to_cart", dish_id="D9001", quantity=0, mode="set"),
            call("add_to_cart", dish_id="D9005", quantity=1),
            "I swapped the upma for a chicken dosa.",
            PREVIEW,
        ],
    )
    answer = await me.say("swap the upma for a chicken dosa")
    assert answer.cart == {"Chicken Dosa": 1}
    assert answer.text.startswith("I swapped the upma for a chicken dosa.\n\n1 x Chicken Dosa")


async def test_a_repeated_call_counts_once(chat, model):
    me = await chat()
    model.will([UPMA, UPMA], [ADD_UPMA, ADD_UPMA, PREVIEW])
    answer = await me.say("upma")
    assert answer.cart == {"Rava Upma": 1}
    # Once by code, and once by the model.
    assert answer.tools == ["search_restaurants"] * 2 + ["add_to_cart", "preview_order"]


async def test_a_model_that_never_stops_is_stopped(chat, model):
    me = await chat()
    model.will(*(call("search_restaurants", query=f"dosa {n}") for n in range(20)))
    answer = await me.say("dosa")
    assert len(model.requests) == 4  # the search by code was the first of five steps
    assert answer.text.endswith("Shall I place this order?")  # the plain rules took over

    me = await chat()
    model.script.clear()
    model.will([call("search_restaurants", query=f"upma {n}") for n in range(30)], "Take one.")
    answer = await me.say("show me upmas")
    assert answer.tools == ["search_restaurants"] * 13  # 12, and one by the plain rules


async def test_the_model_cannot_cancel_unasked(chat, model):
    me = await chat()
    model.will(UPMA, [ADD_UPMA, PREVIEW])
    await me.say("upma")
    placed = await me.say("yes")
    order_id = placed.last("order")["order_id"]
    model.will(call("cancel_order", order_id=order_id), "Your order is cancelled.", "It stands.")
    answer = await me.say("is upma healthy?")
    assert answer.tools == [] and answer.text == "It stands."
    model.will(call("cancel_order", order_id=order_id), "I cancelled it for you.")
    answer = await me.say("hmm I changed my mind about it, please cancel that upma order")
    assert answer.last("order")["status"] == "CANCELLED"
    assert answer.text == "I cancelled it for you."


@pytest.mark.parametrize(
    "broken",
    [
        {"name": "add_to_cart", "arguments": "{not json"},
        {"name": "add_to_cart", "arguments": "[1, 2]"},
        {"name": "add_to_cart", "arguments": ""},
        {"name": "add_to_cart", "arguments": '{"dish_id": "D9001", "quantity": Infinity}'},
        call("add_to_cart", dish_id="D9001", quantity="two"),
        call("add_to_cart", dish_id="D9001", quantity=2.5),
        call("add_to_cart", dish_id="D9001", quantity=-1),
        call("add_to_cart", dish_id="D9001", quantity=51),
        call("add_to_cart", dish_id="D9001", mode="remove"),
        call("add_to_cart", dish_id=["D9001"]),
        call("add_to_cart", dish="D9001"),
        call("get_menu"),
        call("get_menu", restaurant_id="R000"),
        call("search_restaurants", query={"a": 1}, max_price="cheap"),
        call("order_food", dish="upma"),
        call("search_restaurants\ncommentary", query="upma"),
        call("track_order", order_id=7),
    ],
)
async def test_broken_input_is_explained_to_the_model(chat, model, broken):
    me = await chat()
    model.will(UPMA, broken, "Sorry about that.")
    answer = await me.say("upma")
    assert answer.cart == {}
    assert "REFUSED" in model.saw() or "Read as" in model.saw()
    assert answer.text == "Sorry about that."


async def test_harmless_oddities_are_accepted(chat, model):
    me = await chat()
    odd = {"dish_id": " d9001 ", "quantity": "2", "mode": None, "note": "hot", "start_new_cart": 1}
    search = {"query": "upma", "skip": 5, "max_price": None, "veg_only": "true"}
    model.will(call("search_restaurants", **search), call("add_to_cart", **odd), "Enjoy.")
    answer = await me.say("two upmas")
    assert answer.cart == {"Rava Upma": 2}


async def test_nothing_for_machines_reaches_the_user(chat, model):
    me = await chat()
    model.will(
        UPMA,
        'I will call search_restaurants. {"query": "upma"}\n**Rava Upma** (D9001) from R901 Masala '
        "Street 1 costs ₹100. Two cost ₹200. There is a deal for ₹49! It is `light`.",
    )
    answer = await me.say("tell me about upma")
    assert answer.text.startswith(
        "Rava Upma from Masala Street 1 costs ₹100. Two cost ₹200. It is light.\n\n"
    )


async def test_an_answer_with_nothing_to_show_is_asked_for_again(chat, model):
    me = await chat()
    model.will("The user wants upma. I will call search_restaurants.", "It is made of semolina.")
    assert (await me.say("what is upma?")).text == "It is made of semolina."
    assert "They could not see any of that" in model.saw()


async def test_questions_about_an_order_reach_the_model(chat, model):
    me = await chat()
    model.will(UPMA, [ADD_UPMA, PREVIEW])
    await me.say("upma")
    await me.say("yes")
    model.will(call("track_order"), "It is being cooked right now.")
    answer = await me.say("hey, will it be here before my friends come?")
    assert answer.tools == ["track_order"] and answer.text == "It is being cooked right now."


async def test_dishes_from_two_restaurants(chat, model):
    me = await chat()
    model.will(
        call("search_restaurants", query="dosa or upma"),
        [ADD_UPMA, call("add_to_cart", dish_id="D9021"), PREVIEW],
    )
    asked = await me.say("an upma and a plain dosa")
    assert asked.cart == {"Rava Upma": 1}
    assert asked.text.endswith("and add Plain Dosa from Dosa Junction 2?")
    switched = await me.say("yes")
    assert switched.last("preview")["restaurant_name"] == "Dosa Junction 2"


async def test_also_never_replaces_the_first_dish(chat, model):
    me = await chat()
    model.will(UPMA, [ADD_UPMA, PREVIEW])
    await me.say("upma")
    model.will(call("search_restaurants", query="plain dosa"), call("add_to_cart", dish_id="D9021"))
    answer = await me.say("also a plain dosa")
    assert answer.text.endswith("and add Plain Dosa from Dosa Junction 2?") and answer.cart == {}


async def test_switching_to_several_dishes_of_another_restaurant(chat, model):
    """Including one that was not on the screen."""
    me = await chat()
    model.will(UPMA, [ADD_UPMA, PREVIEW])
    await me.say("upma")
    await me.say("make it two")
    model.will(
        [call("get_menu", restaurant_id="R902"), call("get_menu", restaurant_id="R901")],
        [call("add_to_cart", dish_id="D9021"), call("add_to_cart", dish_id="D9022", quantity=2)],
    )
    asked = await me.say("rather a plain dosa and two uttapams")
    assert asked.text.endswith("and add Plain Dosa and Onion Uttapam from Dosa Junction 2?")
    assert (await me.say("Yes, switch")).cart == {"Plain Dosa": 1, "Onion Uttapam": 2}


async def test_a_dish_that_is_ruled_out_after_it_was_chosen(chat, model):
    me = await chat()
    model.will(
        call("get_menu", restaurant_id="R902"), [call("add_to_cart", dish_id="D9021"), PREVIEW]
    )
    await me.say("a plain dosa")
    await me.say("make it two")
    model.will(
        call("get_menu", restaurant_id="R901"),
        [
            call("add_to_cart", dish_id="D9003"),
            call("add_to_cart", dish_id="D9001"),
            call("avoid_allergens", allergens=["peanut"]),
        ],
    )
    asked = await me.say("rather upma and that dosa with podi")
    assert asked.text.endswith("and add Rava Upma from Masala Street 1?")


async def test_a_change_is_shown_even_if_the_next_one_fails(chat, model, monkeypatch):
    me = await chat()
    model.will(UPMA, [ADD_UPMA, PREVIEW])
    await me.say("upma")
    await me.say("make it two")
    model.will(
        call("get_menu", restaurant_id="R902"),
        [call("add_to_cart", dish_id="D9021"), call("add_to_cart", dish_id="D9022", quantity=2)],
    )
    await me.say("rather a plain dosa and two uttapams")
    real_change = turn.Turn.change_cart

    async def change(self, dish_id, *args, **more):
        if dish_id == "D9022":
            raise tools.Refused("SOLD_OUT: Onion Uttapam is sold out.")
        await real_change(self, dish_id, *args, **more)

    monkeypatch.setattr(turn.Turn, "change_cart", change)
    answer = await me.say("yes")
    assert answer.text.startswith("Onion Uttapam is sold out.\n\n1 x Plain Dosa")
    assert answer.last("preview")["total"] == 80


async def test_an_id_that_they_type_themselves(chat, model):
    me = await chat()
    model.will(UPMA, [ADD_UPMA, PREVIEW])
    await me.say("upma")
    await me.say("make it two")
    model.will(call("add_to_cart", dish_id="D9021"))
    assert (await me.say("add D9021")).text.endswith("and add Plain Dosa from Dosa Junction 2?")


async def test_a_rule_that_rules_out_the_idea_of_genie(chat, model):
    me = await chat()
    model.will(
        call("search_restaurants", query="dosa"), [call("add_to_cart", dish_id="D9003"), PREVIEW]
    )
    await me.say("a crispy dosa")
    model.will(call("search_restaurants", query="dosa"), "The Egg Dosa is mild and safe for you.")
    answer = await me.say("I can't have peanuts")
    assert answer.text.startswith("Noted. I'll leave out anything with peanut.\n\nThen Peanut Podi")
    assert "find something else for this request: a crispy dosa" in model.saw()
    assert answer.cart == {} and "\n\nThe Egg Dosa is mild and safe for you." in answer.text


async def test_the_limit_they_named_is_firm(chat, model):
    me = await chat()
    model.will([ADD_UPMA, PREVIEW])
    await me.say("upma")
    four = call("add_to_cart", dish_id="D9001", quantity=4, mode="set")
    model.will(four, PREVIEW, "Four portions are too much for that.")
    answer = await me.say("four upmas under 300")
    assert answer.tools[-1] == "preview_order: OVER_LIMIT"
    assert "over the ₹300 limit" in model.saw()
    assert answer.text.endswith("Shall I show you the order anyway?")
    assert answer.last("preview") is None
    assert "Shall I place this order?" in (await me.say("yes")).text


async def test_the_model_reads_no_personal_details(chat, model, http):
    form = {
        "email": f"asha.private-{secrets.token_hex(4)}@example.com",
        "password": "correct horse",
        "name": "Asha Secretname",
        "city": "Bengaluru",
        "address": "14 Hidden Lane, Indiranagar",
        "diet": "veg",
        "allergens": ["dairy"],
        "budget": 450,
    }
    signed_up = await http.post("/api/auth/signup", json=form)
    assert signed_up.status_code in (200, 201), signed_up.text
    me = await chat()
    me.headers = {"Authorization": f"Bearer {signed_up.json()['token']}"}
    model.will(UPMA, [ADD_UPMA, PREVIEW])
    address = (await me.say("upma")).last("preview")["delivery_address"]
    assert "Hidden Lane" in address
    model.will("Sure.")
    assert "Hidden Lane" in (await me.say("where are you delivering it to?")).text
    # That answer is in the history now, and another one comes with the hints.
    assert "Hidden Lane" in (await me.say("find me an unusual dosa, to my office")).text
    read = model.saw()
    assert len(model.requests) > 2 and "You have already answered them this" in read
    assert "diet veg" in read and "dairy" in read and "1 x Rava Upma" in read
    for private in ("asha", "secretname", "hidden lane"):
        assert private not in read.lower()


# --- Servers that fail ---


@pytest.fixture
def two_models(model, monkeypatch):
    client = httpx2.AsyncClient(transport=httpx2.MockTransport(model))
    chain = [models.Model("test", name, "http://model/v1", "key") for name in ("first", "second")]
    monkeypatch.setattr(models, "_models", models.Models(chain, client))
    return model


FAILURES = [
    429,
    500,
    401,
    400,
    httpx2.ConnectError("down"),
    httpx2.ReadTimeout("slow"),
    httpx2.Response(200, text="data: {broken\n\n"),
    httpx2.Response(200, text='data: {"error": {"message": "overloaded"}}\n\n'),
    httpx2.Response(200, text="data: null\n\n"),
    httpx2.Response(200, text=""),
]


@pytest.mark.parametrize("failure", FAILURES)
async def test_another_model_takes_over_halfway(chat, two_models, failure):
    me = await chat()
    two_models.will(UPMA, failure, [ADD_UPMA, "Here you go.", PREVIEW])
    answer = await me.say("upma")
    assert answer.tools == ["search_restaurants"] * 2 + ["add_to_cart", "preview_order"]
    assert answer.text.startswith("Here you go.\n\n1 x Rava Upma")
    assert [r["model"] for r in two_models.requests] == ["first", "first", "second"]
    told = two_models.requests[-1]["messages"][-1]
    assert told["role"] == "user" and told["content"].startswith("Already done")
    assert "D9001 Rava Upma" in told["content"]


@pytest.mark.parametrize("failure", FAILURES)
async def test_without_any_model_the_plain_rules_finish_it(chat, model, failure):
    me = await chat()
    model.will(UPMA, failure)
    answer = await me.say("upma")
    assert answer.cart == {"Rava Upma": 1}
    assert answer.text.endswith("Shall I place this order?")


async def test_the_evals_hear_when_every_model_was_resting(chat, model):
    """What the plain rules do then must not count for a model that is out of quota."""

    async def alone(said: str, *answers) -> bool:
        model.will(*answers)
        return (await me.say(said)).last("done")["no_model"]

    me = await chat()
    assert not await alone("upma", UPMA, [ADD_UPMA, "Nice and light.", PREVIEW])
    assert not await alone("upma", httpx2.Response(200, text=""))  # here, but with nothing to say
    assert await alone("upma", UPMA, 429)
    assert await alone("upma")  # still resting
    assert not await alone("yes")  # needs no model


async def test_a_food_that_no_model_could_look_up(chat, model):
    me = await chat()
    model.will(429)
    assert (await me.say("no zinzin")).last("done")["no_model"]


@pytest.mark.parametrize("failure", FAILURES)
async def test_what_a_model_did_before_it_failed_is_shown(chat, model, failure):
    me = await chat()
    model.will(UPMA, [ADD_UPMA, "Nice and light."], failure)
    answer = await me.say("upma")
    assert answer.cart == {"Rava Upma": 1} and answer.last("preview")["total"] == 100
    assert answer.text.startswith("Nice and light.\n\n1 x Rava Upma")


@pytest.mark.parametrize("failure", FAILURES)
async def test_a_cancelled_order_is_told_even_if_the_model_fails_then(chat, model, failure):
    me = await chat()
    model.will(UPMA, [ADD_UPMA, PREVIEW])
    await me.say("upma")
    placed = await me.say("yes")
    cancel = call("cancel_order", order_id=placed.last("order")["order_id"])
    model.will([cancel, "Let me see."], failure)
    answer = await me.say("that was a mistake, cancel it please, I'm sorry")
    assert answer.tools == ["cancel_order"]  # and no new food
    assert answer.last("order")["status"] == "CANCELLED"
    assert answer.text.startswith("Let me see.\n\n") and "ancelled" in answer.text


async def test_half_an_answer_is_not_the_answer(chat, two_models):
    broken_off = stream(["Good choice. I think that the"]).split("data: [DONE]")[0]
    two_models.will(
        httpx2.Response(200, text=broken_off + "data: {oops\n\n"), UPMA, [ADD_UPMA, PREVIEW]
    )
    me = await chat()
    answer = await me.say("upma")
    assert answer.text.startswith("Good choice.\n\n1 x Rava Upma")
