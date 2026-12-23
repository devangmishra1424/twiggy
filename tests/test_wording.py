"""Notes and refusals that were written for assistants, reworded for people."""

import pytest

from app.core.wording import for_person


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
