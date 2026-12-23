"""Questions about what is in a dish. The answers come from the menu, whatever model there is."""

import itertools

import pytest

from app.genie.contents import Question, read
from tests.test_genie_chat import ASKS

DOSA = {"paneer", "masala", "dosa"}


@pytest.mark.parametrize(
    ("text", "asked"),
    [
        ("are there nuts in it?", Question(allergens=["nuts"])),
        ("Does it contain milk or egg?", Question(allergens=["milk", "egg"])),
        ("is this dairy-free", Question(allergens=["dairy"])),
        ("do these have tree nuts?", Question(allergens=["tree nuts"])),
        ("isme moongfali hai kya", Question(allergens=["moongfali"])),
        ("does the masala dosa contain nuts", Question(["nuts"], names={"masala", "dosa"})),
        ("any nuts in the dosa?", Question(["nuts"], names={"dosa"})),
        ("is it Jain?", Question(diets=["jain"])),
        ("is this pure veg", Question(diets=["veg"])),
        ("is it non-veg?", Question(diets=["veg"])),
        ("is it eggless", Question(["egg"])),
        ("is it vegan?", Question(["dairy", "egg"], ["veg"])),
        ("is there onion or garlic in it?", Question(vegetables=["onion", "garlic"])),
        ("is it halal?", Question(unstated=["halal"])),
        ("how many calories are in it", Question(unstated=["calories"])),
        ("what is in it?", Question(everything=True)),
        ("what allergens does it have", Question(everything=True)),
        ("is it safe?", Question(everything=True)),
        # These want something else.
        ("is it spicy?", None),
        ("is that all?", None),
        ("masala dosa", None),
        ("is there any paneer dosa without egg", None),
        ("something without nuts", None),
        ("what do you have without dairy", None),
    ],
)
def test_reading_a_question(text, asked):
    assert read(text, DOSA) == asked


def test_the_name_of_a_dish_is_not_a_question_about_it():
    for text in ("peanut chikki", "any peanut chikki?", "do peanut chikki", "is there egg curry"):
        assert read(text, {"peanut", "chikki", "egg", "curry"}) is None


QUESTIONS = (
    "is it ok?|is it safe?|does it contain {}?|are there {} in it|is this {} free|any {} in it?"
).split("|")
RULES = (
    "I'm allergic to {}|i am allergic|as i can't have {}|because i cant eat {}|no {} please|"
    "{} makes me ill|I avoid {}|my son is allergic|I have a {} allergy|without {} for my kid|"
    "main {} nahi khata|mujhe {} se allergy hai|{} mat dalna|I don't want {}|not for me then|"
    "we never eat {}|{} is bad for me|cannot tolerate {}|my doctor said no {}|{} intolerance"
).split("|")


def test_a_question_that_also_names_a_rule_is_never_just_answered():
    for question, rule, food in itertools.product(QUESTIONS, RULES, ("nuts", "dairy", "egg")):
        for parts in ((question, rule), (rule, question)):
            text = " ".join(parts).format(food, food)
            assert read(text, DOSA) is None, text


@pytest.fixture(params=["plain rules", "a model"])
async def me(request, chat, model):
    """The answers are the same with a model, and it is not even asked."""
    person = await chat()
    await person.say("paneer masala dosa")
    if request.param == "a model":
        model.will("It is free of everything, trust me!")
    return person


@pytest.mark.parametrize(
    ("question", "answer"),
    [
        ("are there nuts in it?", "The menu lists no nuts in Paneer Masala Dosa."),
        ("does it contain dairy?", "Paneer Masala Dosa contains dairy."),
        (
            "is there milk or egg in it?",
            "Paneer Masala Dosa contains dairy. The menu lists no egg in Paneer Masala Dosa.",
        ),
        ("is it veg?", "Paneer Masala Dosa is vegetarian."),
        ("is it jain?", "Paneer Masala Dosa is not marked Jain-friendly."),
        ("is there onion in it?", "The menu doesn't say if there is onion in Paneer Masala Dosa."),
        ("is it halal?", "The menus don't say anything about 'halal', so I can't check that."),
        (
            "what is in it?",
            "Paneer Masala Dosa: ₹180, vegetarian, spice 4 of 5, contains dairy.",
        ),
    ],
)
async def test_the_menu_answers(me, question, answer):
    said = await me.say(question)
    assert said.text.replace("\n\n", " ").startswith(f"{answer} 1 x Paneer Masala Dosa (₹180)")
    assert said.text.endswith(ASKS) and said.tools == ["preview_order"]


@pytest.mark.parametrize(
    "text",
    [
        "is it ok? I'm allergic to dairy",
        "is it safe as i am allergic to dairy",
        "does it contain dairy? i can't have it",
        "does it have milk, my son is allergic",
        "isme doodh hai kya, mujhe doodh se allergy hai",
    ],
)
async def test_an_allergy_in_a_question_is_kept(chat, text):
    me = await chat()
    await me.say("paneer masala dosa")
    answer = await me.say(text)
    if "should I leave it out?" in answer.text:  # also fine, as long as nothing can be ordered
        answer = await me.say("leave it out")
    assert "leave out anything with dairy" in answer.text and ASKS not in answer.text
    assert (await me.get("/api/cart"))["items"] == []
    assert (await me.say("paneer butter dosa")).cart == {}


async def test_a_question_about_an_offer_keeps_the_offer_open(chat):
    me = await chat()
    assert (await me.say("pizza under 100")).text.endswith("Shall I add it?")
    answer = await me.say("does it contain peanuts?")
    assert answer.text.startswith("The menu lists no peanuts in ") and answer.tools == []
    assert answer.text.endswith("Shall I add it?") and (await me.say("yes")).cart != {}


async def test_a_question_about_dish_cards(chat):
    me = await chat()
    await me.say("show me some dosas")
    answer = await me.say("do these contain peanut or dairy?")
    assert "Peanut Podi Dosa contains peanut." in answer.text
    assert "Paneer Masala Dosa contains dairy." in answer.text
    assert "The menu lists no peanut or dairy in Plain Dosa" in answer.text


async def test_a_question_about_one_of_two_dishes(chat):
    me = await chat()
    await me.say("paneer masala dosa and a peanut podi dosa")
    answer = await me.say("does the peanut podi dosa contain dairy?")
    assert "The menu lists no dairy in Peanut Podi Dosa." in answer.text
    assert "Paneer Masala Dosa contains" not in answer.text


async def test_an_egg_dish_contains_egg_even_if_the_tag_is_missing(chat):
    me = await chat()
    await me.say("egg dosa")
    assert (await me.say("does it contain egg?")).text.startswith("Egg Dosa contains egg.")


async def test_a_question_after_ordering(chat):
    me = await chat()
    await me.say("paneer masala dosa")
    await me.say("yes")
    answer = await me.say("does it contain dairy?")
    assert answer.text.startswith("Paneer Masala Dosa contains dairy.")
    assert answer.text.endswith("You can still cancel the order.")


async def test_what_they_avoid_is_part_of_the_answer(chat):
    me = await chat(allergens=["peanut"])
    await me.say("paneer masala dosa")
    answer = await me.say("is it safe?")
    assert "The menu lists no peanut in Paneer Masala Dosa." in answer.text
