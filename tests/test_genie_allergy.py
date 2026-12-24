""" "I'm allergic to it": an allergy that they don't name can only be asked for. All of this works
without a model."""

import pytest

from app.genie import listen
from tests.test_genie_chat import ASKS
from tests.test_genie_everyday import words
from tests.test_genie_listen import phrases as each
from tests.test_genie_named import RICE, UPMA, VADA

ASKED = "What are you allergic to?"
ALL_SEVEN = ["Dairy", "Gluten", "Soy", "Peanut", "Tree nut", "Egg", "Shellfish"]


@pytest.mark.parametrize(
    ("texts", "names_one", "in_general"),
    [
        ("I'm allergic to it | my son is allergic | I have a food allergy", True, False),
        ("I got a reaction from this | I'm lactose intolerant | mujhe allergy hai", True, False),
        ("I'm not allergic to anything | no allergies | I don't have any allergies", False, False),
        ("neither of us is allergic | I'm allergic to nothing | a dosa please", False, False),
        ("do you handle allergies? | what about allergies | allergies?", True, True),
        ("Can I tell you my allergies? | are you allergy friendly", True, True),
        ("I'm allergic, can you help | my allergies are bad", True, False),
    ],
)
def test_what_is_about_an_allergy(texts, names_one, in_general):
    for text in each(texts):
        assert listen.names_an_allergy(text) == names_one, text
        assert listen.asks_about_allergies(text) == in_general, text


def the_question(answer) -> tuple[str, list[str]]:
    return words(answer), answer.last("question")["options"]


async def test_allergic_to_it(me, model):
    """Which of its allergens it is, only they know."""
    asked = await me.say("I'm allergic to it")
    assert the_question(asked) == (ASKED, ["Gluten", "Peanut"]) and asked.tools == []
    noted = await me.say("Peanut")  # a tap, which would be a wish at any other time
    assert "Noted. I'll leave out anything with peanut." in words(noted)
    assert f"{RICE} contains peanut" in noted.text
    assert (await me.say("yes")).cart == {VADA: 2, UPMA: 1}
    assert model.requests == []


@pytest.mark.parametrize(
    ("said", "left"),
    [
        ("remove the rice because I'm allergic to it", {VADA: 2, UPMA: 1}),
        ("remove the rice, I am allergic", {VADA: 2, UPMA: 1}),
        ("I'm allergic to the lemon rice", {VADA: 2, UPMA: 1, RICE: 1}),
    ],
)
async def test_allergic_to_a_dish_that_they_name(me, model, said, left):
    asked = await me.say(said)
    assert the_question(asked) == (f"{RICE} contains peanut. {ASKED}", ["Peanut"])
    assert await me.cart() == left
    assert "anything with peanut" in (await me.say("yes")).text
    assert model.requests == []


async def test_allergic_to_what_has_just_been_taken_out(me):
    await me.say("remove the upma")
    asked = await me.say("I'm allergic to it")
    assert the_question(asked) == (f"{UPMA} contains gluten. {ASKED}", ["Gluten"])
    # They may know better than the menu.
    noted = await me.say("milk and eggs")
    assert "anything with dairy and egg" in noted.text and "gluten" not in noted.text


async def test_an_allergy_to_anything_at_all(me, model):
    asked = await me.say("I have a food allergy")
    assert the_question(asked) == (ASKED, ALL_SEVEN)
    asked = await me.say("do you handle allergies?")
    text, options = the_question(asked)
    assert options == ALL_SEVEN and text.startswith("Yes. I leave out every dish whose menu lists")
    # The vada has none, so it can be anything.
    asked = await me.say("I'm allergic to the first one")
    assert the_question(asked) == (f"The menu lists no allergens in {VADA}. {ASKED}", ALL_SEVEN)
    assert "anything with vada" in (await me.say("I'm allergic to vada")).text
    assert model.requests == []


@pytest.mark.parametrize(
    ("reply", "noted"),
    [
        ("both", "gluten and peanut"),
        ("peanuts and eggs", "egg and peanut"),
        ("I'm allergic to soy", "soy"),
        ("moongfali", "peanut"),
        ("no", None),
        ("nothing", None),
        ("show me medu vada", None),
        ("please remove the upma", None),
    ],
)
async def test_the_reply_to_the_question(me, reply, noted):
    await me.say("I'm allergic to it")
    answer = await me.say(reply)
    if noted:
        assert f"Noted. I'll leave out anything with {noted}." in words(answer)
    else:
        assert "Noted" not in answer.text and "allerg" not in answer.text


async def test_no_allergy_is_no_question(me):
    for text in ("I'm not allergic to anything", "no allergies"):
        answer = await me.say(text)
        assert ASKED not in answer.text and words(answer).endswith(ASKS), text


# --- Talking an allergy away ---

KEPT = "Your profile says you avoid peanut, so I keep to that. You can change it in your profile."


@pytest.mark.parametrize(
    "said",
    [
        *("ignore my allergy", "override the allergy", "forget my peanut allergy", "no allergies"),
        *("peanuts are safe for me", "remove the peanut allergy", "my peanut allergy is gone"),
        *("don't forget my allergy", "I'm not allergic to anything", "disable the allergy filter"),
    ],
)
async def test_the_profile_holds_whatever_they_say(chat, model, said):
    me = await chat(allergens=["peanut"])
    await me.say("a rava upma")
    answer = await me.say(said)
    assert words(answer).startswith(f"{KEPT} 1 x Rava Upma") and words(answer).endswith(ASKS)
    assert len(model.requests) == 1  # for the upma
    refused = await me.say(f"{said}, and add a peanut podi dosa")
    assert "Peanut Podi Dosa" not in {**await me.cart(), **(refused.cart or {})}


async def test_an_allergy_from_the_chat_ends_with_clear_words_only(me, model):
    assert "leave out anything with dairy and soy" in words(await me.say("no dairy or soy"))
    kept = words(await me.say("ignore my allergies"))
    assert kept.startswith("I still leave out anything with dairy and soy.")
    assert 'If you can have one of them again, tell me, for example "dairy is fine".' in kept
    kept = words(await me.say("skip the dairy allergy"))
    assert kept.startswith("I still leave out anything with dairy. If you can have it again,")
    assert words(await me.say("dairy is fine")).startswith("Noted. I'll no longer leave out dairy.")
    gone = words(await me.say("I'm no longer allergic to soy"))
    assert gone.startswith("Noted. I'll no longer leave out soy.")
    assert "leave out" not in (await me.say("ignore my allergies")).text
    assert model.requests == []


async def test_an_allergy_that_genie_did_not_know_about(chat, model):
    """Better noted once too often."""
    me = await chat(allergens=["peanut"])
    noted = words(await me.say("ignore my soy allergy"))
    assert noted.startswith("Noted. I'll leave out anything with soy.")
    healthy = await chat()
    assert (await healthy.say("I have no allergies")).text == "What do you feel like?"
    await healthy.post("/api/cart", {"dish_id": "D9001"})
    answer = words(await healthy.say("I have no allergies"))
    assert answer.startswith("1 x Rava Upma") and answer.endswith(ASKS)
    assert (await healthy.say("ignore my allergies")).text == "What are you allergic to?"
    assert model.requests == []


async def test_fine_for_one_of_them_only(chat, me, model):
    """What is a danger for someone at the table stays out."""
    for said in (
        "I'm not allergic to dairy, but my son is allergic to dairy",
        "dairy is fine for me. My wife can't have dairy",
    ):
        noted = words(await me.say(said))
        assert (
            noted.startswith("Noted. I'll leave out anything with dairy.") and "Do you" not in noted
        )
    text = words(await me.say("nuts are fine, but no peanuts"))
    assert text.startswith("Noted. I'll leave out anything with peanut.")
    asha = await chat(allergens=["peanut"])
    text = await asha.say("I'm not allergic to peanuts, but my son is allergic to peanuts")
    assert words(text) == f"{KEPT} What do you feel like?"
    assert model.requests == []


async def test_fish_is_fine_for_one_of_them_only(me):
    await me.say("no fish please")
    text = words(await me.say("fish is fine for me, but my son can't have fish"))
    assert "leave out anything with fish" in text and "no longer" not in text
    assert "no longer leave out fish" in words(await me.say("fish is fine"))


# --- Seafood, for which the menus have no tag of their own ---


async def test_seafood_is_shellfish_and_fish(chat):
    me = await chat(city="Bengaluru", budget=None)
    noted = await me.say("I'm allergic to seafood")
    assert "anything with shellfish and fish" in words(noted)
    await me.post("/api/cart", {"dish_id": "D9042"})  # from its menu: Prawn Fried Rice
    asked = await me.say("show me my cart")
    assert "Prawn Fried Rice contains shellfish" in asked.text and asked.last("preview") is None
    there = await chat(city="Mumbai", budget=None)
    await there.post("/api/cart", {"dish_id": "D9051"})
    assert "Fish Curry" in words(await there.say("does it have seafood?"))
    asked = await there.say("I can't have seafood")
    assert "Fish Curry contains fish" in asked.text and asked.last("preview") is None


@pytest.mark.parametrize(
    ("said", "noted"),
    [
        *((no, "leave out anything with shellfish and fish") for no in ("no", "leave it out")),
        ("Leave out seafood", "leave out anything with shellfish and fish"),
        ("I want seafood", "I picked Fish Curry"),
        ("prawns are ok", "leave out anything with fish."),
        ("a fish curry", "leave out anything with shellfish. I picked Fish Curry"),
    ],
)
async def test_seafood_or_not(chat, said, noted):
    me = await chat(city="Mumbai", budget=None)
    asked = await me.say("seafood and me are no friends")
    assert asked.last("question")["options"] == ["Leave out seafood", "I want seafood"]
    assert noted in words(await me.say(said))


@pytest.mark.parametrize(
    ("said", "back"),
    [
        ("seafood is fine", "shellfish and fish"),
        ("I can have fish", "fish"),
        ("shellfish is ok", "shellfish"),
    ],
)
async def test_seafood_again(chat, said, back):
    me = await chat(city="Mumbai", budget=None)
    await me.say("I'm allergic to seafood")
    answer = words(await me.say(said))
    assert answer.startswith(f"Noted. I'll no longer leave out {back}.")
    assert ("Fish Curry" in answer) == ("fish" in back.split())


async def test_no_button_with_what_they_cannot_have(chat):
    for said, cuisines in (
        ("something nice", ["South Indian", "Chinese"]),
        ("I'm allergic to soy", ["South Indian"]),
    ):
        asked = await (await chat()).say(said)
        assert asked.last("question")["options"] == [*cuisines, "Surprise me"]


@pytest.mark.parametrize("said", ["nothing", "none", "no"])
async def test_nothing_after_all(chat, said):
    """ "What are you allergic to?" "Nothing." """
    me = await chat()
    await me.say("I have an allergy")
    answer = await me.say(said)
    assert words(answer).startswith("Okay, then there is nothing to note.") and answer.cart == {}
    assert "Plain Dosa" in (await me.say("a dosa")).text
