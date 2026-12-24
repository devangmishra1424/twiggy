"""Questions about dishes that are not in view, and "no" to the ones that are. None of this may
change the cart, and none of it needs a model."""

import pytest

from app.genie import unseen
from app.genie.listen import asks_about_food, asks_how_it_is, asks_what_it_is, only_looks
from app.models import Dish
from tests.test_genie_everyday import words
from tests.test_genie_listen import phrases as each
from tests.test_genie_steps import cards, changed, options

# In the cart are the regular upma, two small vadas and the lemon rice.
BIG_VADA, COMBO, UPMA, BIG_UPMA, OTHER_BIG_UPMA = "D9062", "D9063", "D9064", "D9065", "D9066"
FACTS = "Medu Vada (Large): ₹150, rated 4.0, vegetarian, spice 1 of 5, no listed allergens."


def test_what_is_a_question_about_food():
    for text in each("""
    is there a lemon rice? | do you have lemon rice? | are there any vadas | have you got upma
    got any upma? | how's the large vada? | is the vada worth it? | ok, and is the dosa good?
    price of the large vada | large vada price? | vada kitne ka hai | dosa kaisa hai?
    does the vada have nuts? | will the dosa be spicy? | tell me about the upma
    biryani milega | biryani mil jayega?
    """):
        assert asks_about_food(text) and only_looks(text), text
    for text in each("""
    can I have a vada? | could you get me a dosa | is there a dosa? I want one | how about a dosa
    do you have vada? get me two | do you have vada? I'll take it | a dosa | something nice
    order what is good | is there a dosa? send me one | will you bring me a dosa
    """):
        assert not asks_about_food(text), text


def test_a_question_that_the_menu_answers():
    for text in each("""
    how much is it? | is it spicy? | is it any good | whats the price of it
    it kitne ka hai | it kaisa hai? | is it very spicy please | kya it teekha hai | how is it
    hey, how spicy is it? | whats it like? | it price? | rating of it | is it too expensive?
    """):
        assert asks_how_it_is(text), text
    for text in each("""
    is it spicy? I hate that | how much is it with rice | something spicy like it | is it on its way
    add it if it is good | how long does it take | is it spicy or sweet | it and a dosa
    """):
        assert not asks_how_it_is(text), text
    for text in each("what is it? | tell me more about it | so, what is it exactly? | it kya hai?"):
        assert asks_what_it_is(text) and not asks_how_it_is(text), text


BIG_UPMAS = "₹120 to ₹130, rated 3.9 to 4.0, vegetarian, spice 1 to 3 of 5, contains gluten."


@pytest.mark.parametrize(
    ("asked", "answer", "ids"),
    [
        ("how much is the large vada?", f"{FACTS} Shall I add it?", [BIG_VADA]),
        ("is the vada large worth it?", f"{FACTS} Shall I add it?", [BIG_VADA]),
        ("large vada kitne ka hai?", f"{FACTS} Shall I add it?", [BIG_VADA]),
        ("do they have a large vada?", f"{FACTS} Shall I add it?", [BIG_VADA]),
        (
            "is the large upma spicy?",
            f"Rava Upma (Large): {BIG_UPMAS} Which one shall I add?",
            [BIG_UPMA, OTHER_BIG_UPMA],
        ),
        (
            "does the combo vada have nuts?",
            "The menu lists no nuts in Medu Vada (Combo). Shall I add it?",
            [COMBO],
        ),
        (
            "is the combo vada jain?",
            "Medu Vada (Combo) is marked Jain-friendly. Shall I add it?",
            [COMBO],
        ),
        (
            "what is in the large vada?",
            "The menu lists no allergens in Medu Vada (Large). Shall I add it?",
            [BIG_VADA],
        ),
        (
            "what ingredients are in the large upma?",
            "The menus list allergens, but not all ingredients. Rava Upma (Large) contains gluten. "
            "Which one shall I add?",
            [BIG_UPMA, OTHER_BIG_UPMA],
        ),
    ],
)
async def test_the_answer_and_no_order(me, asked, answer, ids):
    replied = await me.say(asked)
    assert words(replied) == answer and cards(replied) == ids
    assert await changed(me) == {}
    added = await me.say("yes" if len(ids) == 1 else "the first one")
    assert await changed(me) == {ids[0]: 1} and added.last("preview")


async def test_a_question_before_there_is_a_cart(chat, model):
    me = await chat()
    answer = await me.say("does the peanut podi dosa have nuts?")
    assert words(answer) == "Peanut Podi Dosa contains peanut. Shall I add it?"
    answer = await me.say("is there a dosa with egg?")
    assert "The menu lists" not in answer.text and answer.cart == {}
    model.requests.clear()
    answer = await me.say("how much are the paneer dosas?")
    assert words(answer).startswith("Paneer Masala Dosa: ₹180, rated ")
    assert "Paneer Butter Dosa: ₹190, rated " in words(answer) and answer.cart == {}
    assert answer.text.endswith("Which one shall I add?")
    assert cards(await me.say("something cheaper")) != cards(answer) and model.requests == []


async def test_six_kinds_of_dosa(chat):
    """The cards say it better than six sentences do."""
    answer = await (await chat()).say("how much is the dosa?")
    assert words(answer) == "Here is what fits best. Which one shall I add?"
    assert len(cards(answer)) == 6 and answer.cart == {}


async def test_only_a_closed_restaurant_has_it(chat):
    answer = words(await (await chat()).say("how much is the dal makhani?"))
    assert answer.startswith("Nothing in Bengaluru matches 'dal makhani'.") and "₹220" not in answer


async def test_what_a_dish_is(chat, model):
    """A model knows more about upma than the menus do. Without one, the menus have to do."""
    me = await chat()
    model.will("It is a soft, savoury dish of roasted semolina.")
    assert "semolina" in (await me.say("what is upma?")).text
    answer = await me.say("tell me about the peanut podi dosa")  # the model is out of answers
    assert words(answer) == (
        "Peanut Podi Dosa: ₹120, rated 3.7, vegetarian, spice 3 of 5, contains peanut. "
        "Shall I add it?"
    )
    assert answer.cart == {}


async def test_a_dish_that_they_cannot_have(chat, model):
    """They hear what is in it, and nobody offers it."""
    me = await chat(allergens=["peanut"])
    answer = await me.say("does the peanut podi dosa have nuts?")
    assert words(answer) == "Peanut Podi Dosa contains peanut. What would you like instead?"
    assert answer.last("dishes") is None and model.requests == []
    await me.post("/api/cart", {"dish_id": "D9001"})
    answer = words(await me.say("how much is the peanut podi dosa?"))
    assert answer.startswith("Peanut Podi Dosa: ₹120,") and "1 x Rava Upma (₹100)" in answer


@pytest.mark.parametrize(
    "said",
    [
        "is there a vada without gluten?",  # a wish with a rule
        "do you have a jain vada?",
        "does the prawn curry have nuts?",  # nobody near them has that
        "is the large vada spicy and does it have nuts?",
        "is the large vada good? I'm allergic to nuts",
    ],
)
async def test_more_than_a_question_about_one_dish(me, said):
    answer = await me.say(said)
    assert "The menu lists" not in answer.text and await changed(me) == {}


async def test_a_wish_that_sounds_like_a_question(chat):
    answer = await (await chat()).say("is there an upma without gluten?")
    assert words(answer).startswith("Noted. I'll leave out anything with gluten. Here is what fits")
    assert answer.last("noted")["allergens"] == ["gluten"]


async def test_the_dish_in_the_cart_is_meant_first(me):
    """There are two large ones on the menu as well."""
    for question in (
        "how much is the upma?",
        "is the upma spicy?",
        "upma price?",
        "the upma rating",
        "what's the upma's price?",
    ):
        answer = words(await me.say(question))
        assert answer.startswith("Rava Upma (Regular): ₹90,"), question
        assert "Shall I place this order?" in answer and await changed(me) == {}


def test_sizes_with_different_contents():
    def dish(name: str, allergens: list[str]) -> Dish:
        return Dish(name=name, veg_type="veg", jain_friendly=True, allergens=allergens)

    large, combo = dish("Rava Upma (Large)", ["gluten"]), dish("Rava Upma (Combo)", [])
    found = unseen._kinds("Rava Upma", [large, combo], "")
    assert [(kind.name, kind.allergens) for kind in found] == [
        ("Rava Upma (Large)", ("gluten",)),
        ("Rava Upma (Combo)", ()),
    ]
    assert [kind.name for kind in unseen._kinds("Rava Upma", [large, large], "")] == ["Rava Upma"]


async def test_a_question_is_no_rule(me):
    await me.say("does the large vada have dairy?")
    assert "leave out" not in (await me.say("what else is there?")).text


async def test_do_you_have_it(me):
    """Whoever asks this has not ordered it."""
    for question in ("do you have a large vada?", "is there a lemon rice?", "got any upma?"):
        answer = await me.say(question)
        assert answer.last("cart") is None and await changed(me) == {}, question
    assert words(await me.say("do you have a combo vada?")).endswith("Shall I add it?")
    assert words(await me.say("are there any vadas?")).endswith("Which one shall I add?")


# --- "No" ---


@pytest.mark.parametrize(
    "no",
    ["no", "none", "nothing", "no thanks", "I don't want anything", "I don't want any of these"],
)
async def test_none_of_the_cards(me, no):
    await me.say("show me vadas")
    answer = await me.say(no)
    assert words(answer) == "Okay. What would you like instead?"
    assert options(answer) == ["Something else", "Show my order"] and await changed(me) == {}
    assert (await me.say("Show my order")).last("preview")


async def test_none_of_the_cards_without_a_cart(chat):
    me = await chat()
    await me.say("show me some dosas")
    answer = await me.say("no")
    assert options(answer) == ["Something else", "Surprise me"]
    assert (await me.say("Surprise me")).last("preview")


async def test_you_choose(chat):
    """The best card then, and not the same question again."""
    for text in each("surprise me | you pick | whatever you like | anything | up to you"):
        me = await chat()
        shown = cards(await me.say("show me some dosas"))
        answer = await me.say(text)
        assert words(answer).startswith("I picked Plain Dosa from Dosa Junction 2"), text
        assert shown[0] == "D9021" and answer.cart == {"Plain Dosa": 1} and answer.last("preview")
    # It was Genie's idea, so a dish from another restaurant replaces it without a question.
    answer = await me.say("rava upma")
    assert words(answer).startswith("I took Plain Dosa out") and answer.cart == {"Rava Upma": 1}


async def test_surprise_me_again(chat, model):
    """Something that they have not seen yet, for as long as there is any."""
    me = await chat()
    await me.say("show me some dosas")
    model.requests.clear()
    await me.say("no")
    answer = await me.say("you decide")
    assert answer.cart == {"Onion Uttapam": 1} and answer.last("preview")
    await me.say("no")
    answer = await me.say("surprise me")
    assert words(answer).startswith("You have seen everything that fits. 1 x Onion Uttapam")
    assert model.requests == []


async def test_surprise_me_replaces_only_an_idea(chat):
    me = await chat()
    assert (await me.say("a dosa under 100")).cart == {"Plain Dosa": 1}
    await me.say("up to you")  # that is no wish for another one, and no yes either
    assert await me.cart() == {"Plain Dosa": 1}
    assert (await me.say("surprise me")).cart == {"Butter Cake": 1}  # still under 100
    await me.say("I don't mind if it's 200, make it two")  # now it's theirs
    answer = await me.say("surprise me")
    assert answer.text.startswith("2 x Butter Cake") and answer.last("preview")
    assert await me.cart() == {"Butter Cake": 2}


async def test_surprise_me_after_ordering(chat):
    """They have food already, and nobody wants a second order by accident."""
    me = await chat()
    await me.say("a plain dosa")
    await me.say("yes")
    answer = await me.say("surprise me")
    assert answer.text.startswith("Sent to Dosa Junction 2") and await me.cart() == {}


async def test_no_thanks_to_a_question(me):
    for question in ("one more", "make it cheaper", "plan dinner for four"):
        await me.say(question)
        assert words(await me.say("no thanks")) == "Okay. What would you like instead?", question
    assert words(await me.say("thanks")) == "You're welcome!" and await changed(me) == {}


# --- Sizes ---


@pytest.mark.parametrize(
    ("text", "change"),
    [
        ("remove the large upma", {}),  # they have a regular one
        ("take the upma large out", {}),
        ("remove the upma, large", {}),
        ("a large lemon rice", {}),
        ("one more large upma", {BIG_UPMA: 1}),
        ("make the upma large", {UPMA: 0, OTHER_BIG_UPMA: 1}),
        ("remove the large vada and the upma", {BIG_VADA: 0, UPMA: 0}),
        ("remove the upma and the large one", {BIG_VADA: 0, UPMA: 0}),
        ("remove upma large vada", {BIG_VADA: 0, UPMA: 0}),
    ],
)
async def test_a_size_belongs_to_the_dish_that_it_stands_with(me, text, change):
    """The vada is the only large dish in the cart, but they did not name the vada."""
    await me.post("/api/cart", {"dish_id": BIG_VADA})
    await me.say(text)
    assert await changed(me) == {
        k: n for k, n in ({BIG_VADA: 1} | change).items() if n or k == UPMA
    }


async def test_the_size_of_another_card(me):
    await me.say("what else is there")
    added = await me.say("a rava upma large")
    assert await changed(me) == {BIG_UPMA: 1} and added.last("preview")
