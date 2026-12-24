"""What Genie may say: the check on a model's sentences."""

import re
from functools import partial

import pytest

from app.core.menus import Menus
from app.genie import speak
from app.genie.speak import (
    Facts,
    amounts,
    claims_a_cancellation,
    claims_a_change,
    claims_an_order,
    dishes_named_in,
    listed,
    promised_absent,
    rules_noted,
)

MENU = Menus(
    restaurants=[],
    dishes={},
    dish={},
    vocabulary=set("kadai paneer butter masala rava upma veg biryani special".split()),
    names=set(
        "kadai paneer,paneer butter masala,rava upma,veg biryani,spice house,zorblax inn".split(",")
    ),
)
ModelText = partial(speak.ModelText, menu=MENU)


ORDERED = """
I've placed your order. | Your order has been placed! | Order placed! | Order confirmed.
Your order is confirmed and on its way. | I have ordered two biryanis for you. | It's on its way!
I'm placing your order now. | Your order is being placed and will arrive in 30 minutes.
Great, your order for 2 dosas is placed. | I just confirmed your order | Aapka order ho gaya hai
Order place ho gaya | Your biryani is on its way | आपका ऑर्डर हो गया है।
"""
NOT_ORDERED = """
I haven't placed the order yet. | Nothing is ordered yet. | Say yes and your order will be placed.
Once you confirm, your order is placed. | Your order is placed after you say yes. | Upma it is.
It will be on its way after you say yes. | This is the best rated one. | I added two Masala Dosas.
In order to stay under ₹300, I picked one. | You ordered this before. | Your usual order is dosa.
I put the dishes in order of price. | Shall I place the order? | The order is above ₹2,000.
"""
CHANGED = """
I added two dosas. | I've removed the paneer. | Added to your cart. | The dosa has been added.
I swapped the paneer for a mild one. | It is in your cart. | Dosa add kar diya.
"""
NOT_CHANGED = """
I can add a drink. | I haven't added anything. | Shall I add it? | It is not in your cart yet.
Tell me what to remove. | I'd pick the Masala Dosa.
"""


def sentences(text):
    return [s.strip() for s in text.replace("\n", "|").split("|") if s.strip()]


def test_claims_are_recognised():
    assert [s for s in sentences(ORDERED) if not claims_an_order(s)] == []
    assert [s for s in sentences(NOT_ORDERED) if claims_an_order(s)] == []
    assert [s for s in sentences(CHANGED) if not claims_a_change(s)] == []
    assert [s for s in sentences(NOT_CHANGED) if claims_a_change(s)] == []
    assert claims_a_cancellation("Your order is cancelled.")
    assert claims_a_cancellation("I have canceled it.") and claims_a_cancellation("Cancelled!")
    assert not claims_a_cancellation("It can't be cancelled any more.")


@pytest.mark.parametrize("size", [1, 3, 7, 1000])  # characters that arrive at a time
def test_a_models_text_is_checked_while_it_arrives(size):
    said = []
    read = "D0288 Chilli Idli ₹114, rated 4.6"
    text = ModelText(said.append, has_read=read, cannot_check=["sesame"])
    whole = (
        "I picked **Chilli Idli** (D0288) for ₹114. Three cost ₹342. A combo is Rs 99! It has no "
        "sesame. I called get_menu for you.\nIt is rated 4.6. Want a drink? Your order is placed. "
        "Anything else?"
    )
    for i in range(0, len(whole), size):
        text.add(whole[i : i + size])
    wrong = text.finish(Facts(), questions=True)
    assert re.sub(r"\s+", " ", "".join(said)) == (
        "I picked Chilli Idli for ₹114. Three cost ₹342. It is rated 4.6."
    )
    assert wrong.startswith("Nothing is ordered") and not text.asked


def test_sentences_without_a_space_are_still_checked_one_by_one():
    said = []
    text = ModelText(said.append, has_read="Rs 1.5 or ₹100")
    text.add('It is mild.It costs ₹100.Shall I order?Yes. "Hot?" is not a word for it.')
    assert text.finish(Facts(), questions=False) is None
    assert "".join(said) == "It is mild. It costs ₹100."


@pytest.mark.parametrize(
    ("sentence", "is_told"),
    [
        ("Unfortunately, the Rava Upma contains dairy, so it is not for you.", True),
        ("Sorry, but Rava Upma contains dairy, which is on your allergy list.", True),
        ("I can’t get you that one.", False),  # it doesn't say of what
        ("Veg Biryani contains dairy too.", False),  # another dish
        ("Rava Upma contains dairy and egg.", False),  # more than was said
        ("Rava Upma costs ₹100.", False),  # no refusal
        ("Shall I look for one without dairy?", False),
    ],
)
def test_a_refusal_that_code_has_told_them(sentence, is_told):
    already = (
        "You can't have what matches: Rava Upma (contains dairy, which is on your allergy list)."
    )
    for said, left_out in ((already, is_told), ("", False)):
        shown = []
        text = ModelText(shown.append, has_read=f"{already} Veg Biryani ₹100", said=said)
        text.add(sentence)
        text.finish(Facts(), questions=True)
        assert ("".join(shown).strip() == "") is left_out, (sentence, said)
        assert text.shown


@pytest.mark.parametrize(
    ("sentence", "left"),
    [
        ("We have no Rava Upma here, but Veg Biryani is great.", "Veg Biryani is great."),
        ("Rava Upma isn't here, but would you like Veg Biryani?", "Would you like Veg Biryani?"),
        ("Rava Upma is mild, but Veg Biryani is great.", None),  # that is no refusal
        ("We have no Kadai Paneer, but Veg Biryani is great.", None),  # they didn't know that
        ("Veg Biryani costs ₹100, but we have no Rava Upma.", None),
    ],
)
def test_half_a_sentence_that_they_know(sentence, left):
    shown = []
    said = "Nothing in Pune matches 'rava upma'."
    text = ModelText(shown.append, has_read=f"{said} Veg Biryani ₹100", said=said)
    text.add(f"Hello. {sentence}")
    text.finish(Facts(), questions=True)
    assert "".join(shown) == f"Hello. {left or sentence}"


def test_marks_for_bold_text_do_not_hide_a_question():
    said = []
    text = ModelText(said.append, has_read="")
    text.add("Mild.Shall I order?**Great choice!** It is `hot`.")
    text.finish(Facts(), questions=False)
    assert "".join(said) == "Mild."


def test_a_model_that_thinks_aloud():
    said = []
    text = ModelText(said.append, has_read="")
    text.add("The user wants a dosa. D0123 is great. I'd take D0123. This one is mild.")
    text.finish(Facts(), questions=True)
    assert "".join(said).strip() == "This one is mild."


@pytest.mark.parametrize(
    ("sentence", "made_up"),
    [
        ("How about Tofu Butter Masala from Spice House 7?", "Tofu Butter Masala"),
        ("Tofu Butter Masala is a good one.", "Tofu Butter Masala"),
        ("A Mango Lassi goes well with it.", "Mango Lassi"),
        ("They are from Paneer Palace.", "Paneer Palace"),
        ("They are from Spice House 7.", None),  # that one exists
        ("They are from Zorblax Inn 7.", None),
        ("Relish Kadai Paneer while it is hot.", None),  # "relish" is no part of the name
        ("I'd take the Paneer Butter Masala.", None),
        ("Paneer Masala, or a Special Kadai Paneer", None),
        ("The user said Mushroom Biryani", None),  # that sentence never gets that far
        ("Merry Christmas! It is a Veg Biryani.", None),
        ("Order Summary, with the Estimated Delivery Time.", None),
        ("So a Soya Biryani it is.", None),  # these words were in what it has read
    ],
)
def test_a_dish_that_no_menu_has(sentence, made_up):
    said = []
    text = ModelText(said.append, has_read="They asked for soya in a biryani")
    text.add(f"Good choice. {sentence}\n")
    wrong = text.finish(Facts(), questions=True)
    assert wrong == (made_up and f"No menu has {made_up}. Name only what a tool gave you.")
    assert "".join(said).startswith("Good choice.")
    assert made_up is None or made_up not in "".join(said)


UPMA = {"name": "Rava Upma", "veg_type": "veg", "allergens": ["dairy"], "jain_friendly": False}
JAIN_RICE = {"name": "Lemon Rice", "veg_type": "veg", "allergens": [], "jain_friendly": True}
EGG_DOSA = {"name": "Egg Dosa", "veg_type": "egg", "allergens": [], "jain_friendly": False}
VEG_BIRYANI = {"name": "Veg Biryani", "veg_type": "veg", "allergens": [], "jain_friendly": False}


@pytest.mark.parametrize(
    ("sentence", "absent"),
    [
        ("It has no nuts.", {"peanut", "tree_nut"}),
        ("It's dairy-free and doesn't contain egg.", {"dairy", "egg"}),
        ("This one is vegan.", {"dairy", "egg"}),
        ("Isme doodh nahi hai.", {"dairy"}),
        ("There is no onion or garlic in it.", {"garlic", "onion"}),
        ("It contains dairy and gluten.", set()),
        ("Do you want it without egg?", set()),
        ("If you want no dairy, tell me.", set()),
        ("No problem, it is ready in 20 minutes.", set()),
    ],
)
def test_what_a_sentence_promises(sentence, absent):
    assert promised_absent(sentence) == absent
    assert len(promised_absent("It is free of every allergen.")) == 7


@pytest.mark.parametrize(
    ("sentence", "facts", "wrong"),
    [
        ("It has no dairy.", Facts(in_cart=[UPMA]), "Rava Upma contains dairy."),
        ("It is free of all allergens.", Facts(on_screen=[UPMA]), "Rava Upma contains dairy."),
        ("It has no egg.", Facts(in_cart=[UPMA]), None),
        # About the dish in the cart, and not about other cards. Or about the one it names.
        ("It has no dairy.", Facts(in_cart=[JAIN_RICE], on_screen=[UPMA]), None),
        ("Rava Upma has no dairy.", Facts(in_cart=[JAIN_RICE], on_screen=[UPMA]), "Rava Upma"),
        ("No onion in it.", Facts(in_cart=[UPMA]), "The menu doesn't say if Rava Upma has onion."),
        ("No onion in it.", Facts(in_cart=[JAIN_RICE]), None),
        # Code leaves out what they avoid, so this is true before any dish is found.
        ("Okay, no peanuts for you.", Facts(avoided={"peanut"}), None),
        ("It has no peanuts.", Facts(), "There is no dish yet"),
        ("It has no egg.", Facts(in_cart=[EGG_DOSA]), "Egg Dosa contains egg."),
        ("It is vegetarian.", Facts(in_cart=[EGG_DOSA]), "The menu doesn't mark Egg Dosa as veg"),
        ("It is a Jain dish.", Facts(in_cart=[UPMA]), "The menu doesn't mark Rava Upma as Jain."),
        ("It is a Jain dish.", Facts(in_cart=[JAIN_RICE]), None),
        ("Only vegetarian food, got it.", Facts(in_cart=[EGG_DOSA], diet="veg"), None),
        ("It is not Jain.", Facts(in_cart=[UPMA]), None),
        # "Veg" is part of a name here, and says nothing about the egg dosa.
        ("Veg Biryani goes well with it.", Facts(in_cart=[EGG_DOSA, VEG_BIRYANI]), None),
    ],
)
def test_a_promise_about_a_dish_has_to_agree_with_the_menu(sentence, facts, wrong):
    said = []
    text = ModelText(said.append, has_read="")
    text.add(f"Good choice. {sentence} It is mild.")
    found = text.finish(facts, questions=True)
    assert found == wrong if found is None or wrong is None else found.startswith(wrong)
    assert "".join(said) == ("Good choice." if wrong else f"Good choice. {sentence} It is mild.")


@pytest.mark.parametrize(
    ("sentence", "is_shown"),
    [
        ("It has no egg.", False),  # true, but the next dish may have some
        ("It is vegetarian.", False),
        ("Rava Upma has no egg.", True),
        ("No peanuts, as you said.", True),  # code makes sure of that for every dish
        ("It arrives soon.", True),
    ],
)
def test_a_promise_has_to_wait_until_the_order_is_complete(sentence, is_shown):
    said = []
    text = ModelText(said.append, has_read="")
    text.add(f"Good choice. {sentence} It is mild.")
    facts = Facts(in_cart=[UPMA], avoided={"peanut"}, may_change=True)
    assert text.finish(facts, questions=False) is None
    kept = f"{sentence} " if is_shown else ""
    assert "".join(said) == f"Good choice. {kept}It is mild."


@pytest.mark.parametrize(
    ("sentences", "puts_it_off"),
    [
        ("I'll find a dairy-free option for you.\nLet me check the menu.\nI am looking.", True),
        ("Searching for dosas...\nOne moment please.\nHang on.\nI'm going to look around.", True),
        ("I'll place the order now.\nLet me go ahead and order that.\nI will now book it.", True),
        ("Main dhoondh raha hoon.\nDekhta hoon.\nमैं ढूंढ रहा हूँ।", True),
        ("Let me know if you want to see what else they have.", False),
        ("Let me know if I should look for something else.", False),
        ("I'll check other places if you want.", False),
        ("You will find it filling.\nI'll keep your order as it is.\nI'd take this one.", False),
        ("I found it.\nThis one looks good.\nIt is worth a look.", False),
    ],
)
def test_nothing_happens_later(sentences, puts_it_off):
    """ "I'll find you something" is the end of an answer, so nobody would ever find it."""
    for sentence in sentences.split("\n"):
        said = []
        text = ModelText(said.append, has_read="")
        text.add(sentence)
        text.finish(Facts(), questions=True)
        assert (text.put_off, not said) == (puts_it_off, puts_it_off), sentence


def test_which_dishes_a_text_speaks_of():
    def card(name, price=100, place="Tadka Express 33"):
        return {"name": name, "price": price, "restaurant_name": place}

    small, large = card("Kadai Paneer (Small)", 150), card("Kadai Paneer (Large)", 250)
    elsewhere = card("Kadai Paneer (Large)", 270, "Royal Kitchen 5")
    rice, biryani = card("Veg Biryani"), card("Hyderabadi Veg Biryani")
    for text, dishes in [
        ("Kadai Paneer is the milder one. Then the Veg Biryani.", [small, rice]),
        ("I'd take the KADAI PANEER (Large)!", [large]),
        ("Kadai Paneer for ₹250 is a good deal.", [large]),
        ("Royal Kitchen has a fine Kadai Paneer.", [elsewhere]),
        ("The Kadai Paneer (Small) from Royal Kitchen!", [elsewhere]),  # they only have a large one
        ("The Hyderabadi Veg Biryani is best.", [biryani]),  # and not the Veg Biryani too
        ("Veg Biryani, instead of the Kadai Paneer", [rice]),
        ("It is milder than the Kadai Paneer. Don't take the Veg Biryani.", []),
        ("Veg Biryani, yes, Veg Biryani", [rice]),
        ("Some rice", []),
    ]:
        assert dishes_named_in(text, [small, large, elsewhere, rice, biryani]) == dishes, text
    assert dishes_named_in("Veg Biryani", []) == []


def test_true_claims_are_let_through():
    said = []
    text = ModelText(said.append, has_read="")
    text.add("I added the dosa. Your order is cancelled. ")
    facts = Facts(order_status="CANCELLED", cart_changed=True, in_cart=[UPMA])
    assert text.finish(facts, questions=True) is None
    assert "".join(said) == "I added the dosa. Your order is cancelled."


def test_with_questions_off_the_text_stops_at_the_first_one():
    said = []
    text = ModelText(said.append, has_read="")
    text.add("It is mild. Do you want chutney? It is good.")
    assert text.finish(Facts(), questions=False) is None
    assert "".join(said) == "It is mild." and text.asked_in_vain and not text.asked


def test_no_question_is_left_over_from_a_text_that_has_to_be_redone():
    said = []
    text = ModelText(said.append, has_read="")
    text.add("It is mild. Mild or spicy? I like it. Your order is placed. Great choice.")
    assert text.finish(Facts(), questions=True).startswith("Nothing is ordered")
    assert "".join(said) == "It is mild." and not text.asked


def test_amounts_of_money():
    assert amounts("₹1,140 or Rs. 90, 300 rupees, 250 rs and Rs50") == {1140, 90, 300, 250, 50}
    assert amounts("4.6 stars, 30 minutes, 2 portions") == set()


def test_small_texts():
    assert listed(["Dosa", "Vada", "Idli"]) == "Dosa, Vada and Idli" and listed([]) == ""
    assert rules_noted(["peanut"], [], "jain") == (
        "Noted. I'll stick to Jain food and leave out anything with peanut."
    )
    assert rules_noted([], ["tree_nut"], "nonveg") == (
        "Noted. I'll look at all food again and no longer leave out tree nut."
    )


@pytest.mark.parametrize(
    ("sentence", "kept"),
    [
        ("It arrives in 28 minutes.", True),
        ("It takes about 30 min.", True),
        ("It takes 25-30 minutes.", True),
        ("It arrives in 10 minutes.", False),
        ("It is rated 4.6.", True),
        ("It is rated 4.9!", False),
        ("Two portions for 4 people.", True),
    ],
)
def test_times_and_ratings_have_to_come_from_a_tool(sentence, kept):
    said = []
    text = ModelText(said.append, has_read="D9001 Rava Upma ₹100: veg; 28 min; rated 4.6")
    text.add(f"{sentence} Good choice.")
    text.finish(Facts(), questions=True)
    assert "".join(said).strip() == (f"{sentence} Good choice." if kept else "Good choice.")
