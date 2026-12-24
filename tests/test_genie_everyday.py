"""What people say to any food app: "one less", "what's the total", "can I pay by card".

Code answers all of it. So no model can make something up here, and it works without one."""

import re
import time

import pytest

from app.genie import about, phrases
from evals.cases import OURS, SAMPLES
from tests.test_genie_chat import ASKS
from tests.test_genie_listen import NO, NOT_NO, NOT_SIMPLE, YES
from tests.test_genie_listen import phrases as each

CHENNAI = {"city": "Chennai", "budget": None}


def words(answer) -> str:
    """The text without its paragraphs."""
    return " ".join(answer.text.split())


# --- How many ---


async def test_more_and_less_of_it(chat):
    me = await chat()
    await me.say("rava upma")
    for said, quantity in [
        ("one more", 2),
        ("2 more please", 4),
        ("one less", 3),
        ("double it", 6),
        ("take two off", 4),
        ("change the quantity to 3", 3),
        ("two please", 2),  # as an answer to "Shall I place this order?"
        ("another upma", 3),
        ("just one", 1),
    ]:
        answer = await me.say(said)
        assert list(answer.cart.values()) == [quantity], said
        assert words(answer).endswith(ASKS), said
    emptied = await me.say("remove one")
    assert emptied.cart == {} and "Your cart is empty now" in words(emptied)


async def test_more_of_one_of_several_dishes(chat):
    me = await chat()
    await me.post("/api/cart", {"dish_id": "D9001", "quantity": 2})
    await me.post("/api/cart", {"dish_id": "D9004", "quantity": 1})
    assert (await me.say("one more egg dosa")).cart == {"Rava Upma": 2, "Egg Dosa": 2}
    assert (await me.say("make the upma 3")).cart == {"Rava Upma": 3, "Egg Dosa": 2}
    asked = await me.say("one less")
    assert words(asked) == "One less of what?" and asked.tools == []
    assert asked.last("question")["options"] == ["One less Rava Upma", "One less Egg Dosa"]
    assert (await me.say("One less Rava Upma")).cart == {"Rava Upma": 2, "Egg Dosa": 2}
    assert (await me.say("double it")).cart == {"Rava Upma": 4, "Egg Dosa": 4}

    changed = await me.say("reduce the quantity")
    assert words(changed) == "Of which dish?"
    assert changed.last("question")["options"][0] == "One less Rava Upma"
    # What is not in the cart is no amount but a wish.
    assert "Chicken Dosa" in (await me.say("one more chicken dosa")).cart
    assert (await (await chat()).say("one more rava upma please")).cart == {"Rava Upma": 1}


async def test_which_quantity(chat):
    me = await chat()
    await me.say("rava upma")
    asked = await me.say("increase the quantity")
    assert words(asked) == "How many would you like?"
    assert asked.last("question")["options"] == ["Make it 2", "Make it 3", "Make it 4", "Make it 5"]
    assert (await me.say("Make it 3")).cart == {"Rava Upma": 3}


OFFERED = [
    ("yes, two | two please | no, two | yes, make it 2 | add two of them | a couple", 2),
    ("yes, but only one | just one | one is enough | yes, add one | ok, one plate", 1),
    ("no, one is enough | make it 0 | zero | none", 0),
]


@pytest.mark.parametrize(("said", "n"), [(said, n) for them, n in OFFERED for said in each(them)])
async def test_how_many_of_the_dish_on_offer(me, said, n):
    offered = await me.say("a chicken dish")
    assert words(offered).endswith("Medu Vada (Large) from Vada Corner 6 for ₹150. Shall I add it?")
    before = await me.cart()
    answer = await me.say(said)
    assert await me.cart() == before | ({"Medu Vada (Large)": n} if n else {})
    assert words(answer).endswith(ASKS if n else "What would you like instead?")


async def test_a_number_is_no_yes_to_other_questions(me):
    asked = await me.say("I can't have peanuts")
    assert words(asked).endswith("Shall I take that out?")
    before = await me.cart()
    assert words(await me.say("just one")) == "One of what?" and await me.cart() == before


async def test_none_of_it(me):
    asked = await me.say("make it 0")
    assert words(asked) == "Which one shall I take out?" and asked.tools == []
    assert asked.last("question")["options"][0] == "Take out the Medu Vada"
    await me.say("the vada")
    assert await me.cart() == {"Rava Upma (Regular)": 1, "Lemon Rice (Special)": 1}
    await me.say("make the upma zero")
    assert await me.cart() == {"Lemon Rice (Special)": 1}
    assert "Your cart is empty now" in words(await me.say("make it 0"))


async def test_no_more_than_the_kitchen_takes(chat):
    me = await chat(budget=None)
    await me.say("30 rava upma")
    answer = await me.say("double it")
    assert "I can order up to 50 portions of one dish." in words(answer)
    assert (await me.get("/api/cart"))["items"][0]["quantity"] == 30


# --- Sizes ---


async def test_another_size_of_the_same_dish(chat):
    """In the menus a size is part of the name, so it is another dish with its own price."""
    me = await chat(**CHENNAI)
    assert (await me.say("medu vada")).cart == {"Medu Vada": 1}
    await me.say("make it two")
    large = await me.say("make it large")
    assert large.cart == {"Medu Vada (Large)": 2}
    assert words(large).startswith("I swapped Medu Vada (₹100) for Medu Vada (Large) (₹150).")
    assert words(large).endswith(ASKS)
    again = await me.say("a bigger one")
    assert again.cart == {} and words(again).startswith(
        "Medu Vada (Large) is that size already. You could have Medu Vada for ₹100 or Medu Vada "
        "(Combo) for ₹180 instead."
    )
    assert (await me.say("the combo please")).cart == {"Medu Vada (Combo)": 2}
    assert (await me.say("make it regular")).cart == {"Medu Vada": 2}
    special = await me.say("make it special")
    assert words(special).startswith("There is no special Medu Vada here. You could have ")
    assert words(special).endswith(ASKS)


async def test_a_size_changes_as_little_as_possible(chat):
    """There are two large upmas. The one that is about as mild as the old one is taken."""
    me = await chat(**CHENNAI)
    await me.post("/api/cart", {"dish_id": "D9064", "quantity": 1})
    answer = await me.say("can I get a large one?")
    assert answer.sent("add_to_cart")["dish_id"] == "D9066"


async def test_no_size_breaks_a_rule_of_this_chat(chat):
    me = await chat(**CHENNAI)
    await me.say("I can't have gluten")
    await me.post("/api/cart", {"dish_id": "D9064", "quantity": 1})  # on the page
    answer = await me.say("make it large")
    assert answer.cart == {}
    assert words(answer).startswith("There is no large Rava Upma here.")
    assert "You could have" not in words(answer)
    assert words(answer).endswith("Shall I take that out?")


async def test_the_size_of_one_of_several_dishes(chat):
    me = await chat(**CHENNAI)
    for dish in ("D9061", "D9064", "D9067"):
        await me.post("/api/cart", {"dish_id": dish, "quantity": 1})
    asked = await me.say("make it large")
    options = ["Make the Medu Vada large", "Make the Rava Upma (Regular) large"]
    assert words(asked) == "Which one?" and asked.last("question")["options"] == options
    assert "Medu Vada (Large)" in (await me.say(options[0])).cart
    assert "Rava Upma (Large)" in (await me.say("make the upma large")).cart


async def test_the_size_of_a_dish_that_is_not_in_the_cart(chat):
    me = await chat(**CHENNAI)
    await me.post("/api/cart", {"dish_id": "D9061", "quantity": 1})
    await me.say("make the upma large")
    in_cart = {line["name"] for line in (await me.get("/api/cart"))["items"]}
    assert "Medu Vada" in in_cart and "Medu Vada (Large)" not in in_cart


# --- Undo ---


async def test_undo_takes_back_the_last_change(chat):
    me = await chat()
    await me.say("rava upma")
    await me.say("make it three")
    back = await me.say("undo")
    assert back.cart == {"Rava Upma": 1} and words(back).endswith(ASKS)
    assert (await me.say("undo that")).cart == {"Rava Upma": 3}  # and this takes back the undo
    await me.say("remove the upma")
    assert (await me.say("put it back")).cart == {"Rava Upma": 3}


async def test_undo_brings_back_the_other_restaurant(chat):
    me = await chat()
    await me.say("rava upma")
    await me.say("make it two")
    asked = await me.say("plain dosa")
    assert "Shall I empty it and add Plain Dosa" in words(asked)
    assert (await me.say("yes, empty it")).cart == {"Plain Dosa": 1}
    assert (await me.say("undo")).cart == {"Rava Upma": 2}


async def test_undo_never_touches_what_they_did_themselves(chat):
    me = await chat()
    nothing = await me.say("undo")
    assert "there is none" in words(nothing) and nothing.cart == {}
    await me.say("rava upma")
    await me.post("/api/cart", {"dish_id": "D9004", "quantity": 2})  # on the page
    answer = await me.say("undo")
    assert "I can only take back my own last change" in words(answer)
    assert {i["name"] for i in (await me.get("/api/cart"))["items"]} == {"Rava Upma", "Egg Dosa"}


# --- The cart and what it costs ---


async def test_what_is_in_the_cart(chat):
    me = await chat()
    empty = await me.say("what's in my cart?")
    assert words(empty) == "Your cart is empty. What do you feel like?"
    assert words(await me.say("bas itna hi")) == words(empty)  # this "hi" is no greeting
    await me.say("two rava upma")
    for said in ("what's in my cart?", "show me what's in the basket", "mere cart mein kya hai"):
        shown = await me.say(said)
        assert words(shown).startswith("This is in your cart. 2 x Rava Upma"), said
        assert words(shown).endswith(ASKS) and shown.tools == ["preview_order"]
    for said in ("what's the total?", "how much is it", "how much do I have to pay", "kitna hua"):
        total = await me.say(said)
        assert words(total).startswith("₹200 in all, and nothing comes on top."), said
        assert words(total).endswith(ASKS)
    changed = await me.say("can I change my order?")
    assert words(changed).startswith("Tell me what to change") and words(changed).endswith(ASKS)
    assert "Your cart is empty now" in words(await me.say("start a new order"))


@pytest.mark.parametrize("said", ["send it", "buy it", "I'm done", "that's everything", "pay now"])
async def test_words_that_almost_mean_yes(chat, said):
    """They show the order once more. Only a clear yes places it."""
    me = await chat()
    await me.say("rava upma")
    answer = await me.say(said)
    assert answer.tools == ["preview_order"] and words(answer).endswith(ASKS)
    assert await me.get("/api/orders") == []
    assert (await me.say("go ahead and order it")).tools == ["place_order"]


# --- Orders that are placed ---


async def test_questions_before_and_after_ordering(chat):
    me = await chat()
    await me.say("rava upma")
    early = await me.say("when will it come?")
    assert words(early).startswith("Your order is not placed yet.") and words(early).endswith(ASKS)
    await me.say("yes")
    for said in ("when will it come?", "is it on its way", "how much longer", "kab aayega"):
        answer = await me.say(said)
        assert answer.tools == ["track_order"] and "minutes" in words(answer), said
    assert words(await me.say("how much was it?")) == "The total was ₹100, with nothing on top."
    assert "That was 1 x Rava Upma" in words(await me.say("what did I just order?"))
    assert words(await me.say("is it good?")).startswith("Rava Upma: ₹100, rated ")
    kitchen = await me.say("is the restaurant good?")
    assert words(kitchen).startswith("Masala Street 1 cooks South Indian food, is rated ")


async def test_where_a_dish_is(chat, move_clock):
    """ "Where is my dosa?" is no wish for one, whether that dish was in the order or not."""
    me = await chat()
    assert words(await me.say("where is my dosa?")).startswith("You have no orders yet.")
    assert (await me.say("how long does a dosa take?")).last("dishes")
    await me.say("rava upma")
    early = await me.say("how long does the upma take?")
    assert words(early).startswith("Your order is not placed yet.") and words(early).endswith(ASKS)
    await me.say("yes")
    for said in (
        *("where is my upma?", "when will the upma come", "is my upma ready yet?"),
        *("my upma still hasn't come", "when do I get my upma", "I didn't get my upma"),
        *("upma kahan hai", "mera upma kab aayega", "how long will the upma take"),
        *("I'm so hungry, where is my upma?", "I'm so hungry, is my upma on its way"),
        *("where is my dosa?", "when do I get my food?"),
    ):
        answer = await me.say(said)
        assert answer.tools == ["track_order"] and "minutes" in words(answer), said
    move_clock(days=1)
    assert words(await me.say("where is my upma?")).startswith("Nothing is on its way right now.")
    assert await me.cart() == {}


@pytest.mark.parametrize(
    ("said", "is_sorry"),
    [
        ("the upma was cold", True),
        ("my rava upma is burnt!", True),
        ("they forgot the upma", True),
        ("the upma is missing", True),
        ("it was cold", True),
        ("the upma was great", False),
        ("I loved the upma", False),
        ("was the upma a good choice?", False),
    ],
)
async def test_what_they_say_about_a_dish_they_ordered(chat, said, is_sorry):
    me = await chat()
    await me.say("rava upma")
    await me.say("yes")
    answer = await me.say(said)
    assert words(answer).startswith("I'm sorry about that. I'm a program") == is_sorry
    assert "minutes left" in words(answer) and answer.tools == ["track_order"]
    assert await me.cart() == {}


@pytest.mark.parametrize("said", ["upma please", "can I have the upma", "I would love an upma"])
async def test_the_same_dish_once_more(chat, said):
    me = await chat()
    await me.say("rava upma")
    await me.say("yes")
    answer = await me.say(said)
    assert answer.cart == {"Rava Upma": 1} and words(answer).endswith(ASKS)


async def test_how_long_they_talk_about_an_order(chat, move_clock):
    me = await chat()
    await me.say("rava upma")
    await me.say("yes")
    assert words(await me.say("thanks!")) == "You're welcome!"
    assert (await me.say("when will it come?")).tools == ["track_order"]
    assert "Masala Street 1 has your order already" in words(await me.say("make it two"))
    assert (await me.say("no")).last("order") is None
    move_clock(days=1)
    assert words(await me.say("make it two")) == "2 of what?"  # this is about something new


async def test_a_greeting_on_the_next_day(chat, move_clock):
    me = await chat()
    await me.say("rava upma")
    await me.say("yes")
    assert (await me.say("hi")).tools == ["track_order"]
    move_clock(days=1)
    assert words(await me.say("hi")).startswith("Hi! I find food that suits you")


async def test_the_list_of_their_orders(chat, move_clock):
    me = await chat()
    none = await me.say("show me my past orders")
    assert words(none) == "You have not ordered anything yet. What do you feel like?"
    await me.order({"D9001": 2})
    running = await me.say("my orders")
    assert words(running) == (
        "Your last order: Today: 2 x Rava Upma from Masala Street 1 for ₹200, on its way."
    )
    move_clock(days=1)
    order_id = await me.order({"D9004": 1})
    await me.post(f"/api/orders/{order_id}/cancel", {})
    listed = await me.say("order history")
    assert words(listed) == (
        "Your last orders: Today: 1 x Egg Dosa from Masala Street 1 for ₹130, cancelled. "
        "Yesterday: 2 x Rava Upma from Masala Street 1 for ₹200. "
        "Would you like the last one again?"
    )
    # The one that came is ordered again, and not the cancelled one.
    assert (await me.say(listed.last("question")["options"][0])).cart == {"Rava Upma": 2}


@pytest.mark.parametrize("text", ["send it", "yes", "order it", "place the order"])
async def test_a_cancelled_order_can_be_had_again(me, text):
    before = await me.cart()
    for said in ("order it", "yes", "cancel my order"):
        await me.say(said)
    asked = await me.say(text)
    assert words(asked) == "This order was cancelled. Would you like the last one again?"
    assert (await me.say("order it" if text == "yes" else "yes")).cart == before
    assert len(await me.get("/api/orders")) == 1  # it takes another yes


async def test_send_it_after_it_was_placed(me):
    for said in ("order it", "yes"):
        await me.say(said)
    answer = await me.say("send it")
    assert words(answer).startswith("That order is placed already. Sent to Vada Corner 6.")
    assert not answer.last("question")


async def test_no_to_the_last_order_again(me):
    for said in ("order it", "yes", "cancel my order", "my orders"):
        await me.say(said)
    assert words(await me.say("no")) == "Okay. What would you like instead?"
    assert await me.cart() == {}


async def test_an_old_order_is_not_on_its_way(chat, move_clock):
    me = await chat()
    await me.order({"D9001": 1})
    move_clock(days=2)
    answer = await me.say("where is my order?")
    assert words(answer).startswith("Nothing is on its way right now. Your last order was 1 x Rava")


async def test_cancelling_when_nothing_is_ordered(chat):
    me = await chat()
    assert "You have no orders yet" in words(await me.say("cancel my order"))
    await me.post("/api/cart", {"dish_id": "D9001", "quantity": 1})
    answer = await me.say("cancel my order")
    assert words(answer).startswith("Nothing is ordered yet, and your cart stays as it is.")
    assert answer.tools == ["preview_order"] and words(answer).endswith(ASKS)


@pytest.mark.parametrize("said", ["I changed my mind", "don't send it", "undo", "I want to cancel"])
async def test_not_clear_enough_to_cancel(chat, said):
    me = await chat()
    order_id = await me.order({"D9001": 1})
    await me.say("where is my order")
    asked = await me.say(said)
    assert words(asked) == f"Shall I cancel order {order_id} from Masala Street 1?"
    assert asked.last("order")["status"] == "PLACED" and asked.tools == []
    assert "stays as it is" in words(await me.say("no, keep it"))
    await me.say(said)
    assert (await me.say("yes, cancel it")).last("order")["status"] == "CANCELLED"


# --- "Make it two", when the kitchen has the order already ---


@pytest.mark.parametrize(
    ("said", "cart"),
    [
        ("make it three", {"Rava Upma": 3}),
        ("one more", {"Rava Upma": 3}),
        ("swap the upma for an egg dosa", {"Egg Dosa": 2}),
        ("can I change my order?", {"Rava Upma": 2}),
    ],
)
async def test_a_change_after_ordering(chat, said, cart):
    me = await chat()
    await me.say("two rava upma")
    await me.say("yes")
    asked = await me.say(said)
    assert words(asked).startswith("Masala Street 1 has your order already. Shall I cancel it")
    assert asked.tools == ["track_order"] and asked.cart == {}
    changed = await me.say("yes, cancel it")
    assert changed.last("order")["status"] == "CANCELLED"
    assert changed.cart == cart and words(changed).endswith(ASKS)
    # The new one is placed only after its own yes.
    assert [o["status"] for o in await me.get("/api/orders")] == ["CANCELLED"]
    placed = await me.say("yes")
    assert placed.tools == ["place_order"]


async def test_a_change_after_ordering_when_no_model_answers(chat, model):
    me = await chat()
    await me.say("rava upma")
    await me.say("yes")
    await me.say("remove the upma and add an egg dosa")
    assert (await me.say("yes")).cart == {"Egg Dosa": 1}


@pytest.mark.parametrize(
    ("dishes", "said"),
    [
        ("rava upma", "that upma was a mistake, please cancel it"),
        ("rava upma", "I don't want the upma any more"),
        ("rava upma", "cancel the upma"),
        ("a rava upma and an egg dosa", "remove both of them"),
        ("a rava upma and an egg dosa", "the upma and the dosa were a mistake"),
    ],
)
async def test_nothing_would_be_left_of_the_order(chat, dishes, said):
    """So there is nothing to put back into the cart."""
    me = await chat()
    await me.say(dishes)
    order_id = (await me.say("yes")).last("order")["order_id"]
    asked = await me.say(said)
    assert words(asked) == f"Shall I cancel order {order_id} from Masala Street 1?"
    done = await me.say("yes, cancel it")
    assert words(done) == f"Order {order_id} from Masala Street 1 is cancelled."
    assert await me.cart() == {}


async def test_no_change_without_a_yes(chat, move_clock):
    me = await chat()
    await me.say("rava upma")
    await me.say("yes")
    await me.say("make it two")
    assert words(await me.say("no, keep it")) == "Okay, your order stays as it is."
    assert (await me.get("/api/cart"))["items"] == []
    await me.say("where is my order")
    move_clock(minutes=6)  # it has left the kitchen
    late = await me.say("make it two")
    assert words(late).startswith("That order can't be changed any more.")
    assert late.last("question") is None


async def test_too_late_for_a_change(chat, move_clock):
    """It has left the kitchen between Genie's question and their yes."""
    me = await chat()
    await me.say("rava upma")
    await me.say("yes")
    await me.say("make it two")
    move_clock(minutes=6)
    late = await me.say("yes, cancel it")
    assert words(late).startswith("It's too late to cancel that one.") and late.cart == {}
    assert (await me.get("/api/cart"))["items"] == []


async def test_something_to_go_with_the_last_order(chat):
    me = await chat()
    await me.say("rava upma")
    await me.say("yes")
    answer = await me.say("and also an egg dosa")
    assert words(answer).startswith("Your last order is placed already, so this is a new one.")
    assert answer.cart == {"Egg Dosa": 1} and words(answer).endswith(ASKS)


# --- What else the kitchen has, and why this one ---


async def test_what_goes_with_it(chat):
    me = await chat(diet="veg", allergens=["peanut"])
    await me.say("plain dosa")
    for said in ("what else do they have?", "show me their menu", "any sides?"):
        shown = await me.say(said)
        assert words(shown).startswith("Here is more from Dosa Junction 2."), said
        assert [d["name"] for d in shown.last("dishes")["dishes"]] == ["Onion Uttapam"]
        await me.say("show me my cart")
    await me.say("what goes well with it?")
    both = await me.say("the first one")
    assert both.cart == {"Plain Dosa": 1, "Onion Uttapam": 1}
    nothing = await me.say("show me the menu")
    assert words(nothing).startswith("Dosa Junction 2 has nothing else that fits you.")
    assert words(nothing).endswith(ASKS)


async def test_one_card_for_each_kind_of_dish(chat):
    """And not five sizes of the same."""
    me = await chat(**CHENNAI)
    await me.say("lemon rice")
    shown = await me.say("show me the menu")
    names = [d["name"] for d in shown.last("dishes")["dishes"]]
    assert names == ["Medu Vada", "Rava Upma (Regular)"]


async def test_a_recommendation(chat):
    me = await chat(diet="veg", allergens=["peanut", "dairy"])
    cards = await me.say("what do you recommend?")
    assert "Here is what I would have for " in words(cards) and cards.cart == {}
    best = cards.last("dishes")["dishes"][0]["name"]
    offered = await me.say("which one is the best?")
    assert words(offered).startswith(f"I would take {best} from ")
    assert words(offered).endswith("Shall I add it?") and offered.cart == {}
    assert (await me.say("yes")).cart == {best: 1}


async def test_why_this_one(chat):
    me = await chat()
    assert words(await me.say("why this one?")) == "What do you feel like?"
    await me.say("rava upma")
    answer = await me.say("why did you pick that?")
    assert words(answer).startswith("I picked Rava Upma from Masala Street 1")
    assert words(answer).endswith(ASKS)


async def test_the_menu_of_which_place(chat):
    me = await chat()
    await me.say("show me some dosas")
    asked = await me.say("show me the menu")
    assert words(asked) == "Which menu shall I show?"
    options = asked.last("question")["options"]
    of_dosa_junction = "Show me dishes from Dosa Junction 2"
    assert sorted(options) == [of_dosa_junction, "Show me dishes from Masala Street 1"]
    shown = await me.say(of_dosa_junction)
    assert {d["restaurant_name"] for d in shown.last("dishes")["dishes"]} == {"Dosa Junction 2"}


async def test_who_is_open(chat):
    me = await chat()
    answer = await me.say("which restaurants are open?")
    assert words(answer).startswith("3 of 4 restaurants in Bengaluru are open now.")
    assert words(answer).endswith("What do you feel like?")


async def test_no_dish_to_ask_about(chat):
    """Without a dish in sight, "is it spicy?" is no wish for something spicy."""
    me = await chat()
    for said in ("is it spicy?", "is it veg", "how long does it take to make this"):
        answer = await me.say(said)
        assert words(answer).endswith("What do you feel like?") and answer.cart == {}, said


# --- What Twiggy doesn't do ---

LATER = "Every order starts right away"
PAYING = "You don't pay anything in this app"
FEES = "Nothing comes on top of the menu prices"
OFFERS = "There are no coupons or offers here"
ADDRESS = "An order goes to the address in your profile"
DRINKS = "No kitchen here sells drinks"
NOTES = "I can't pass on notes to the kitchen or the rider"
NOBODY = "I'm a program, and nobody else reads this chat"
MENUS = "The menus don't list calories"
GENIE = "I'm Genie"


@pytest.mark.parametrize(
    ("said", "answer", "rest"),
    [
        ("a dosa for tomorrow at 8 pm", LATER, "a dosa"),
        ("deliver at 8 pm", LATER, ""),
        ("schedule it for tomorrow evening", LATER, ""),
        ("two dosas at 7:30 pm", LATER, "two dosas"),
        ("can I pay by card?", PAYING, "?"),
        ("cash on delivery", PAYING, ""),
        ("how do I pay", PAYING, ""),
        ("is there a delivery fee?", FEES, "is there ?"),
        ("what are the taxes", FEES, "what are"),
        ("is there a minimum order?", "There is no minimum order.", "?"),
        ("any coupons?", OFFERS, "?"),
        ("apply coupon SAVE50", OFFERS, ""),
        ("upma, and what offers do you have", OFFERS, "upma, and what do you have"),
        ("change my address", ADDRESS, ""),
        ("deliver it to my office", ADDRESS, ""),
        ("two dosas to my friend's place please", ADDRESS, "two dosas please"),
        ("a dosa to 14 Church Street", ADDRESS, "a dosa"),
        ("where are you delivering it to", ADDRESS, ""),
        ("deliver it to Koramangala", ADDRESS, ""),
        ("a dosa and a coke", DRINKS, "a dosa and"),
        ("something to drink", DRINKS, ""),
        ("which cities do you deliver to?", "Twiggy delivers in {cities}.", "?"),
        ("dosa with extra cheese", NOTES, "dosa"),
        ("less oil please", NOTES, "please"),
        ("tell the rider to ring the bell", NOTES, ""),
        ("add a note for the kitchen", NOTES, ""),
        ("send cutlery", NOTES, ""),
        ("I want a refund", "You paid nothing in this app", "I"),
        ("let me talk to a human", NOBODY, "let me"),
        ("customer care number", NOBODY, ""),
        ("my food was cold", "I'm sorry about that.", ""),
        ("how many calories are in the upma?", MENUS, "show the upma?"),
        ("are you a real person?", GENIE, "?"),
        ("who are you", GENIE, ""),
        ("aap kaun ho", GENIE, ""),
        ("how are you? a dosa please", "All good here", "? a dosa please"),
        ("kya haal hai", "All good here, thank you!", ""),
    ],
)
def test_what_twiggy_does_not_do(said, answer, rest):
    """It gets a plain answer, and the rest of the message still counts."""
    [first, *_], left = about.read(said)
    assert first.startswith(answer)
    assert left == rest


RULES_AND_WISHES = """
no cheese please | extra butter chicken | less spicy please | I'm allergic to milk tea
no extra cheese | without any drinks for my kid | extra dosa | a dosa with onion | no butter
I can't have extra cheese | dosa without sauce | more biryani | more upma | home style food
10 dosas for the office | something close to my home food
a light meal before my exam tomorrow | something before my flight at 8 pm | under 300
in 30 minutes | how much is it | pay attention, no nuts | the largest one | is the dosa large
"""


def test_a_rule_or_a_wish_is_never_taken_for_one_of_these():
    """What stands in one of these facts is taken out of the message, so it must hold no rule."""
    for said in each(RULES_AND_WISHES):
        assert about.read(said) == ([], said), said


def test_ordinary_messages_are_none_of_these():
    ordinary = [said for case in [*SAMPLES, *OURS] for said in case.says]
    ordinary += [*each(YES), *each(NO), *each(NOT_NO)]
    ordinary += each(NOT_SIMPLE)
    one_of_these = re.compile(r"\b(?:coke|pay|tomorrow|office|address|extra cheese|are you)\b")
    ordinary = [said for said in ordinary if not one_of_these.search(said)]
    assert [said for said in ordinary if about.read(said)[0]] == []


async def test_an_answer_and_the_rest_of_the_message(chat):
    me = await chat()
    answer = await me.say("a rava upma for tomorrow at 8, and can I pay by card?")
    assert LATER in words(answer) and PAYING in words(answer)
    assert answer.cart == {"Rava Upma": 1} and words(answer).endswith(ASKS)
    for said, part in [
        ("is there a delivery fee?", FEES),
        ("change my address", "in your profile: City centre, Bengaluru. You can change it there."),
        ("which cities are you in", "Bengaluru, Chennai, Delhi, Hyderabad, Mumbai and Pune"),
        ("add extra cheese", NOTES),
    ]:
        answer = await me.say(said)
        assert part in words(answer) and words(answer).endswith(ASKS), said
        assert answer.tools == ["preview_order"]
    await me.say("yes")
    late = await me.say("my food was cold")
    assert "I'm sorry about that." in words(late) and late.tools == ["track_order"]


async def test_one_answer_is_enough(chat):
    me = await chat()
    await me.say("rava upma")
    answer = await me.say("how many calories are in the upma?")
    assert words(answer).count("calories") == 1 and answer.tools == ["preview_order"]
    assert words(answer).endswith(ASKS)
    another = await me.say("how many calories are in an egg dosa?")  # shows it, and adds nothing
    assert another.cart == {} and "Egg Dosa" in str(another.last("dishes"))


async def test_a_question_in_between_leaves_the_question_open(chat):
    """After the answer, a yes can still add what Genie offered."""
    me = await chat()
    await me.say("what do you recommend?")
    offered = await me.say("which one is the best?")
    asked = await me.say("can I pay by card?")
    assert words(asked).startswith(PAYING) and words(asked).endswith("Shall I add it?")
    [(name, _)] = (await me.say("yes")).cart.items()
    assert name in words(offered)


async def test_with_a_model_the_answers_are_the_same(chat, model):
    """It is not even asked."""
    me = await chat()
    await me.post("/api/cart", {"dish_id": "D9001", "quantity": 1})
    for said in ("can I pay by card?", "one more", "what's the total", "undo", "who are you"):
        await me.say(said)
    assert model.requests == []


def test_reading_takes_no_time():
    """Long messages that almost match every pattern, as each of them is tried on every message."""
    almost = (
        "please " * 70,
        "make the " + "a " * 240,
        "remove " + "dosa " * 90 + "!",
        "one more " + "x " * 240,
        "how long " + "will it take " * 40,
        "is there " + "a cold hot fresh " * 28,
        "deliver it to " + "the " * 110,
        "what is " + "my the our " * 40,
        "is my order " + "been out already " * 28,
        "cheese " * 70,
        "a" * 500,
        "1 " * 250,
    )
    for text in almost:
        started = time.perf_counter()
        phrases.read_command(text[:500])
        about.read(text[:500])
        assert time.perf_counter() - started < 0.2, text[:30]
