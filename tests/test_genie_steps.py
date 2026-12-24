"""Several wishes in one message, and what people say about the cards that Genie shows. All of this
works without a model."""

import pytest

from tests.test_genie_chat import ASKS
from tests.test_genie_everyday import words
from tests.test_genie_listen import phrases as each
from tests.test_genie_named import RICE, UPMA, VADA

BIG_VADA, BIG_UPMA = "Medu Vada (Large)", "Rava Upma (Large)"
WITHOUT_RICE = {VADA: 2, UPMA: 1}


def flat(*rows) -> list[tuple]:
    """Several messages with the same result are one row, with | between them."""
    return [(text, *result) for texts, *result in rows for text in each(texts)]


def cards(answer) -> list[str]:
    return [dish["dish_id"] for dish in answer.last("dishes")["dishes"]]


def options(answer) -> list[str]:
    return answer.last("question")["options"]


# --- Several wishes ---


@pytest.mark.parametrize(
    ("text", "cart"),
    flat(
        ("remove the upma make the vada three", {VADA: 3, RICE: 1}),
        ("one vada less and one upma more", {VADA: 1, UPMA: 2, RICE: 1}),
        ("more vada less upma | vada x3, less upma", {VADA: 3, RICE: 1}),
        ("vada x3 and upma x2 | make it 3 vadas, 2 upmas", {VADA: 3, UPMA: 2, RICE: 1}),
        ("the vada make it three | the vada, make it 3", {VADA: 3, UPMA: 1, RICE: 1}),
        ("the upma, make it 2 and the rice, remove it", {VADA: 2, UPMA: 2}),
        ("make the upma large and make it 2", {VADA: 2, BIG_UPMA: 2, RICE: 1}),
        ("make the upma large, make it 2 and remove the rice", {VADA: 2, BIG_UPMA: 2}),
        ("remove the upma and make the upma 3", {VADA: 2, RICE: 1}),
        ("remove the vada and the upma and make the rice 2", {RICE: 2}),
        ("don't remove the vada, remove the upma", {VADA: 2, RICE: 1}),
        ("the vada is fine and make the upma 2", {VADA: 2, UPMA: 2, RICE: 1}),
        ("take 5 vadas off and add one more upma", {UPMA: 2, RICE: 1}),
        ("change vada to 3 and remove the others | make the vada 3, remove the rest", {VADA: 3}),
        ("order the vada only | only the vada please | make it only the vada", {VADA: 2}),
        ("make them all two | two of each", {VADA: 2, UPMA: 2, RICE: 2}),
        ("the rice, the upma, remove them", {VADA: 2}),
        ("the upma was a mistake | upma galti se add ho gaya", {VADA: 2, RICE: 1}),
        ("i added the upma by mistake | i accidentally added the upma", {VADA: 2, RICE: 1}),
        ("that upma was a mistake, please cancel it", {VADA: 2, RICE: 1}),
        ("remove the upma, i don't want it", {VADA: 2, RICE: 1}),
        ("remove the rice and swap it for something milder", WITHOUT_RICE | {BIG_VADA: 1}),
        # Where they stand
        ("remove the first and the last one | remove 1 and 3 | drop the 1st, 3rd", {UPMA: 1}),
        ("remove 1, 3 | remove numbers 1 & 3", {UPMA: 1}),
        ("make the rice 3, no wait, 4", {VADA: 2, UPMA: 1, RICE: 4}),
        ("make the first and the second one three", {VADA: 3, UPMA: 3, RICE: 1}),
        ("the cheapest one, make it 2", {VADA: 2, UPMA: 2, RICE: 1}),
        # A reason is no wish of its own.
        ("take out the rice because it is too spicy", WITHOUT_RICE),
        ("the rice is too spicy remove it | the rice is too spicy, remove it", WITHOUT_RICE),
        ("remove the rice, it is too spicy | remove the rice, it's too expensive", WITHOUT_RICE),
        ("remove the rice since we don't need it | the rice remove it", WITHOUT_RICE),
        # The order waits for a yes to what is in the cart now.
        ("cancel the rice and place the order | remove the rice and order it", WITHOUT_RICE),
        ("remove the rice then yes | yes but remove the rice | no, remove the rice", WITHOUT_RICE),
        ("yes and make the vada 3", {VADA: 3, UPMA: 1, RICE: 1}),
    ),
)
async def test_several_wishes(me, model, text, cart):
    await me.say("show me my order")
    answer = await me.say(text)
    assert await me.cart() == cart
    assert words(answer).endswith(ASKS) and answer.text.count(ASKS) == 1
    # What they are asked about is the cart after the last step.
    assert {x["name"]: x["quantity"] for x in answer.last("preview")["items"]} == cart
    assert "place_order" not in answer.tools and model.requests == []


@pytest.mark.parametrize(
    ("text", "noted"),
    flat(
        ("take out the rice because it has nuts | the rice has nuts, remove it", "tree nut"),
        ("remove the rice as I'm allergic to nuts", "tree nut"),
        ("my son is allergic to peanuts so remove the rice", "peanut"),
    ),
)
async def test_a_reason_can_hold_a_rule(me, model, text, noted):
    answer = await me.say(text)
    assert await me.cart() == WITHOUT_RICE
    assert "Noted. I'll leave out anything with peanut" in answer.text and noted in answer.text
    assert model.requests == []


async def test_two_that_should_be_different(me, model):
    """Each of them gets its own answer."""
    answer = await me.say("make the upma cheaper and the rice milder")
    assert answer.cart == {VADA: 2, UPMA: 1, BIG_VADA: 1}
    assert f"I found nothing cheaper, so {UPMA} stays in your cart." in answer.text
    assert f"I swapped {RICE} (spice 2 of 5) for {BIG_VADA} (spice 1 of 5)." in answer.text
    assert answer.text.count(ASKS) == 1 and model.requests == []


@pytest.mark.parametrize(
    ("text", "avoids", "cart"),
    [
        ("i don't want upma i want vada", "upma", {VADA: 2, UPMA: 1, RICE: 1}),
        ("more vada, no upma", "upma", {VADA: 3, UPMA: 1, RICE: 1}),
        ("no upma, i want 3 vada", "upma", {VADA: 3, UPMA: 1, RICE: 1}),
        ("nobody likes the rice", "rice", {VADA: 2, UPMA: 1, RICE: 1}),
    ],
)
async def test_a_food_that_they_dont_want(me, text, avoids, cart):
    """It could also be about every dish with it, so it is noted, and they are asked."""
    answer = await me.say(text)
    assert f"Noted. I'll leave out anything with {avoids}." in answer.text
    assert words(answer).endswith("Shall I take that out?") and await me.cart() == cart
    left = (await me.say("yes")).cart
    assert left == {name: n for name, n in cart.items() if avoids not in name.lower()}


async def test_the_first_change_leaves_two_for_the_second(me):
    asked = await me.say("remove the upma and make it three")
    assert words(asked) == "3 of what?" and options(asked) == [VADA, RICE]
    assert (await me.say("the rice")).cart == {VADA: 2, RICE: 3}


async def test_what_is_new_is_added_too(me):
    answer = await me.say("remove the upma add a medu vada large")
    assert answer.cart == {VADA: 2, BIG_VADA: 1, RICE: 1}
    await me.say("i want medu vada")  # and there are two already
    assert await me.cart() == {VADA: 2, BIG_VADA: 1, RICE: 1}


async def test_the_others_need_one_that_stays(me, model):
    asked = await me.say("remove the others")
    assert asked.tools == [] and options(asked) == [f"Only the {x}" for x in (VADA, UPMA, RICE)]
    assert (await me.say(options(asked)[1])).cart == {UPMA: 1}
    assert model.requests == []


# --- The cards on the screen ---


@pytest.fixture
async def shown(me, model):
    """Three upmas: a regular one for ₹90, and two large ones, of which the first is the
    spiciest and the second the most expensive."""
    assert cards(await me.say("show me rava upma")) == ["D9064", "D9065", "D9066"]
    model.requests.clear()
    return me


async def test_an_opinion_is_only_the_reason(me):
    """ "Too spicy" alone asks for a milder one. Here they want it gone."""
    answer = await me.say("the rice is too spicy, take it out and make the vada three")
    assert "swapped" not in answer.text and await me.cart() == {VADA: 3, UPMA: 1}


async def test_it_is_still_the_same_dish_after_a_remark(me):
    await me.say("the upma looks great, I'm really hungry, make it two")
    assert await me.cart() == {VADA: 2, UPMA: 2, RICE: 1}


async def changed(me) -> dict[str, int]:
    """What is not in the cart as it was before."""
    now = {x["dish_id"]: x["quantity"] for x in (await me.get("/api/cart"))["items"]}
    before = {"D9061": 2, "D9064": 1, "D9067": 1}
    return {dish: now.get(dish, 0) for dish, _ in now.items() ^ before.items()}


@pytest.mark.parametrize(
    ("text", "change"),
    flat(
        ("the cheapest one | cheapest | the mildest please | I'll take the first", {"D9064": 2}),
        ("the spiciest one | the second one looks good | number 2", {"D9065": 1}),
        ("two of the second one | make the second one two | the second one x2", {"D9065": 2}),
        ("the most expensive one | the third one please | the last one", {"D9066": 1}),
        ("the first and the last one | 1 and 3 | 1, 3 | the 1st & 3rd", {"D9064": 2, "D9066": 1}),
        ("make number 2 2 | make item two 2", {"D9065": 2}),
        ("both large ones | the last two | the second and third", {"D9065": 1, "D9066": 1}),
        ("all of the large ones | both the large ones", {"D9065": 1, "D9066": 1}),
        ("all of them | all three | each of them", {"D9064": 2, "D9065": 1, "D9066": 1}),
        ("the best rated one | the highest rated", {"D9064": 2}),
        # These can only be about the cart.
        ("remove the second one | take the 2nd one out", {"D9064": 0}),
        ("one more vada | make the vada 3", {"D9061": 3}),
        ("remove the lemon rice and add the second one", {"D9067": 0, "D9065": 1}),
        ("the first one please, and remove the vada", {"D9064": 2, "D9061": 0}),
    ),
)
async def test_one_of_the_cards(shown, model, text, change):
    answer = await shown.say(text)
    assert await changed(shown) == change
    assert words(answer).endswith(ASKS) and "place_order" not in answer.tools
    assert model.requests == []


@pytest.mark.parametrize(
    ("text", "answer"),
    flat(
        ("how much is the cheapest one? | which one is the cheapest? | which one is cheaper", UPMA),
        ("which one is rated higher? | which one has the best rating?", UPMA),
        ("which one is less spicy? | what is the first one like", UPMA),
        ("is the last one spicy? | what about the third one | is the dearest one good", "₹130"),
        ("which one is the spiciest? | is the second one spicy", "₹120"),
        ("is the upma good? | how much are the first and the second one", "₹120"),
        ("is there gluten in the last one?", f"{BIG_UPMA} contains gluten."),
        ("how much is the vada?", f"{VADA}: ₹100"),
    ),
)
async def test_a_question_about_a_card_adds_nothing(shown, text, answer):
    said = await shown.say(text)
    assert answer in words(said) and words(said).endswith("Which one shall I add?")
    assert await changed(shown) == {}
    await shown.say("the third one")  # is still about the cards
    assert await changed(shown) == {"D9066": 1}


async def test_the_card_that_they_mean_is_asked_for(shown, model):
    asked = await shown.say("the upma")
    assert words(asked) == "Which one?"
    assert options(asked) == [UPMA, "The second one", "The third one"]
    asked = await shown.say("2 of the large one")
    assert options(asked) == ["2 of the second one", "2 of the third one"]
    assert await changed(shown) == {}
    await shown.say(options(asked)[1])
    assert await changed(shown) == {"D9066": 2} and model.requests == []


async def test_no_clear_card(shown):
    for text, reply in [
        ("both of them", "Which one shall I add?"),
        ("the first or the second one", "Which one shall I add?"),
        ("the sixth one", "I only showed 3. Which one do you mean?"),
    ]:
        assert words(await shown.say(text)) == reply and await changed(shown) == {}, text


@pytest.mark.parametrize(
    ("text", "left"),
    flat(
        ("I don't like the first one | not the first one | skip the 1st one", ["D9065", "D9066"]),
        ("not the second one | the second one is too spicy", ["D9064", "D9066"]),
        ("the last one is too expensive | cheaper than the third one", ["D9064", "D9065"]),
        ("something spicier than the third one", ["D9065"]),
        ("cheaper than the second one | something milder than the last one", ["D9064"]),
    ),
)
async def test_fewer_cards(shown, model, text, left):
    """While Genie asks which one, this is about the cards, and not about the cart."""
    answer = await shown.say(text)
    assert cards(answer) == left and "these are left. Which one shall I add?" in words(answer)
    assert await changed(shown) == {} and model.requests == []
    await shown.say("the first one")
    assert set(await changed(shown)) == {left[0]}


async def test_something_cheaper_than_the_cards(me, model):
    assert cards(await me.say("show me medu vada")) == ["D9061", "D9062", "D9063"]
    model.requests.clear()
    cheaper = await me.say("something cheaper")
    assert cards(cheaper) == ["D9064"] and words(cheaper).startswith("These are cheaper.")
    nothing = await me.say("is there anything cheaper?")
    assert words(nothing) == "I found nothing cheaper. Which one shall I add?"
    assert await me.cart() == {VADA: 2, UPMA: 1, RICE: 1}
    # But "it" is in the cart.
    asked = await me.say("make it cheaper")
    assert options(asked)[0] == f"Swap {VADA} for something cheaper"


async def test_nothing_is_less_spicy_than_not_at_all(shown):
    answer = await shown.say("something less spicy")
    assert words(answer) == "I found nothing less spicy. Which one shall I add?"
    assert "Which one shall I add?" in words(await shown.say("spicier please"))
    assert await changed(shown) == {}
