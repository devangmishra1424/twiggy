""" "Take the dal out", "make the second one two", "is the paneer spicy?": what people say about the
dishes in their cart. Code understands all of it, so it works without a model."""

import pytest

from app.genie import named, phrases
from tests.test_genie_chat import ASKS
from tests.test_genie_everyday import words
from tests.test_genie_listen import phrases as each

CHENNAI = {"city": "Chennai", "budget": None}
BUTTER, DAL, KADAI = "Butter Chicken", "Dal Makhani", "Kadai Paneer (Regular)"
CART = [
    {"dish_id": name, "name": name, "quantity": 1, "unit_price": price, "spice_level": spice}
    for name, price, spice in [(BUTTER, 300, 2), (DAL, 200, 1), (KADAI, 250, 4)]
]


def meant(text: str, cart: list[dict] = CART) -> tuple:
    """What they want, with which dishes, and the number or size they named."""
    for found in named.readings(text, cart):
        if command := phrases.read_about(found.sentence, found.is_definite):
            chosen = {line["name"] for line in found.lines}
            return command.kind, chosen, command.number or command.words, found.unclear
    return ("", set(), "", [])


# --- Which dish ---


@pytest.mark.parametrize(
    ("texts", "dishes"),
    [
        ("remove the dal | dal makhani hata do | take out the dal makhni | drop my daal", [DAL]),
        ("remove the paneer | remove the kadai paneer | the paneer one can go", [KADAI]),
        ("remove the second one | remove item 2 | take number 2 out | delete the 2nd dish", [DAL]),
        ("remove the last one | take the third one out | no third one please", [KADAI]),
        ("no kadai paneer", [KADAI]),
        ("remove the cheapest one | remove the mildest | take the least spicy one out", [DAL]),
        ("remove the most expensive dish | cancel the priciest one", [BUTTER]),
        ("remove the spiciest one | take the hottest dish out", [KADAI]),
        ("remove the first two | remove the butter chicken and the dal", [BUTTER, DAL]),
        ("remove the last two | take out the dal, the paneer", [DAL, KADAI]),
        ("I don't want the dal or the paneer", [DAL, KADAI]),
        ("remove all of them | remove each of them", [BUTTER, DAL, KADAI]),
        ("neither the dal nor the paneer please", [DAL, KADAI]),
    ],
)
def test_which_dishes_they_mean(texts, dishes):
    for text in each(texts):
        assert meant(text) == ("remove", set(dishes), "", []), text


def test_two_that_it_can_be():
    """The options are what they said with the full name, so that a tap does it all."""
    two = [*CART, CART[2] | {"dish_id": "D4", "name": "Paneer Butter Masala"}]
    kind, dishes, _, options = meant("please make the paneer two", two)
    assert (kind, dishes) == ("quantity", {KADAI, "Paneer Butter Masala"})
    assert options == [
        "please make Kadai Paneer (Regular) two",
        "please make Paneer Butter Masala two",
    ]
    for option in options:
        kind, [dish], number, unclear = meant(option, two)
        assert (kind, number, unclear) == ("quantity", 2, []) and dish in option
    # "Butter" is in the name of two dishes, and "butter masala" of one.
    assert meant("remove the butter one", two)[3]
    assert meant("remove the butter masala", two)[1] == {"Paneer Butter Masala"}


def test_two_with_the_same_name_are_told_apart_by_their_place():
    twins = [*CART, CART[1] | {"dish_id": "D4"}]
    options = meant("remove the dal", twins)[3]
    assert options == ["remove the second one", "remove the fourth one"]
    assert [
        [line["dish_id"] for line in next(named.readings(x, twins)).lines] for x in options
    ] == [
        [DAL],
        ["D4"],
    ]


def test_either_of_two_has_to_be_asked():
    options = ["remove Dal Makhani", "remove Kadai Paneer (Regular)"]
    assert meant("remove the dal or the paneer")[3] == options
    # Three prices can't tell which of two equal ones is the most expensive.
    same = [line | {"unit_price": 100} for line in CART]
    assert meant("remove the most expensive one", same)[0] == ""


@pytest.mark.parametrize(
    "text",
    each(
        "remove the egg | no nuts | remove the garlic | no paneer | without paneer | I avoid dal | "
        "make it veg | not too spicy | remove the fifth one | remove both | one more biryani | "
        "add one more chicken dosa | the second time | what is the price | is there paneer in it | "
        "is there more dal | dal and rice for two | I'm allergic to paneer"
    ),
)
def test_what_is_not_about_a_dish_in_the_cart(text):
    """Who says "no paneer" may be unable to eat it, and "the paneer" is a dish."""
    assert meant(text, [*CART, CART[0] | {"name": "Egg Curry"}])[0] in ("", "name"), text


def named_like(*names: str) -> list[dict]:
    return [CART[0] | {"dish_id": name, "name": name} for name in names]


def test_a_rule_is_not_about_the_dish_with_that_word():
    """All of these are for people who don't eat it, whatever is in the cart."""
    cart = named_like("Egg Curry", "Veg Dum Biryani", "Aloo Paratha", "Peanut Chikki")
    for text in ("only veg", "remove the egg", "remove the aloo", "take out the peanut"):
        assert meant(text, cart)[0] == "", text
    # But this is the name of a dish.
    for text in ("remove the egg one", "remove the egg curry"):
        assert meant(text, cart)[:2] == ("remove", {"Egg Curry"}), text


def test_no_word_of_a_sentence_is_a_misspelt_dish():
    cart = named_like("Egg Fried Rice", "Chilli Paneer", "Mutton Biryani", BUTTER)
    for text in ("what is the price", "with my friends", "a better one", "chill", "which button"):
        assert [*named.readings(text, cart)] == [], text
    assert meant("remove the muton", cart)[:2] == ("remove", {"Mutton Biryani"})


def test_more_dishes_than_there_are():
    for text in ("remove the first three", "remove the last three", "remove the third one"):
        assert meant(text, CART[:2])[0] == "", text


def test_a_no_before_the_name():
    """In "no, the paneer" they correct Genie, or themselves."""
    assert meant("no the paneer")[0] == "remove"
    assert meant("no, the paneer")[:2] == ("name", {KADAI})
    assert meant("No. Remove the paneer")[:2] == ("remove", {KADAI})


# --- What they want with it ---


@pytest.mark.parametrize(
    ("texts", "command"),
    [
        ("one more dal | add 1 extra dal please | dal ek aur", ("more", 1)),
        ("another dal | increase the dal | a bit more dal | add the dal too", ("more", "")),
        ("double the dal | make the dal double | twice the dal", ("times", 2)),
        ("remove 2 dals | take out two of the dal | two less dal", ("less", 2)),
        ("take one dal off | reduce the dal by one | dal ek kam karo", ("less", 1)),
        ("less dal | reduce the dal", ("less", "")),
        (
            "make the dal two | change the dal to 2 | set my dal to two | 2 dal only",
            ("quantity", 2),
        ),
        ("I want two of the dal | dal x 2 | make it two for the dal", ("quantity", 2)),
        ("don't want the dal | leave the dal out | the dal nahi chahiye", ("remove", "")),
        ("I don't want the dal anymore | get rid of the dal | dal rehne do", ("remove", "")),
        ("forget about the dal | the dal can go | throw the dal out", ("remove", "")),
        ("remove everything except the dal | only the dal | just keep the dal", ("keep", "")),
        ("I only want the dal | keep the dal and remove the rest", ("keep", "")),
        ("make the dal large | I want the dal in large | a bigger dal please", ("size", "large")),
        ("a small dal | change the dal to regular size", ("size", "regular")),
        ("swap the dal for something less spicy | something cheaper than the dal", ("swap", "")),
        ("the dal is too spicy | make the dal milder | dal zyada mehnga hai", ("swap", "")),
        ("dal thoda sasta chahiye | a cheaper dal | is there a cheaper dal?", ("swap", "")),
        ("something else instead of the dal | replace the dal | dal badal do", ("instead", "")),
        ("how much is the dal? | price of dal | dal kitne ka hai", ("ask", "")),
        ("is the dal spicy | how hot is the dal | what's the rating of the dal", ("ask", "")),
        ("what is the dal like | tell me more about the dal", ("describe", "")),
        ("is the dal good? | how big is the dal | is the dal healthy", ("describe", "")),
        ("why did you pick the dal? | why the dal", ("why", "")),
        ("keep the dal | I like the dal | don't remove the dal | the dal is fine", ("fine", "")),
    ],
)
def test_what_they_want(texts, command):
    for text in each(texts):
        kind, dishes, value, _ = meant(text)
        assert (kind, value) == command and dishes == {DAL}, text


def test_a_size_can_be_the_name_or_the_wish():
    two = [CART[1] | {"name": "Dal Makhani (Large)"}, CART[1] | {"name": "Jeera Rice (Large)"}]
    assert meant("remove the large dal", two)[:3] == ("remove", {"Dal Makhani (Large)"}, "")
    assert meant("make the dal large", two)[:3] == ("size", {"Dal Makhani (Large)"}, "large")
    assert meant("make the large dal regular", two)[:3] == ("size", {two[0]["name"]}, "regular")
    # And "one" can be a number, or stand for the dish.
    assert meant("make the dal one", two)[:3] == ("quantity", {two[0]["name"]}, 1)
    assert meant("remove the dal one", two)[:3] == ("remove", {two[0]["name"]}, "")


@pytest.mark.parametrize(
    ("text", "parts"),
    [
        ("remove the dal and make the paneer two", ["remove the dal", "make the paneer two"]),
        ("Take the dal out, please, and add rice", ["Take the dal out", "add rice"]),
        ("2 dosa 1 idli", ["2 dosa", "1 idli"]),
        ("two dosas for 2 people", ["two dosas for 2 people"]),
        ("dal under 300 please", ["dal under 300 please"]),
        ("a dal under 1,500 please", ["a dal under 1,500 please"]),
        ("ok. thanks!", []),
        ("", []),
        # Phones write down no comma. A verb after a dish begins something new.
        ("remove the dal make the paneer two", ["remove the dal", "make the paneer two"]),
        ("make the dal two add a raita", ["make the dal two", "add a raita"]),
        ("I want to make it two", ["I want to make it two"]),
        ("make it large so remove the dal", ["make it large", "so remove the dal"]),
        ("my son can't have it so remove it", ["my son can't have it", "so remove it"]),
        ("more dal less paneer", ["more dal", "less paneer"]),
        ("a bit more dal", ["a bit more dal"]),
        ("cancel the dal order", ["cancel the dal order"]),
        ("cancel the dal order the paneer", ["cancel the dal", "order the paneer"]),
        ("remove the dal because it is hot", ["remove the dal", "because it is hot"]),
        ("take it out as I'm full", ["take it out", "as I'm full"]),
        ("a dal as big as possible", ["a dal as big as possible"]),
    ],
)
def test_the_parts_of_a_message(text, parts):
    found = phrases.parts(text, {"dal", "paneer"})
    assert [part.text.strip() for part in found] == parts
    assert all(text[part.start : part.stop] == part.text for part in found)


# --- In the chat ---

VADA, UPMA, RICE = "Medu Vada", "Rava Upma (Regular)", "Lemon Rice (Special)"


async def test_one_change_after_the_other(me, model):
    for said, cart in [
        ("one more vada", {VADA: 3, UPMA: 1, RICE: 1}),
        ("make the second one two", {VADA: 3, UPMA: 2, RICE: 1}),
        ("double the rice", {VADA: 3, UPMA: 2, RICE: 2}),
        ("take one vada off", {VADA: 2, UPMA: 2, RICE: 2}),
        ("the upma is fine", {VADA: 2, UPMA: 2, RICE: 2}),
        ("i don't want the lemon rice", {VADA: 2, UPMA: 2}),
        ("undo", {VADA: 2, UPMA: 2, RICE: 2}),
        ("make the vada large", {"Medu Vada (Large)": 2, UPMA: 2, RICE: 2}),
        ("only the rice please", {RICE: 2}),
    ]:
        answer = await me.say(said)
        assert await me.cart() == cart, said
        assert words(answer).endswith(ASKS) and "place_order" not in answer.tools, said
    assert model.requests == []


async def test_several_wishes_in_one_message(me, model):
    answer = await me.say("remove the lemon rice, make the vada 3 and one more upma please")
    assert answer.cart == {VADA: 3, UPMA: 2}
    assert answer.tools.count("preview_order") == 1 and answer.text.count(ASKS) == 1
    # Between two dishes, "and" is no new wish.
    assert (await me.say("remove the vada and the upma")).cart == {}
    assert model.requests == []


async def test_the_rest_of_a_message_is_a_message(me, model):
    """Code does the part that is clear, and the model gets the other one."""
    model.will("They are both South Indian classics.")
    answer = await me.say("remove the lemon rice and tell me the story of vada and upma")
    assert answer.cart == {VADA: 2, UPMA: 1}
    assert "South Indian classics" in answer.text and answer.text.count(ASKS) == 1
    assert model.requests[0]["messages"][-1]["content"].endswith(
        "tell me the story of vada and upma"
    )
    # The words that code understands by itself don't need one.
    model.requests.clear()
    answer = await me.say("make the vada 3 and what's the total?")
    assert answer.cart == {VADA: 3, UPMA: 1} and "₹390 in all" in answer.text
    assert model.requests == []


@pytest.mark.parametrize("claim", [None, "Done, I've added it for you."])
async def test_the_rest_when_the_model_fails_or_only_says_so(me, model, claim):
    """The part that code did is no sign that the model has done the other one."""
    if claim:
        model.will(claim, claim)
    answer = await me.say("remove the lemon rice and add a rava upma large")
    assert answer.cart == {VADA: 2, UPMA: 1, "Rava Upma (Large)": 1}
    assert "I've added it" not in answer.text and answer.text.count(ASKS) == 1


async def test_which_one_is_asked_before_anything_changes(me, model):
    await me.post("/api/cart", {"dish_id": "D9062"})
    asked = await me.say("remove the lemon rice and make the vada 3")
    assert words(asked) == "Which one?" and asked.tools == []
    options = asked.last("question")["options"]
    assert options == [
        "Remove the lemon rice and make Medu Vada 3",
        "Remove the lemon rice and make Medu Vada (Large) 3",
    ]
    answer = await me.say(options[1])
    assert answer.cart == {VADA: 2, "Medu Vada (Large)": 3, UPMA: 1}
    # The full name of one dish is also in the name of the other.
    assert (await me.say("Remove Medu Vada")).cart == {"Medu Vada (Large)": 3, UPMA: 1}
    assert model.requests == []


@pytest.mark.parametrize(
    ("reply", "cart"),
    [
        ("the vada", {VADA: 5, UPMA: 1, RICE: 1}),
        ("just the vada", {VADA: 5, UPMA: 1, RICE: 1}),  # and not "remove the others"
        ("the first one", {VADA: 5, UPMA: 1, RICE: 1}),
        ("no rice", {VADA: 2, UPMA: 1, RICE: 1}),  # a rule, so it asks before it takes it out
    ],
)
async def test_five_of_what(me, model, reply, cart):
    asked = await me.say("make it five")
    assert words(asked) == "5 of what?" and asked.tools == []
    answer = await me.say(reply)
    assert await me.cart() == cart and model.requests == []
    asks = ASKS if 5 in cart.values() else "Shall I take that out?"
    assert words(answer).endswith(asks)


async def test_two_that_are_all_there_is(chat, model):
    """ "Remove the vada" could mean the whole cart then."""
    me = await chat(**CHENNAI)
    for dish in ("D9061", "D9062"):
        await me.post("/api/cart", {"dish_id": dish})
    both = {VADA: 1, "Medu Vada (Large)": 1}
    for said in ("remove the vada", "one more vada", "make the vada 3"):
        asked = await me.say(said)
        assert words(asked) == "Which one?" and await me.cart() == both, said
    # A question about both needs no question back.
    prices = words(await me.say("how much is the vada?"))
    assert "Medu Vada: ₹100" in prices and "Medu Vada (Large): ₹150" in prices
    assert words(await me.say("remove both")).startswith("Your cart is empty")
    assert await me.cart() == {} and model.requests == []


async def test_a_dish_that_is_not_there(me, model):
    for said, left in [
        ("remove the thali", {VADA: 2, UPMA: 1, RICE: 1}),
        ("remove the upma and the thali", {VADA: 2, RICE: 1}),
    ]:
        answer = await me.say(said)
        assert "I don't see thali in your cart." in answer.text, said
        assert await me.cart() == left and words(answer).endswith(ASKS), said
    assert model.requests == []


async def test_a_new_rule_takes_out_only_what_breaks_it(chat, model):
    """Genie chose the dishes here, so it can take one back without asking."""
    me = await chat(**CHENNAI)
    assert (await me.say("a medu vada and a lemon rice")).cart == {VADA: 1, RICE: 1}
    answer = await me.say("no rice for me")
    assert answer.cart == {VADA: 1} and words(answer).endswith(ASKS)
    assert f"Then {RICE} is out." in answer.text and "search_restaurants" not in answer.tools
    # What they have put in the cart themselves only goes when they say so.
    await me.post("/api/cart", {"dish_id": "D9067"})
    asked = await me.say("show me my order")
    assert "contains rice" in asked.text and "Shall I take that out?" in asked.text
    assert (await me.say("yes")).cart == {VADA: 1}


async def test_questions_about_one_of_the_dishes(me, model):
    for question, answer in [
        ("what's in the lemon rice?", f"{RICE}: ₹140, rated"),
        ("what is in the second one?", f"{UPMA}: ₹90, rated"),
        ("any peanuts in the vada?", f"The menu lists no peanuts in {VADA}."),
        ("does the rice contain nuts", f"{RICE} contains peanut."),
        ("is the last one jain?", f"{RICE} is "),
        ("how much is the upma?", f"{UPMA}: ₹90, rated"),
        ("is the vada spicy?", f"{VADA}: ₹100, rated"),
    ]:
        said = await me.say(question)
        assert words(said).startswith(answer) and words(said).endswith(ASKS), question
    assert await me.cart() == {VADA: 2, UPMA: 1, RICE: 1} and model.requests == []


async def test_the_order_and_not_the_cards_before_it(me, model):
    """They have picked a card, so the order is what they saw last."""
    await me.say("show me rava upma")
    await me.say("the last one")
    said = await me.say("are there peanuts in the last one?")
    assert words(said).startswith(f"{RICE} contains peanut.")


async def test_why_one_of_the_dishes(chat, model):
    me = await chat(**CHENNAI)
    assert (await me.say("a medu vada and a lemon rice")).cart == {VADA: 1, RICE: 1}
    why = words(await me.say("why the rice?"))
    assert why.startswith(f"I picked {RICE} from Vada Corner 6") and "picked Medu" not in why
    assert f"I picked {VADA} and {RICE} from" in words(await me.say("why these?"))


async def test_what_a_dish_is_like(me, model):
    """A model can say more than the menu, and without one the menu has to do."""
    model.will("Steamed? No, fried, and crisp outside.")
    assert "crisp outside" in (await me.say("what is the vada like?")).text
    assert words(await me.say("what is the vada like?")).startswith(f"{VADA}: ₹100, rated")


async def test_something_else_instead(me, chat):
    answer = await me.say("something else instead of the upma")
    shown = {dish["name"] for dish in answer.last("dishes")["dishes"]}
    assert shown and not any("Upma" in name for name in shown)
    answer = await me.say("the first one")
    assert answer.cart == {VADA: 2, "Medu Vada (Large)": 1, RICE: 1}
    assert f"I took {UPMA} out." in answer.text
    # Another dosa is something else, too.
    other = await chat(city="Bengaluru", budget=None)
    await other.post("/api/cart", {"dish_id": "D9006"})
    answer = await other.say("something else instead of the paneer masala dosa")
    assert "Egg Dosa" in {dish["name"] for dish in answer.last("dishes")["dishes"]}


async def test_another_one_is_not_the_one_in_the_cart(me):
    answer = await me.say("is there another vada without gluten?")
    assert "search_restaurants" in answer.tools
    shown = {dish["name"] for dish in answer.last("dishes")["dishes"]}
    assert "Medu Vada (Large)" in shown and not any("Upma" in name for name in shown)


async def test_after_the_order_is_placed_it_is_no_longer_a_change(me):
    await me.say("show me my order")
    assert "place_order" in (await me.say("yes")).tools
    answer = await me.say("take the upma out")
    assert "place_order" not in answer.tools and "cancel_order" not in answer.tools
    assert answer.last("question")["options"]
