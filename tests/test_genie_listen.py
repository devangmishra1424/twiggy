"""What counts as a yes. This decides whether an order is placed, so the lists are long."""

import pytest

from app.core.hindi import in_latin
from app.genie.listen import (
    asks_about_it,
    diet_of_speaker,
    is_about_an_order,
    only_looks,
    says_no,
    says_yes,
    taken_back,
    wanted,
)
from app.genie.phrases import Command, chosen, corrected, read_command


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
ठीक है | हाँ, ऑर्डर कर दो। | yes thanks | yes please, thank you so much | great, yes | sure, thanks!
cool, go ahead | go ahead and order | go ahead and place the order | go ahead and order it
"""
NOT_YES = """
yes but make it two | yes and add a coke | yes 2 | yes, for 3 people | yes, is it spicy? | yes?
? | is it ok? | ok wait | ok cancel | ok thanks | ok what about dessert | ok so what is in it
no yes | yes no | yes 👎 | yes, not this one | yes the second one | yes to the first one
yes cancel it | yes if it arrives by 8 | yes, change the address | i said yes already but wait
sure, but less spicy | sure thing but no onions | fine, whatever | hmm ok | maybe | yesterday
okra | great | nice | order | please | it | order pizza | order the biryani
order it for tomorrow | go ahead and order 2 | go ahead and order tomorrow | actually no | send it
order it with cheese | do kar do | place it in the cart
place order for 2 | confirm what? | done deal? no | make it two | go ahead and remove it
proceed to remove | do not place the order | don't place it | do it later | I don't confirm
haan lekin do | haan par kam teekha | nahi | 👎 | ha ha | haha | not yet | great, thanks | cool
no thanks | fine, thanks | ok great | done, thanks | yes thanks but no onions | दो कर दो | मत करो
"""
NO = """
no | nope | nah | No! | noo | no no | no thanks | no thank you | no please | not now | later
not yet | don't | don't order | do not place it | dont place the order | cancel | cancel it
cancel the order | cancel this order please | stop | leave it | never mind | nevermind | forget it
skip it | wait | hold on | nahi | nahi chahiye | abhi nahi | mat karo | rehne do | नहीं | मत करो
"""
NOT_NO = """
no onions | no peanuts please | no, make it two | no, the second one | no? | nah give me biryani
nothing | noodles | now | not spicy | later tonight? | wait what is in it | stop adding
cancel the dosa and add vada | don't want this one, something else
"""


@pytest.mark.parametrize("text", phrases(YES))
def test_a_yes(text):
    text = in_latin(text)
    assert says_yes(text) and not says_no(text)


@pytest.mark.parametrize("text", ["", "   ", *phrases(NOT_YES), *phrases(NO), *phrases(NOT_NO)])
def test_not_a_yes(text):
    assert not says_yes(in_latin(text))


@pytest.mark.parametrize("text", phrases(NO))
def test_a_no(text):
    assert says_no(in_latin(text))


@pytest.mark.parametrize("text", [*phrases(NOT_NO), *phrases(YES)])
def test_not_a_no(text):
    assert not says_no(in_latin(text))


@pytest.mark.parametrize(
    ("texts", "command"),
    [
        ("make it two | Make it 2 please | ok make it two instead | 2 kar do", ("quantity", 2)),
        ("make that 3 | teen plate kar do | i want 3 of those", ("quantity", 3)),
        ("change it to four portions | can you make it 4 | make them 4", ("quantity", 4)),
        ("make it a dozen", ("quantity", 12)),
        ("yes, but make it three | oh wait, no, make it three | तीन कर दो", ("quantity", 3)),
        ("one more | add one more | 1 more please | ek aur | ek aur chahiye", ("more", 1)),
        ("another one please | another | aur ek dena", ("more", 0)),  # and 0 counts as one
        ("2 more | add two more | two more of those please | do aur", ("more", 2)),
        ("2 extra | two extra portions", ("more", 2)),
        ("one less | remove one | take one off | drop one of them | ek hata do", ("less", 1)),
        ("ek kam karo | ek kam", ("less", 0)),
        ("just one please | only one | sirf ek", ("quantity", 1)),
        ("double it | make it double | double the order | twice as much", ("times", 2)),
        ("change the quantity | increase the quantity | fewer portions", ("how_many", 0)),
        (
            "make it large | a bigger one please | can I get a large one | large",
            ("size", 0, "large"),
        ),
        ("smaller portion | make it regular | the small one", ("size", 0, "regular")),
        ("undo | undo that | put it back | go back", ("undo", 0)),
        ("change my order | can I edit the order? | I want to change something", ("change", 0)),
        ("the first one | first | pehla wala | add the first one to my cart", ("pick", 1)),
        ("the second one | second | I'll take the 2nd | number 2 | option 2", ("pick", 2)),
        ("also the second one | the second one too | add option 2 as well", ("pick", 2)),
        ("number two | Option two please | I'll take number do", ("pick", 2)),  # as phones hear it
        ("the last one", ("pick", -1)),
        ("swap it for something less spicy | change it to a milder one", ("swap", 0)),
        (
            "make it less spicy | can you make it a bit cheaper? | Find something cheaper",
            ("swap", 0),
        ),
        ("too spicy | that's too expensive | it looks way too hot for me | milder", ("swap", 0)),
        ("something else | show me something different please | other options?", ("others", 0)),
        ("No, something else | not that one | another one instead", ("others", 0)),
        ("I don't like it | I don't like this one", ("others", 0)),
        ("what else do you have? | show more | any other dishes | aur dikhao", ("others", 0)),
        ("the same again please | get me the same as last time | order again", ("again", 0)),
        ("last order again | repeat my last order | reorder | wahi dobara", ("again", 0)),
        ("where is my order | Where's my food? | track it | order status", ("track", 0)),
        ("show me my order | my order | what's my order now? | review the order", ("order", 0)),
        ("show my order again | can I see my order?", ("order", 0)),
        (
            "mera order kahan hai | mera order kab aayega | kab aayega | kitna time lagega",
            ("track", 0),
        ),
        ("status | when will it come? | how long will it take | how much longer", ("track", 0)),
        ("is it on its way? | has my order been delivered | where is the rider", ("track", 0)),
        ("my order hasn't arrived yet | is my food ready", ("track", 0)),
        ("what did I order? | what was in my last order", ("last", 0)),
        ("my orders | show me my past orders | order history", ("orders", 0)),
        ("cancel my order | please cancel the order | order cancel kar do", ("cancel", 0)),
        ("I want to cancel | can I cancel my order? | stop the order", ("may_cancel", 0)),
        ("don't send it | I changed my mind | I don't want it anymore", ("may_cancel", 0)),
        ("cancel everything", ("may_cancel", 0)),
        ("cart | show my cart | what's in my cart? | what do I have in my cart", ("cart", 0)),
        ("is my cart empty | is there anything in my basket | mere cart mein kya hai", ("cart", 0)),
        ("what's the total? | total | how much do I have to pay | total bill", ("total", 0)),
        ("how much is my order | kitna hua | how much is everything", ("total", 0)),
        ("how much is it | how much does it cost?", ("total", 0)),
        ("checkout | place my order | that's all | bas", ("checkout", 0)),
        ("proceed to checkout | complete my order | I'm done | that's everything", ("checkout", 0)),
        ("buy it | pay now | send it | I want to order this", ("checkout", 0)),
        ("clear my cart | start over | remove everything", ("empty", 0)),
        ("clear everything | remove all items | a new order | cart khali karo", ("empty", 0)),
        ("show me the menu | what else do they have", ("menu", 0)),
        ("is the restaurant good? | who makes it | which restaurant is it from", ("place", 0)),
        ("why this one? | why did you pick that", ("why", 0)),
        ("which restaurants are open now | what cuisines do you have", ("open", 0)),
        ("what do you recommend? | what's good here | which one is the best", ("best", 0)),
        ("what should I eat | any suggestions? | recommend something", ("best", 0)),
        ("show me something to eat | show me some good food | suggest dishes for me", ("best", 0)),
        ("help | what can you do | how does this work", ("help", 0)),
        ("remove the dosa | dosa hata do | take out the dosa from my cart", ("remove", 0, "dosa")),
        ("cancel the dosa", ("remove", 0, "dosa")),
        ("thanks | thank you so much | ok thanks | great", ("thanks", 0)),
    ],
)
def test_simple_commands(texts, command):
    for text in phrases(texts):
        assert read_command(in_latin(text)) == Command(*command), text


NOT_SIMPLE = """
make it two and add a coke | make it spicy | order 2 dosas
two masala dosas | make it under 300 | chicken biryani for two | order food | hi
i want the second one but bigger | remove onions and add extra cheese to the 2nd | something nice
where is spice house | show me biryani | good food near me | my last order | second hand | do
cancel | swap the paneer for a chicken dosa | something less spicy with rice
the same | the same but without egg | order again from spice house | say that again
is it cheaper | is there a cheaper restaurant | why is it not so spicy | which one is less spicy
two milder dosas | what's in it | is it good | total chaos | large pizza | change my address
who are you | are you a real person | make it jain | change the plan | another upma and a coke
where is spice house 7 | when is lunch | how long is a dosa | one more and a coke
send it to my office | pay by card | order now for tomorrow | clear soup | make me a dosa
what do you recommend under 200 | what's good for a cold | best biryani | the best place for dosa
show me the menu of spice house 7 | is the biryani good | why is it so expensive
I want to cancel the dosa and add a vada
"""


@pytest.mark.parametrize("text", ["", *phrases(NOT_SIMPLE)])
def test_everything_else_is_left_to_the_model(text):
    assert read_command(text) is None


def test_a_bare_number_answers_the_question():
    """After "Shall I place this order?" it is how many of it. After "Which one?" it is that one."""
    for text in ("2", "two please", "just 2", "2 plates"):
        assert read_command(text, ordering=True) == Command("quantity", 2)
    assert read_command("2", choosing=True) == Command("pick", 2)
    assert read_command("2") is None and read_command("2 dosas", ordering=True) is None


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


@pytest.mark.parametrize(
    ("kind", "yes", "no"),
    [
        ("add", "Yes, add it | add that one | I'll take it | switch", "no | no thanks"),
        ("add", "Yes, switch | yes, empty it", "No, keep my cart"),
        ("take_out", "Yes, take it out | remove them", "No, keep it"),
        (
            "cancel",
            "Yes, cancel it | cancel | cancel my order",
            "No, keep it | keep my order | don't cancel my order | no, don't cancel the order",
        ),
        ("again", "repeat it | order that one again | send it", "no thanks | not now"),
        ("card", "", "nothing | I don't want to order | we don't want any of these"),
        ("over_limit", "Yes, that's fine | show me the order anyway", "no"),
        ("order", "", "cancel my order | don't order it | stop the order"),
        ("add", "I'll have it", "don't order it | cancel it | cancel"),
    ],
)
def test_answers_that_depend_on_the_question(kind, yes, no):
    for text in phrases(yes):
        assert says_yes(text, kind), text
        assert not says_yes(text) or text == "Yes, that's fine"  # no yes to an order
    for text in phrases(no):
        assert says_no(text, kind) and not says_yes(text, kind), text


def test_cancelling_an_order_is_no_answer_to_another_question():
    for text in phrases("cancel my order | stop my order | order cancel | no, cancel the order"):
        for kind in ("add", "card", "take_out", "over_limit", "share"):
            assert not says_no(text, kind), text


def test_not_wanting_anything_does_not_keep_an_order():
    for text in phrases("I don't want to order | I don't want anything"):
        assert says_no(text) and says_no(text, "add"), text
        assert not says_no(text, "cancel") and not says_yes(text, "cancel"), text


def test_whether_they_mean_an_order_that_is_there():
    for text in phrases("""cancel my order | I want to cancel my order | order cancel karo
                        I don't want that order | please don't send the order | stop my order"""):
        assert is_about_an_order(text), text
    for text in phrases("""cancel | don't order it | I don't want to order | no need to order it
                        cancel, don't order | stop, I do not want to order this | I want it"""):
        assert not is_about_an_order(text), text


FINE_AGAIN = """
peanuts are fine | Peanuts are fine now. | actually, peanuts are ok | I'm ok with peanuts
no problem with peanuts | I have no issues with peanuts | I'm not allergic to peanuts
peanuts are okay for me | peanuts are fine, order the first one | I can eat peanuts
oh no, peanuts are fine! | peanuts are safe for me | my doctor says peanuts are safe for me now
I'm no longer allergic to peanuts | I am not allergic to peanuts any more | peanuts are fine please
My peanuts allergy is gone. | I don't have a peanuts allergy | I no longer have a peanuts allergy
remove the peanuts allergy | please delete my peanuts allergy | take peanuts off my allergy list
remove peanuts from my allergies
"""
NOT_FINE = """
no peanuts | not ok with peanuts | I'm not ok with peanuts | I am not fine with peanuts
never ok with peanuts | peanuts are not fine | peanuts aren't fine | are peanuts ok? | peanuts
I don't think peanuts are ok | peanuts are fine? | not sure if peanuts are fine | is peanut fine
you said peanuts are fine | if peanuts are fine then ok | peanuts are fine for my friend
peanuts are fine for him, not for me | I can't eat peanuts | I can eat anything except peanuts
my son is allergic, I am not allergic to peanuts like him | nobody said peanuts are ok
ignore my peanuts allergy | forget the peanuts allergy | override my peanuts allergy
are peanuts safe | my peanuts allergy is bad | I have a peanuts allergy
don't remove my peanuts allergy | my doctor never said peanuts are safe
the doctor asked if peanuts are safe for me
"""


def test_only_a_clear_statement_lifts_a_rule():
    for text in phrases(FINE_AGAIN):
        assert taken_back(text)[0] == ["peanuts"], text
    for text in phrases(NOT_FINE):
        assert taken_back(text)[0] == [], text
    assert taken_back("dairy is fine and non-veg is ok now") == (["dairy", "nonveg"], "")
    foods, rest = taken_back("I'm not allergic to nuts, but my son is allergic to nuts")
    assert foods == ["nuts"] and "my son is allergic to nuts" in rest


@pytest.mark.parametrize(
    ("said", "meant"),
    [
        ("make it two, no wait, three | make it two... no, make it three", "make it three"),
        ("make it two, actually three | Make it two, I mean three", "make it three"),
        ("two dosas, no, three please", "three dosas please"),
        ("I want 2 dosas, sorry, make that 3", "I want 3 dosas"),
        ("a dosa under 300, oh sorry, 400", "a dosa under 400"),
        ("2 vadas and 3 dosas, sorry 4", "2 vadas and 4 dosas"),
        ("2 vadas 3 dosas, sorry, 4", "2 vadas 4 dosas"),
        ("the first one, no, the second one", "the second one"),
    ],
)
def test_the_last_word_counts_when_they_correct_themselves(said, meant):
    for text in phrases(said):
        assert corrected(text).lower() == meant.lower(), text


def test_what_is_no_correction():
    for text in phrases("""
    two or three | the second one, no, two | a thali, no paneer | two dosas, no onions
    I want 2, wait, is it spicy? | 2 dosas, no, 3 vadas | what do you have, no wait, two
    not two, three | yes, no, 2 | make it 2. No | 2 dosas, no 3rd one | two, three
    """):
        assert corrected(text) == text


def test_who_only_looks_around():
    for text in phrases("""
    show me some desserts | what dosas do they have? | which biryani is good here? | dosa ideas
    any idea for dinner? | suggest something light | kuch accha batao | list the starters
    """):
        assert only_looks(text), text
    for text in phrases("""
    get me a dessert | show me the dosas and order the best | suggest something and add it
    a dosa would be a better idea | two dosas | what I need is a biryani | kya chahiye pata nahi
    """):
        assert not only_looks(text), text


def test_a_question_about_the_dish_in_the_cart():
    assert asks_about_it("is it spicy?") and asks_about_it("does the dosa contain nuts")
    assert not asks_about_it("something spicy") and not asks_about_it("what do you recommend")
    assert asks_about_it("is this cold?") and asks_about_it("what is in this?")
    assert not asks_about_it("what should I eat in this weather?")
    assert not asks_about_it("what's good when it is so hot outside?")


CLEARLY = "I want it|yes, I want egg|egg please|with egg|keep it|it is fine|no, I can have it"
VAGUE = (
    "leave it out|no|yes|egg|I want it out|I don't want it|hmm, not sure|I want to avoid it|"
    "egg makes me ill|can I have it?|with egg?|I want it?|the second one|I have it in my family|"
    "better without"
)


def test_a_food_is_only_wanted_when_that_is_clear():
    """After "Do you want egg, or should I leave it out?"."""
    foods = ["egg"]
    assert [reply for reply in CLEARLY.split("|") if wanted(reply, foods) != foods] == []
    assert [reply for reply in VAGUE.split("|") if wanted(reply, foods)] == []
    assert wanted("soy is fine, but no egg", ["soy", "egg"]) == ["soy"]
    assert wanted("I want both", ["soy", "egg"]) == ["soy", "egg"]


@pytest.mark.parametrize(
    ("said", "choice"),
    [
        ("the egg one", "Remove Egg Dosa"),
        ("chicken dosa please", "Remove Chicken Dosa"),
        ("The second one", "Remove Chicken Dosa"),
        ("the last one", "Remove Chicken Dosa"),
        ("1", "Remove Egg Dosa"),
        ("number 2", "Remove Chicken Dosa"),
        ("3", None),
        ("the dosa", None),  # that is both
        ("egg?", None),
        ("no egg", None),
        ("the egg one and the chicken one", None),
        ("neither", None),
        ("hmm", None),
        ("the one", None),
    ],
)
def test_which_option_they_mean(said, choice):
    options = ["Remove Egg Dosa", "Remove Chicken Dosa"]
    assert chosen(said, options) == choice
    assert chosen(said, []) is None


def test_a_number_alone_is_a_choice_only_after_a_question():
    assert read_command("2", choosing=True) == Command("pick", number=2)
    assert read_command("Two.", choosing=True) == Command("pick", number=2)
    assert read_command("two") is None and read_command("no one", choosing=True) is None
    assert read_command("2") is None and read_command("7", choosing=True) is None
