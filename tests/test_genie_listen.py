"""What counts as a yes. This decides whether an order is placed, so the lists are long."""

import pytest

from app.genie.listen import (
    Command,
    asks_about_it,
    diet_of_speaker,
    read_command,
    says_no,
    says_yes,
    taken_back,
)


def phrases(text: str) -> list[str]:
    return [p.strip() for p in text.replace("\n", "|").split("|") if p.strip()]


YES = """
yes | Yes! | yes please | yeah | yep | yup | yesss | YESSS!! | ok | okay | okayyy | k | y | sure
sure, go ahead | go ahead | do it | place it | place the order | yes place the order | order it
yes, order it | confirm | confirmed | yes confirm | confirm the order | book it | proceed | done
looks good | sounds good | that's right | perfect | perfect, place it | yes yes | ok yes | yes.
ok please | of course | I'm sure | yes i am sure | yes sir | yes bhai | let's do it | please do
yes, place my order please | ok place this order now | yes, that's fine | yes, go ahead! | 👍 | 👍🏽
✅ | haan | haan ji | haanji | ha | ji haan | haan kar do | haan bhai order kar do | order kar do
kar do | theek hai | thik hai | theek hai kar do | mangwa do | bilkul | chalega | हाँ | जी हाँ
ठीक है
"""
NOT_YES = """
yes but make it two | yes and add a coke | yes 2 | yes, for 3 people | yes, is it spicy? | yes?
? | is it ok? | ok wait | ok cancel | ok thanks | ok what about dessert | ok so what is in it
no yes | yes no | yes 👎 | yes, not this one | yes the second one | yes to the first one
yes cancel it | yes if it arrives by 8 | yes, change the address | i said yes already but wait
sure, but less spicy | sure thing but no onions | fine, whatever | hmm ok | maybe | yesterday
okra | great | nice | order | please | it | order pizza | order the biryani
order it for tomorrow | order it with cheese | do kar do | place it in the cart
place order for 2 | confirm what? | done deal? no | make it two | go ahead and remove it
proceed to remove | do not place the order | don't place it | do it later | I don't confirm
haan lekin do | haan par kam teekha | nahi | 👎 | ha ha | haha | not yet
"""
NO = """
no | nope | nah | No! | noo | no no | no thanks | no thank you | no please | not now | later
not yet | don't | don't order | do not place it | dont place the order | cancel | cancel it
cancel the order | cancel this order please | stop | leave it | never mind | nevermind | forget it
skip it | wait | hold on | nahi | nahi chahiye | abhi nahi | mat karo | rehne do | नहीं
"""
NOT_NO = """
no onions | no peanuts please | no, make it two | no, the second one | no? | nah give me biryani
nothing | noodles | now | not spicy | later tonight? | wait what is in it | stop adding
cancel the dosa and add vada | don't want this one, something else
"""


@pytest.mark.parametrize("text", phrases(YES))
def test_a_yes(text):
    assert says_yes(text) and not says_no(text)


@pytest.mark.parametrize("text", ["", "   ", *phrases(NOT_YES), *phrases(NO), *phrases(NOT_NO)])
def test_not_a_yes(text):
    assert not says_yes(text)


@pytest.mark.parametrize("text", phrases(NO))
def test_a_no(text):
    assert says_no(text)


@pytest.mark.parametrize("text", [*phrases(NOT_NO), *phrases(YES)])
def test_not_a_no(text):
    assert not says_no(text)


@pytest.mark.parametrize(
    ("texts", "command"),
    [
        ("make it two | Make it 2 please | ok make it two instead | 2 kar do", ("quantity", 2)),
        ("make that 3 | teen plate kar do | i want 3 of those", ("quantity", 3)),
        ("change it to four portions | can you make it 4 | make them 4", ("quantity", 4)),
        ("make it a dozen", ("quantity", 12)),
        ("one more | add one more | ek aur | another one please", ("one_more", 0)),
        ("the first one | first | pehla wala | add the first one to my cart", ("pick", 1)),
        ("the second one | second | I'll take the 2nd | number 2 | option 2", ("pick", 2)),
        ("the last one", ("pick", -1)),
        ("where is my order | Where's my food? | track it | order status", ("track", 0)),
        ("mera order kahan hai | mera order kab aayega", ("track", 0)),
        ("cancel my order | please cancel the order | order cancel kar do", ("cancel", 0)),
        ("cart | show my cart | what's in my cart?", ("cart", 0)),
        ("checkout | place my order | that's all | bas", ("checkout", 0)),
        ("clear my cart | start over | remove everything", ("empty", 0)),
        ("remove the dosa | dosa hata do | take out the dosa from my cart", ("remove", 0, "dosa")),
        ("thanks | thank you so much | ok thanks | great", ("thanks", 0)),
    ],
)
def test_simple_commands(texts, command):
    for text in phrases(texts):
        assert read_command(text) == Command(*command), text


NOT_SIMPLE = """
make it two and add a coke | make the dosa two | make it spicy | make it less spicy | order 2 dosas
two masala dosas | make it under 300 | chicken biryani for two | cancel the dosa | order food | hi
i want the second one but bigger | remove onions and add extra cheese to the 2nd | something nice
where is spice house | show me biryani | good food near me | last order again | second hand | do
swap the paneer for something less spicy | cancel | status
"""


@pytest.mark.parametrize("text", ["", *phrases(NOT_SIMPLE)])
def test_everything_else_is_left_to_the_model(text):
    assert read_command(text) is None


@pytest.mark.parametrize(
    ("text", "diet"),
    [
        ("I am vegetarian", "veg"),
        ("im a pure veg", "veg"),
        ("we are jain", "jain"),
        ("hum shakahari hai", "veg"),
        ("order something spicy, I am vegetarian", "veg"),
        ("I am non vegetarian", None),
        ("I am not vegetarian", None),
        ("i want a veg biryani", None),
        ("we are ordering a veg biryani", None),
        ("my wife is vegetarian", None),
    ],
)
def test_who_they_are_is_not_what_they_order(text, diet):
    assert diet_of_speaker(text) == diet


def test_a_rule_can_be_taken_back():
    assert taken_back("peanuts are fine") == ["peanuts"]
    assert taken_back("actually non-veg is ok now") == ["nonveg"]
    assert taken_back("no peanuts") == []


def test_a_question_about_the_dish_in_the_cart():
    assert asks_about_it("is it spicy?") and asks_about_it("does the dosa contain nuts")
    assert not asks_about_it("something spicy") and not asks_about_it("what do you recommend")
