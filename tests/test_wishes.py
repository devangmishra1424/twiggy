"""The plain-words reader. Every line here is something a person or an assistant might send."""

import pytest

from app.core.places import take_out_places
from app.core.wishes import describe, food_words, read_wishes

MENU = {
    "South Indian": ("Masala Dosa (Large)", "Medu Vada", "Idli Sambar"),
    "Biryani": ("Veg Dum Biryani", "Paneer Biryani", "Hyderabadi Chicken Biryani"),
    "Chinese": ("Egg Fried Rice", "Veg Hakka Noodles", "Chilli Paneer"),
    "Seafood": ("Prawn Curry", "Fish Fry"),
    "North Indian": ("Chole Bhature", "Butter Chicken"),
    "Desserts": ("Rasmalai",),
    "Healthy": ("Millet Khichdi",),
}
WORDS = {w for cuisine, names in MENU.items() for name in names for w in food_words(name, cuisine)}


def read(text):
    return read_wishes(text, WORDS).model_dump(exclude_defaults=True)


@pytest.mark.parametrize(
    ("text", "wishes"),
    [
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
        ("I want prawn curry", {"dishes": ["prawn curry"]}),
        ("order 10 paneer biryanis for the office", {"dishes": ["paneer biryani"]}),
        ("get me a light jain lunch", {"dishes": ["light"], "diet": "jain"}),
        ("jain food, gluten free", {"diet": "jain", "avoid_allergens": ["gluten"]}),
        (
            "a vegetarian dinner without dairy under 350",
            {"diet": "veg", "avoid_allergens": ["dairy"], "max_price": 350},
        ),
        (
            "chinese food, I am allergic to soy",
            {"dishes": ["chinese"], "avoid_allergens": ["soy"]},
        ),
        ("egg fried rice please", {"dishes": ["egg fried rice"]}),
        ("a dessert under 150", {"dishes": ["dessert"], "max_price": 150}),
        ("chicken biryani for two", {"dishes": ["chicken biryani"]}),
        ("something nice", {}),
        ("make it two", {}),
    ],
)
def test_the_sample_requests(text, wishes):
    assert read(text) == wishes


@pytest.mark.parametrize(
    ("text", "wishes"),
    [
        ("₹1,500 max", {"max_price": 1500}),
        ("under rs. 250", {"max_price": 250}),
        ("price <= 300, eta <= 30", {"max_price": 300, "max_eta_minutes": 30}),
        ("between 200 and 400 rupees", {"max_price": 400}),
        ("under 1k", {"max_price": 1000}),
        ("biryani 300", {"dishes": ["biryani"], "max_price": 300}),
        ("more than 500 rupees", {}),  # a wish to spend more is not a limit
        ("less than 200 rupees in half an hour", {"max_price": 200, "max_eta_minutes": 30}),
        ("for 10 people within 45 mins", {"max_eta_minutes": 45}),
        ("in 30-40 min", {"max_eta_minutes": 40}),
        ("dinner by 8 pm", {}),
        ("rated 4.5 or higher", {"min_rating": 4.5}),
        ("4 stars and above", {"min_rating": 4}),
        ("best rated south indian", {"dishes": ["south indian"], "sort_by": "rating"}),
        ("cheapest dosa", {"dishes": ["dosa"], "sort_by": "price"}),
        ("my usual please", {"usual": True}),
    ],
)
def test_limits_and_order(text, wishes):
    assert read(text) == wishes


@pytest.mark.parametrize(
    ("text", "allergens"),
    [
        ("no dairy and soy", ["dairy", "soy"]),
        ("without nuts", ["peanut", "tree_nut"]),  # "nuts" could be either, so both
        ("tree-nut free", ["tree_nut"]),
        ("I'm severely allergic to nuts, milk and eggs", ["dairy", "egg", "peanut", "tree_nut"]),
        ("allergies: peanuts, soy", ["peanut", "soy"]),
        ("peanut and soy allergy", ["peanut", "soy"]),
        ("dairy, egg and gluten free", ["dairy", "egg", "gluten"]),
        ("I'm lactose intolerant", ["dairy"]),
        ("eggless", ["egg"]),
        ("can't eat prawns", ["shellfish"]),
        ("no cheese", ["dairy"]),
        ("moongfali nahi", ["peanut"]),
        ("dahi ke bina", ["dairy"]),
        ("mujhe doodh se allergy hai", ["dairy"]),
    ],
)
def test_allergies_however_they_are_said(text, allergens):
    assert read(text) == {"avoid_allergens": allergens}


@pytest.mark.parametrize(
    ("text", "wishes"),
    [
        # The word after the list is wanted again.
        (
            "I'm allergic to peanuts, show me prawn curry",
            {"dishes": ["prawn curry"], "avoid_allergens": ["peanut"]},
        ),
        ("fried rice without egg", {"dishes": ["fried rice"], "avoid_allergens": ["egg"]}),
        ("no paneer", {"avoid_words": ["paneer"]}),
        ("chicken, not fried", {"dishes": ["chicken"], "avoid_words": ["fried"]}),
        ("anything but biryani", {"avoid_words": ["biryani"]}),
        ("other than south indian", {"avoid_words": ["south"]}),
        ("chicken nahi chahiye", {"avoid_words": ["chicken"]}),
        ("no preference", {}),
        # Things no menu mentions are reported, never ignored.
        ("no sesame", {"cannot_check": ["sesame"]}),
        ("sugar-free dessert", {"dishes": ["dessert"], "cannot_check": ["sugar"]}),
        ("halal chicken", {"dishes": ["chicken"], "unknown": ["halal"]}),
        ("large pizza", {"unknown": ["pizza"]}),
        # Jain food has no onion or garlic, so there is a tag for this one.
        ("no onion no garlic", {"diet": "jain"}),
        ("chicken without onion", {"dishes": ["chicken"], "cannot_check": ["onion"]}),
    ],
)
def test_every_kind_of_no(text, wishes):
    assert read(text) == wishes


@pytest.mark.parametrize(
    ("text", "wishes"),
    [
        ("non-veg", {"diet": "nonveg"}),
        ("no meat please", {"diet": "eggetarian"}),
        ("I'm not vegetarian", {}),
        ("vegan", {"diet": "veg", "avoid_allergens": ["dairy", "egg"]}),
        ("not too spicy", {"max_spice_level": 1}),
        ("non-spicy food for kids", {"max_spice_level": 1}),
        ("something less spicy", {"max_spice_level": 2}),
        ("extra hot", {"min_spice_level": 4}),
        ("spice level at most 1", {"max_spice_level": 1}),
        # Hinglish.
        (
            "teekha veg 300 ke andar jaldi",
            {"diet": "veg", "max_price": 300, "min_spice_level": 3, "sort_by": "eta"},
        ),
        ("kuch meetha chahiye 100 tak", {"dishes": ["meetha"], "max_price": 100}),
        ("bina anda ka fried rice", {"dishes": ["fried rice"], "avoid_allergens": ["egg"]}),
        ("mirchi kam", {"max_spice_level": 2}),
        # Several dishes, and spelling.
        ("two dosas and one vada", {"dishes": ["dosa", "vada"]}),
        (
            "biriyani or noodels",
            {"dishes": ["biryani", "noodle"], "corrected": {"noodels": "noodle"}},
        ),
    ],
)
def test_diet_spice_hinglish_and_spelling(text, wishes):
    assert read(text) == wishes


def test_the_reading_can_be_shown_back():
    said = "spicy paneer under 300 in 30 min, no peanuts"
    assert describe(read_wishes(said, WORDS)) == (
        "paneer, spice 3 or more, up to ₹300, within 30 minutes, without peanut"
    )
    assert describe(read_wishes("something nice", WORDS)) is None


@pytest.mark.parametrize(
    "text", ["", " ", "🍕🔥", "'\"; DROP TABLE dishes; --", "९०० रुपये", "no", "no no no", "a" * 5000]
)
def test_odd_text_is_harmless(text):
    read_wishes(text, WORDS)


def test_place_names_are_not_food():
    assert take_out_places("best biryani in Hyderabad", "Hyderabad") == ("best biryani  ", None)
    assert take_out_places("hyderabadi biryani", "Pune") == ("hyderabadi biryani", None)
    assert take_out_places("chaat in new delhi", "Mumbai")[1] == "Delhi"
    assert take_out_places("dosa near HSR Layout", "Mumbai")[1] == "Bengaluru"
