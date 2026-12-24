"""Questions about what is in a dish. The answers come from the menu, whatever model there is."""

import itertools

import pytest

from app.core import menus
from app.genie.contents import Question, _about_a_diet, _about_allergens, read
from tests.test_genie_chat import ASKS


@pytest.mark.parametrize(
    ("text", "asked"),
    [
        ("are there nuts in it?", Question(allergens=["nuts"])),
        ("Does it contain milk or egg?", Question(allergens=["milk", "egg"])),
        ("is this dairy-free", Question(allergens=["dairy"])),
        ("do these have tree nuts?", Question(allergens=["tree nuts"])),
        ("isme moongfali hai kya", Question(allergens=["moongfali"])),
        ("isme moongfali to nahi hai na?", Question(allergens=["moongfali"])),
        ("kya usme anda hai", Question(allergens=["anda"])),
        ("isme kya kya hai", Question(everything=True)),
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
    assert read(text) == asked


def test_the_name_of_a_dish_is_not_a_question_about_it():
    for text in ("peanut chikki", "any peanut chikki?", "do peanut chikki", "is there egg curry"):
        assert read(text) is None


QUESTIONS = (
    "is it ok?|is it safe?|does it contain {}?|are there {} in it|is this {} free|any {} in it?"
).split("|")
RULES = (
    "I'm allergic to {}|i am allergic|as i can't have {}|because i cant eat {}|no {} please|"
    "{} makes me ill|I avoid {}|my son is allergic|I have a {} allergy|without {} for my kid|"
    "main {} nahi khata|mujhe {} se allergy hai|{} mat dalna|I don't want {}|not for me then|"
    "isme {} nahi honi chahiye|isme {} nahi|isme {} na ho|usme {} mat dalna|jisme {} nahi ho|"
    "we never eat {}|{} is bad for me|cannot tolerate {}|my doctor said no {}|{} intolerance"
).split("|")


def test_a_question_that_also_names_a_rule_is_never_just_answered():
    for question, rule, food in itertools.product(QUESTIONS, RULES, ("nuts", "dairy", "egg")):
        for parts in ((question, rule), (rule, question)):
            text = " ".join(parts).format(food, food)
            assert read(text) is None, text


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
            "Paneer Masala Dosa: ₹180, rated 4.0, vegetarian, spice 4 of 5, contains dairy.",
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


async def test_a_question_about_one_of_the_cards(chat):
    me = await chat()
    shown = (await me.say("show me some dosas")).last("dishes")["dishes"]
    place = 1 + [dish["name"] for dish in shown].index("Peanut Podi Dosa")
    for one in (f"number {place}", f"option {place}"):
        answer = await me.say(f"is there peanut in {one}?")
        assert answer.text == "Peanut Podi Dosa contains peanut.\n\nWhich one shall I add?"
    assert answer.tools == [] and answer.cart == {}
    # A question that only a model could answer gets all that the menu says of this one.
    answer = await me.say(f"how spicy is option {place}?")
    assert answer.text.startswith("Peanut Podi Dosa: ₹120, rated 3.7, vegetarian, spice 3 of 5, ")
    assert "Plain Dosa" not in answer.text
    assert (await me.say(f"number {place}")).cart == {"Peanut Podi Dosa": 1}


async def test_a_question_about_another_card_than_the_one_offered(chat):
    """A yes adds what Genie offered, so the question has to name it again."""
    me = await chat()
    offer = await me.say("pizza under 100")
    others = [dish["name"] for dish in offer.last("dishes")["dishes"]]
    answer = await me.say("how spicy is the last one?")
    assert answer.text.startswith(f"{others[-1]}: ₹")
    offered = next(name for name in others if name in offer.text)
    assert offered != others[-1] and answer.text.endswith(f"Shall I add {offered}?")
    assert (await me.say("yes")).cart == {offered: 1}


async def test_the_names_of_many_dishes_would_fill_the_screen():
    dishes = menus.current().dishes["R901"]
    peanut, others = _about_allergens(dishes, ["peanut"])
    assert peanut == "Peanut Podi Dosa contains peanut."
    assert others == "The menu lists no peanut in the others."
    [none] = _about_allergens(dishes, ["shellfish"])
    assert none == "The menu lists no shellfish in these dishes."
    few, many = _about_a_diet(dishes, "eggetarian")
    assert few == "Chicken Dosa is not okay for eggetarians."
    assert many == "The others are okay for eggetarians."
    # With two groups of them, "the others" could be either.
    assert "others" not in " ".join(_about_allergens(dishes, ["dairy", "peanut"]))


async def test_questions_about_the_last_order(chat):
    me = await chat()
    assert (await me.say("is there dairy in my last order?")).cart == {}
    await me.say("paneer masala dosa")
    await me.say("yes")
    await me.say("something light")
    answer = await me.say("was there dairy in my last order?")
    assert answer.text.startswith("Paneer Masala Dosa contains dairy.")
    answer = await me.say("was my last order spicy?")
    assert answer.text.startswith("Paneer Masala Dosa: ₹180, rated 4.0, vegetarian, spice 4 of 5")
    answer = await me.say("what was in my last order?")
    assert answer.text.startswith(
        "That was 1 x Paneer Masala Dosa from Masala Street 1 for ₹180.\n\n"
    )
    assert answer.last("order")["items"][0]["name"] == "Paneer Masala Dosa"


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


async def test_the_last_one_without_any_cards(chat):
    """They filled the cart on the web page, so Genie has shown nothing yet."""
    me = await chat()
    await me.post("/api/cart", {"dish_id": "D9004"})
    for said in ("is the last one spicy?", "is there egg in the first one?"):
        assert "went wrong" not in (await me.say(said)).text, said
