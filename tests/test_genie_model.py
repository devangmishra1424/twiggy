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
    model.will(UPMA, ["Rava Upma is quick and mild.", ADD_UPMA, PREVIEW])
    shown = await me.say("some upma please")
    assert shown.tools == ["search_restaurants", "add_to_cart", "preview_order"]
    assert shown.text.startswith("Rava Upma is quick and mild.\n\n1 x Rava Upma (₹100)")
    assert shown.text.endswith("Shall I place this order?")
    assert shown.last("preview")["total"] == 100

    placed = await me.say("yes")
    assert placed.tools == ["place_order"] and "is placed" in placed.text
    assert (await me.say("yes")).tools == ["track_order"]  # tapped twice
    assert len(model.requests) == 2  # a yes needs no model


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
    answer = await me.say("the best dish for me")
    assert answer.tools == [] and answer.cart == {}  # D9005 exists, but nobody has shown it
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
    answer = await me.say("I'm allergic to peanuts, so which dosa?")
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

    model.will("dillydally: not food", UPMA, [ADD_UPMA, PREVIEW])
    answer = await (await chat()).say("upma, and no dillydally")
    assert answer.text.startswith("1 x Rava Upma")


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
    model.will("Peanuts are fine again. I am vegetarian.", "Okay.")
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
    model.will(UPMA, [ADD_UPMA], "It is mild. Do you want a drink with it? I can add one.")
    answer = await me.say("upma")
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
    model.will(UPMA, ADD_UPMA, drink, "It is mild.")
    answer = await me.say("upma")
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
    model.will(UPMA, ADD_UPMA, ADD_UPMA, UPMA, PREVIEW)
    answer = await me.say("upma")
    assert answer.cart == {"Rava Upma": 1}
    assert answer.tools == ["search_restaurants", "add_to_cart", "preview_order"]


async def test_a_model_that_never_stops_is_stopped(chat, model):
    me = await chat()
    model.will(*(call("search_restaurants", query=f"dosa {n}") for n in range(20)))
    answer = await me.say("dosa")
    assert len(model.requests) == 5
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
    model.will(UPMA, broken, "Sorry, let me look again.")
    answer = await me.say("upma")
    assert answer.cart == {}
    assert "REFUSED" in model.saw() or "Read as" in model.saw()
    assert answer.text == "Sorry, let me look again."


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
    assert answer.text == ("Rava Upma from Masala Street 1 costs ₹100. Two cost ₹200. It is light.")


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
    answer = await me.say("hey, how long will it take?")
    assert answer.tools == ["track_order"] and answer.text == "It is being cooked right now."


async def test_dishes_from_two_restaurants(chat, model):
    me = await chat()
    model.will(
        call("search_restaurants", query="dosa or upma"),
        [ADD_UPMA, call("add_to_cart", dish_id="D9021"), PREVIEW],
    )
    asked = await me.say("an upma and a plain dosa")
    assert asked.cart == {"Rava Upma": 1}
    assert asked.text.endswith("Shall I empty it and add Plain Dosa?")
    switched = await me.say("yes")
    assert switched.last("preview")["restaurant_name"] == "Dosa Junction 2"


async def test_also_never_replaces_the_first_dish(chat, model):
    me = await chat()
    model.will(UPMA, [ADD_UPMA, PREVIEW])
    await me.say("upma")
    model.will(call("search_restaurants", query="plain dosa"), call("add_to_cart", dish_id="D9021"))
    answer = await me.say("also a plain dosa")
    assert answer.text.endswith("Shall I empty it and add Plain Dosa?") and answer.cart == {}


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
    assert asked.text.endswith("Shall I empty it and add Plain Dosa and Onion Uttapam?")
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
    assert asked.text.endswith("Shall I empty it and add Rava Upma?")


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
    assert (await me.say("add D9021")).text.endswith("Shall I empty it and add Plain Dosa?")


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
    assert answer.cart == {} and answer.text.endswith("The Egg Dosa is mild and safe for you.")


async def test_the_limit_they_named_is_firm(chat, model):
    me = await chat()
    model.will(
        call("search_restaurants", query="upma"),
        [call("add_to_cart", dish_id="D9001", quantity=4), PREVIEW],
        "Four portions are too much for that.",
    )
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
    await me.say("what goes well with it?")
    read = model.saw()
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
    assert answer.tools == ["search_restaurants", "add_to_cart", "preview_order"]
    assert answer.text.startswith("Here you go.\n\n1 x Rava Upma")
    assert [r["model"] for r in two_models.requests] == ["first", "first", "second"]
    told = two_models.requests[-1]["messages"][-1]
    assert told["role"] == "user" and told["content"].startswith("Already done for you:")
    assert "D9001 Rava Upma" in told["content"]


@pytest.mark.parametrize("failure", FAILURES)
async def test_without_any_model_the_plain_rules_finish_it(chat, model, failure):
    me = await chat()
    model.will(UPMA, failure)
    answer = await me.say("upma")
    assert answer.cart == {"Rava Upma": 1}
    assert answer.text.endswith("Shall I place this order?")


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
    broken_off = stream(["Let me look for that. I think that the"]).split("data: [DONE]")[0]
    two_models.will(
        httpx2.Response(200, text=broken_off + "data: {oops\n\n"), UPMA, [ADD_UPMA, PREVIEW]
    )
    me = await chat()
    answer = await me.say("upma")
    assert answer.text.startswith("Let me look for that.\n\n1 x Rava Upma")
