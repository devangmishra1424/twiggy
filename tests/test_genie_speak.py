"""What Genie may say: tool texts reworded for people, and the check on a model's sentences."""

import re

import pytest

from app.genie.speak import (
    ModelText,
    amounts,
    claims_a_cancellation,
    claims_a_change,
    claims_an_order,
    for_person,
    listed,
    rules_noted,
)


@pytest.mark.parametrize(
    ("for_assistants", "for_people"),
    [
        (
            "Prawn Curry (D0123) contains shellfish, which is on the user's allergy list. It can't "
            "be ordered. This rule can't be overridden; suggest a different dish.",
            "Prawn Curry contains shellfish, which is on your allergy list. It can't be ordered.",
        ),
        (
            "The cart costs ₹360, which is ₹60 over the ₹300 limit the user set for this order. "
            "No confirmation id was issued. Swap or remove a dish, or ask the user if they want to "
            "raise the limit.",
            "Your cart costs ₹360, which is ₹60 over the ₹300 limit you set for this order.",
        ),
        (
            "There is no Spice House 7 in Pune. The closest names here: Spice House 3 (R009, "
            "Chinese), Spice Route 1 (R002, Biryani). Ask the user which place they mean.",
            "There is no Spice House 7 in Pune. The closest names here: Spice House 3 (Chinese), "
            "Spice Route 1 (Biryani).",
        ),
        (
            "Nothing in Pune matches 'biryani'. Don't present the alternatives as if they did. "
            "Cuisines here: Chinese, Seafood.",
            "Nothing in Pune matches 'biryani'. Cuisines here: Chinese, Seafood.",
        ),
        ("This user has no orders yet.", "You have no orders yet."),
        ("R041 has no dosa. get_menu shows what it does have.", "R041 has no dosa."),
    ],
)
def test_tool_texts_are_reworded_for_people(for_assistants, for_people):
    assert for_person(for_assistants) == for_people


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


FACTS = {"order_status": None, "cart_changed": False, "in_cart": []}


@pytest.mark.parametrize("size", [1, 3, 7, 1000])  # characters that arrive at a time
def test_a_models_text_is_checked_while_it_arrives(size):
    said = []
    text = ModelText(said.append, has_read="D0288 Chilli Idli ₹114", cannot_check=["sesame"])
    whole = (
        "I picked **Chilli Idli** (D0288) for ₹114. Three cost ₹342. A combo is Rs 99! It has no "
        "sesame. I called get_menu for you.\nIt is rated 4.6. Want a drink? Your order is placed. "
        "Anything else?"
    )
    for i in range(0, len(whole), size):
        text.add(whole[i : i + size])
    wrong = text.finish(questions=True, **FACTS)
    assert re.sub(r"\s+", " ", "".join(said)) == (
        "I picked Chilli Idli for ₹114. Three cost ₹342. It is rated 4.6."
    )
    assert wrong.startswith("Nothing is ordered") and not text.asked


def test_sentences_without_a_space_are_still_checked_one_by_one():
    said = []
    text = ModelText(said.append, has_read="Rs 1.5 or ₹100")
    text.add('It is mild.It costs ₹100.Shall I order?Yes. "Hot?" is not a word for it.')
    assert text.finish(questions=False, **FACTS) is None
    assert "".join(said) == "It is mild. It costs ₹100."


def test_marks_for_bold_text_do_not_hide_a_question():
    said = []
    text = ModelText(said.append, has_read="")
    text.add("Mild.Shall I order?**Great choice!** It is `hot`.")
    text.finish(questions=False, **FACTS)
    assert "".join(said) == "Mild."


def test_a_model_that_thinks_aloud():
    said = []
    text = ModelText(said.append, has_read="")
    text.add("The user wants a dosa. D0123 is great. I'd take D0123. This one is mild.")
    text.finish(questions=True, **FACTS)
    assert "".join(said).strip() == "This one is mild."


def test_true_claims_are_let_through():
    said = []
    text = ModelText(said.append, has_read="")
    text.add("I added the dosa. Your order is cancelled. ")
    facts = {"order_status": "CANCELLED", "cart_changed": True, "in_cart": ["Dosa"]}
    assert text.finish(questions=True, **facts) is None
    assert "".join(said) == "I added the dosa. Your order is cancelled."


def test_with_questions_off_the_text_stops_at_the_first_one():
    said = []
    text = ModelText(said.append, has_read="")
    text.add("It is mild. Do you want chutney? It is good.")
    assert text.finish(questions=False, **FACTS) is None
    assert "".join(said) == "It is mild." and text.asked_in_vain and not text.asked


def test_no_question_is_left_over_from_a_text_that_has_to_be_redone():
    said = []
    text = ModelText(said.append, has_read="")
    text.add("It is mild. Mild or spicy? I like it. Your order is placed. Great choice.")
    assert text.finish(questions=True, **FACTS).startswith("Nothing is ordered")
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
