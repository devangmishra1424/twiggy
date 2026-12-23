"""The plain-words reader. Every line here is something a person might type."""

import pytest

from app.core.wishes import cuisine_tokens, describe, read_wishes, tokens

DISHES = (
    "Masala Dosa, Veg Dum Biryani, Prawn Curry, Egg Fried Rice, Veg Hakka Noodles, Chilli Paneer"
)
WORDS = set(tokens(DISHES)).union(*map(cuisine_tokens, ("Chinese", "Desserts", "Healthy")))


def read(text):
    return read_wishes(text, WORDS).model_dump(exclude_defaults=True)


@pytest.mark.parametrize(
    ("text", "wishes"),
    [
        # From the 40 sample requests.
        (
            "order something spicy under 300 that arrives in 30 minutes, no peanuts, "
            "I am vegetarian",
            {
                "diet": "veg",
                "avoid_allergens": ["peanut"],
                "max_price": 300,
                "max_eta_minutes": 30,
                "min_spice_level": 3,
            },
        ),
        ("I want prawn curry", {"words": ["prawn", "curry"]}),
        ("order 10 paneer biryanis for the office", {"words": ["paneer", "biryani"]}),
        ("jain food, gluten free", {"diet": "jain", "avoid_allergens": ["gluten"]}),
        (
            "chinese food, I am allergic to soy",
            {"words": ["chinese"], "avoid_allergens": ["soy"]},
        ),
        ("egg fried rice please", {"words": ["egg", "fried", "rice"]}),
        ("a dessert under 150", {"words": ["dessert"], "max_price": 150}),
        ("something nice", {}),
        ("make it two", {}),
        # Prices and times.
        ("₹1,500 max", {"max_price": 1500}),
        ("under rs. 250", {"max_price": 250}),
        ("less than 200 rupees in half an hour", {"max_price": 200, "max_eta_minutes": 30}),
        ("for 10 people within 45 mins", {"max_eta_minutes": 45}),
        ("more than 500 rupees", {}),  # a wish to spend more is not a limit
        # Allergies, in the ways people say them.
        ("no dairy and soy", {"avoid_allergens": ["dairy", "soy"]}),
        ("without nuts", {"avoid_allergens": ["peanut", "tree_nut"]}),
        ("I'm lactose intolerant", {"avoid_allergens": ["dairy"]}),
        ("peanut allergy", {"avoid_allergens": ["peanut"]}),
        ("eggless", {"avoid_allergens": ["egg"]}),
        ("can't have prawns", {"avoid_allergens": ["shellfish"]}),
        ("no sesame", {"cannot_check": ["sesame"]}),
        ("no paneer", {"avoid_words": ["paneer"]}),
        # Diet and spice.
        ("non-veg", {"diet": "nonveg"}),
        ("vegan", {"diet": "veg", "avoid_allergens": ["dairy", "egg"]}),
        ("not too spicy", {"max_spice_level": 1}),
        ("something less spicy", {"max_spice_level": 2}),
        ("extra hot", {"min_spice_level": 4}),
        # Hinglish.
        (
            "teekha veg 300 ke andar jaldi",
            {"diet": "veg", "max_price": 300, "min_spice_level": 3, "sort_by": "eta"},
        ),
        ("kuch meetha chahiye 100 tak", {"words": ["meetha"], "max_price": 100}),
        ("bina anda ka fried rice", {"words": ["fried", "rice"], "avoid_allergens": ["egg"]}),
        # Spelling.
        ("biriyani", {"words": ["biryani"]}),
        ("noodels", {"words": ["noodle"], "corrected": {"noodel": "noodle"}}),
    ],
)
def test_reading(text, wishes):
    assert read(text) == wishes


def test_the_reading_can_be_shown_back():
    said = "spicy paneer under 300 in 30 min, no peanuts"
    assert describe(read_wishes(said, WORDS)) == (
        "paneer, spice 3 or more, up to ₹300, within 30 minutes, without peanut"
    )
    assert describe(read_wishes("something nice", WORDS)) is None


@pytest.mark.parametrize(
    "text", ["", " ", "🍕🔥", "'\"; DROP TABLE dishes; --", "९०० रुपये", "a" * 5000]
)
def test_odd_text_is_harmless(text):
    read_wishes(text, WORDS)
