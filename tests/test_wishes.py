"""The plain-words reader. Every line here is something a person or an assistant might send."""

import pytest

from app.core import diet
from app.core.hindi import in_latin, unread
from app.core.places import take_out_places
from app.core.small_talk import SMALL_TALK, TASTES, UNSTATED
from app.core.wishes import _FILLER, describe, food_words, read_wishes

MENU = {
    "South Indian": ("Masala Dosa (Large)", "Medu Vada", "Idli Sambar"),
    "Biryani": ("Veg Dum Biryani", "Paneer Biryani", "Hyderabadi Chicken Biryani"),
    "Chinese": ("Egg Fried Rice", "Veg Hakka Noodles", "Chilli Paneer"),
    "Seafood": ("Prawn Curry", "Fish Fry"),
    "North Indian": ("Chole Bhature", "Butter Chicken"),
    "Desserts": ("Rasmalai",),
    "Healthy": ("Millet Khichdi",),
    "Street Food": ("Pani Puri",),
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
                "diet_for_all": True,
                "avoid_allergens": ["peanut"],
                "max_price": 300,
                "max_eta_minutes": 30,
                "min_spice_level": 3,
            },
        ),
        ("I want prawn curry", {"dishes": ["prawn curry"]}),
        (
            "order 10 paneer biryanis for the office",
            {"dishes": ["paneer biryani"], "portions": {"paneer biryani": 10}},
        ),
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
        ("chicken biryani for two", {"dishes": ["chicken biryani"], "people": 2}),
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
        ("biryani 300 for two", {"dishes": ["biryani"], "max_price": 300, "people": 2}),
        ("more than 500 rupees", {}),  # a wish to spend more is not a limit
        ("less than 200 rupees in half an hour", {"max_price": 200, "max_eta_minutes": 30}),
        ("for 10 people within 45 mins", {"max_eta_minutes": 45, "people": 10}),
        ("in 30-40 min", {"max_eta_minutes": 40}),
        ("dinner by 8 pm", {}),
        ("rated 4.5 or higher", {"min_rating": 4.5}),
        ("4 stars and above", {"min_rating": 4}),
        ("best rated south indian", {"dishes": ["south indian"], "sort_by": "rating"}),
        ("Street Food", {"dishes": ["street food"]}),
        ("some street foods under 200", {"dishes": ["street food"], "max_price": 200}),
        ("no street_food", {"avoid_words": ["street food"]}),
        ("street 21, food is on the way", {}),
        ("cheapest dosa", {"dishes": ["dosa"], "sort_by": "price"}),
        ("the tastiest dosa", {"dishes": ["dosa"], "sort_by": "rating"}),
        ("3 dosas at 100 each", {"dishes": ["dosa"], "portions": {"dosa": 3}, "max_price": 100}),
        ("dosa 120 per plate", {"dishes": ["dosa"], "max_price": 120}),
        ("under 300 per head", {"max_price": 300}),
        ("for 4 at 350 a head", {"max_price": 350, "people": 4}),
        ("most popular idli", {"dishes": ["idli"], "sort_by": "rating"}),
        ("my usual please", {"usual": True}),
    ],
)
def test_limits_and_order(text, wishes):
    assert read(text) == wishes


@pytest.mark.parametrize(
    ("text", "people"),
    [
        ("something for me and my friend", 2),
        ("dinner for my wife and I", 2),
        ("dinner for me and two friends", 3),
        ("for me, my husband and 2 kids", 4),
        ("for me, my husband, and my three children", 5),
        ("for me my wife and 2 kids", 4),  # as a phone hears it
        ("for me and my two best friends", 3),
        ("lunch for three of my friends and me", 4),
        ("dinner with my wife", 2),
        ("something with my wife and two kids", 4),
        ("for me and my wife with my mother in law", 3),
        ("mere aur mere dost ke liye", 2),
        ("main aur meri wife", 2),
        ("mere teen dost ke liye", 3),
        ("hum do log", 2),
        ("dinner with friends", None),
        ("for my mother and father", 2),
        ("for both of us", 2),
        ("something for the three of us", 3),
        ("dinner for us two", 2),
        ("food for 2 adults and 3 kids", 5),
        ("lunch for 2 adults, 3 kids and my mom", 6),
        ("dinner for 3 people and me", 4),
        ("me and my wife want dinner", 2),
        ("for me and my friends", None),  # nobody knows how many
        ("dinner for me and my wife's parents", None),
        ("dinner for me", None),
        ("a dinner for my son", None),
    ],
)
def test_how_many_people(text, people):
    assert read(text) == ({"people": people} if people else {})


def test_each_of_us_wants_something_else():
    assert "people" not in read("a dosa for me and my wife wants a biryani")
    assert "people" not in read("a dosa for me and a biryani for my wife")


@pytest.mark.parametrize(
    "company",
    ["me and my wife", "my two kids and I", "my wife and my best friend", "both of us", "4 of us"],
)
def test_an_allergy_of_the_company_is_never_lost(company):
    for text in (
        f"{company} are allergic to eggs",
        f"{company} can't have eggs",
        f"no eggs for {company}",
        f"a dosa for {company}, no egg",
        f"dosa for {company}, we are allergic to egg",
        f"eggs don't agree with {company}",
        f"eggs don't sit well with {company}",
    ):
        wishes = read(text)
        assert wishes.get("avoid_allergens") == ["egg"], text
        assert not {"unknown", "sort_by", "portions"} & wishes.keys(), text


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
        ("truffle chicken", {"dishes": ["chicken"], "unknown": ["truffle"]}),
        ("large pizza", {"unknown": ["pizza"]}),
        # Jain food has no onion or garlic, so there is a tag for this one.
        ("no onion no garlic", {"diet": "jain", "only_sure_if_jain": ["garlic", "onion"]}),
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
        (
            "two dosas and one vada",
            {"dishes": ["dosa", "vada"], "portions": {"dosa": 2, "vada": 1}},
        ),
        (
            "biriyani or noodels",
            {"either": True, "dishes": ["biryani", "noodle"], "corrected": {"noodels": "noodle"}},
        ),
    ],
)
def test_diet_spice_hinglish_and_spelling(text, wishes):
    assert read(text) == wishes


@pytest.mark.parametrize(
    ("text", "wishes"),
    [
        # Each of these was once read as its opposite, or lost its limit.
        ("not more than 300", {"max_price": 300}),
        ("I don't want to spend more than 300", {"max_price": 300}),
        ("nothing over 500 please", {"max_price": 500}),
        ("not later than 30 minutes", {"max_eta_minutes": 30}),
        ("nothing below 4 stars", {"min_rating": 4}),
        ("under 500 calories", {"unstated": ["calories"]}),
        ("300-400 range", {"max_price": 400}),
        ("under two hundred", {"max_price": 200}),
        ("do sau ke andar biryani", {"dishes": ["biryani"], "max_price": 200}),
        ("least spicy dish", {"max_spice_level": 1}),
        ("the spiciest thing you have", {"min_spice_level": 4}),
        ("spicy but not too spicy", {"min_spice_level": 2, "max_spice_level": 3}),
        ("I eat eggs but no meat", {"diet": "eggetarian"}),
        ("vegetarian but eggs are okay", {"diet": "eggetarian"}),
        ("veg and non-veg biryani", {"dishes": ["biryani"]}),
        (
            "I'm lactose intolerant and want dessert",
            {"dishes": ["dessert"], "avoid_allergens": ["dairy"]},
        ),
        (
            "I am allergic to peanuts. Prawns please",
            {"dishes": ["prawn"], "avoid_allergens": ["peanut"]},
        ),
        ("instead of biryani give me dosa", {"dishes": ["dosa"], "avoid_words": ["biryani"]}),
        (
            "no onions, garlic or potatoes",
            {"diet": "jain", "only_sure_if_jain": ["aloo", "garlic", "onion"]},
        ),
        (
            "dosa or idli, whichever is faster",
            {"either": True, "dishes": ["dosa", "idli"], "sort_by": "eta"},
        ),
        ("same as yesterday", {"usual": True}),
        ("I'm coeliac", {"avoid_allergens": ["gluten"]}),
        ("I can't handle spicy food", {"max_spice_level": 1}),
        ("a veg dosa, vegetarian", {"dishes": ["dosa"], "diet": "veg"}),
        ("no sambar, please, no sambar", {"avoid_words": ["sambar"]}),
        ("no cumin, please, no cumin", {"cannot_check": ["cumin"]}),
        ("truffle, truffle and only truffle", {"unknown": ["truffle"]}),
        ("a dosa rated 4.0", {"dishes": ["dosa"], "min_rating": 4.0}),
        ("a 4.0 rated dosa", {"dishes": ["dosa"], "min_rating": 4.0}),
        ("rated 4.0 dosa", {"dishes": ["dosa"], "min_rating": 4.0}),
        (
            "dosa under 300, peanuts are a no go",
            {"dishes": ["dosa"], "max_price": 300, "avoid_allergens": ["peanut"]},
        ),
    ],
)
def test_phrases_that_used_to_be_misread(text, wishes):
    assert read(text) == wishes


WAYS_TO_SAY_NO = """
no {} | without any {} | nothing with {} | nothing that contains {} | avoid {} | {}-free
free of {} | allergic to {} | allergy to {} | I have a severe {} allergy | intolerant to {}
I can't eat {} | I cannot have {} | we do not eat {} | I'm unable to eat {} | don't want any {}
doesn't contain {} | should not contain {} | mustn't include {} | please don't add {}
isn't made with {} | {} is not allowed | {} are off limits | {} is a problem for me
skip the {} | minus {} | anything but {} | excluding {} | I hate {} | none of the {}
zero {} | 0 {} | 0% {} | with 0 {} | I want 0 {} | something nice, 0 {} | with 0 percent {}
hold the {} | leave out {} | remove the {} | cut the {} | stay away from {} | steer clear of {}
take out the {} | take the {} out | leave the {} out | drop the {} | get rid of the {}
the {} has to go | take off any {} | omit the {} | {} hata do | {} ko nikal do
I react badly to {} | I get a reaction from {} | {} makes me sick | {} gives me hives
anaphylactic to {} | sensitive to {} | instead of {} | {} nahi | {} nahi chahiye | {} ke bina
bina {} ke | {} mat dalna | mujhe {} se allergy hai
{} are a no-go for me | {} are a big no no | {} is out of the question | {} is not an option
{} are bad for me | {} will kill me | {} would make me sick | {} doesn't agree with me
{} upsets my stomach | I'm off {} | I gave up {} | sans {} | I can't do {} | I can't tolerate {}
not a fan of {} | no way I can have {} | I swell up if I eat {} | I break out from {}
I get sick from {} | keep the {} out | I get hives from {} | I feel sick after eating {}
my son gets a rash when he eats {} | I get a bad reaction if I touch {}
nobody eats {} | nobody here can have {} | no one in my family eats {} | none of us eats {}
"""


@pytest.mark.parametrize(
    "way", [w.strip() for w in WAYS_TO_SAY_NO.replace("\n", "|").split("|") if w]
)
def test_no_is_understood_however_it_is_said(way):
    for food, allergen in (("egg", "egg"), ("prawns", "shellfish"), ("soy", "soy")):
        said = f"{way.format(food)}, show me biryani"
        assert read(said) == {"dishes": ["biryani"], "avoid_allergens": [allergen]}, said


# How people in our cities type it, as it was found by going through a few hundred such lines.
HINGLISH_ALLERGIES = {
    "egg": """
        mere bete ko ande se allergy hai | mereko ande ki allergy hai | bacche ko egg allergy hai
        main anda nahi khata | hum anda nahi khate | meri maa anda nahi khati | anda mat daalna
        bina ande ka khana | ande ke bagair | isme anda mat dalna""",
    "dairy": """
        doodh nahi pachta mujhe | mujhe doodh se problem hoti hai | doodh se pet kharab ho jata hai
        doodh peene se ulti ho jati hai | doodh wali koi cheez mat dena | dairy allowed nahi hai
        doodh ki cheezein nahi chahiye | paneer se allergy hai | ghee nahi chalta mujhe""",
    "peanut": """
        moongfali se allergy hai mujhe | allergy hai mujhe moongfali ki | moongphali se dikkat hai
        mungfali nahi kha sakta | moongfali khane se saans phoolti hai | jisme moongfali na ho
        usko moongfali se allergy hai | moongfali se mujhe allergy hoti hai
        moongfali bilkul nahi | moongfali to bilkul mat dalna bhai | moongfali se door rakhna""",
    "tree_nut": "kaju badam nahi kha sakte | badam mat dalna | jisme kaju na dala ho",
    "gluten": """
        gehun se allergy hai | maida avoid karta hoon | papa ko gluten nahi chalta
        gluten se parhez hai | doctor ne gluten mana kiya hai | gluten mukt khana""",
    "shellfish": "jhinga nahi khata | jhinga se allergy hai",
}


@pytest.mark.parametrize("allergen", HINGLISH_ALLERGIES)
def test_an_allergy_in_hinglish(allergen):
    for said in HINGLISH_ALLERGIES[allergen].replace("\n", "|").split("|"):
        if said.strip():
            assert read(said.strip()) == {"avoid_allergens": [allergen]}, said


NO_ONION_NO_GARLIC = {"diet": "jain", "only_sure_if_jain": ["garlic", "onion"]}


@pytest.mark.parametrize(
    ("text", "wishes"),
    [
        ("anda doodh dono se allergy hai", {"avoid_allergens": ["dairy", "egg"]}),
        (
            "moongfali, kaju aur doodh se allergy hai",
            {"avoid_allergens": ["dairy", "peanut", "tree_nut"]},
        ),
        ("pyaz lahsun nahi khate hum log", NO_ONION_NO_GARLIC),
        ("bina pyaaz lehsun ka khana dena", NO_ONION_NO_GARLIC),
        ("maans machhli nahi khate", {"diet": "eggetarian"}),
        ("main nonveg nahi khata, mangalwar hai", {"diet": "eggetarian"}),
        ("veg khana, anda chalta hai", {"diet": "eggetarian"}),
        ("4 logo ke liye khana bhejwa do 1000 ke andar", {"people": 4, "max_price": 1000}),
        # These sound like a no, or like an allergy, and are none.
        ("mujhe koi allergy nahi hai", {}),
        ("kisi cheez se allergy nahi hai", {}),
        ("doodh se koi problem nahi hai", {}),
        ("mera pet kharab hai", {}),
        ("restaurant band hai kya", {}),
        ("nahi chahiye, rehne do", {}),
        ("isse koi dikkat nahi", {}),
        # "Do" is a two, and "do it" as well.
        ("bhej do dosa", {"dishes": ["dosa"]}),
        ("biryani khila do", {"dishes": ["biryani"]}),
        ("do dosa bhej do", {"dishes": ["dosa"], "portions": {"dosa": 2}}),
        ("mujhe teen dosa pack karwa do", {"dishes": ["dosa"], "portions": {"dosa": 3}}),
        # One dish in place of another.
        ("dosa hata ke idli kar do", {"dishes": ["idli"], "avoid_words": ["dosa"]}),
        ("dosa ki jagah idli", {"dishes": ["idli"], "avoid_words": ["dosa"]}),
        ("murg masala dikhao yaar", {"dishes": ["chicken masala"]}),
    ],
)
def test_hinglish(text, wishes):
    assert read(text) == wishes


@pytest.mark.parametrize(
    ("texts", "eats"),
    [
        (
            "we don't eat meat | no meat | meatless | meat free | I'm off meat | meat nahi",
            "eggetarian",
        ),
        ("nobody here eats non-veg | no one eats meat | none of us eat non veg", "eggetarian"),
        (
            "I never eat meat | my family doesn't eat meat | I hate meat | no more non veg",
            "eggetarian",
        ),
        ("non veg please | something with meat | I don't mind non veg | why not non veg", "nonveg"),
        ("not veg but non veg | no veg only non veg | no, non veg | no egg non veg", "nonveg"),
        ("I don't want veg I want non veg", "nonveg"),
    ],
)
def test_with_or_without_meat(texts, eats):
    for text in texts.split(" | "):
        assert read(text)["diet"] == eats, text


def test_without_any_allergen():
    every = sorted(diet.ALLERGENS)
    for text in (
        "something without allergens | no allergens please | food free of any allergens | "
        "allergen-free food | hypoallergenic | avoid all the common allergens"
    ).split(" | "):
        assert read(text) == {"avoid_allergens": every}, text
    assert read("allergen-free dosa") == {"dishes": ["dosa"], "avoid_allergens": every}
    # These are no wish at all.
    for text in ("the allergens of a dosa", "all the allergens in a dosa"):  # and not "no dosa"
        assert read(f"do you check {text}?") == read(f"info on {text}") == {"dishes": ["dosa"]}
    for text in ("allergies to soy", "an allergy to soy", "allergies against soy"):
        assert read(f"can you handle {text}?") == {"avoid_allergens": ["soy"]}, text
    assert "peanut" in read("do you check for allergies like peanut?")["unsure"]
    for text in ("I have no allergies", "do you handle allergies?", "what allergens are in it"):
        assert read(text) == {}, text
    assert read("do you handle nut allergies?") == {"avoid_allergens": ["peanut", "tree_nut"]}


def test_an_unclear_allergen_is_reported_not_guessed():
    assert read("my doctor warned me about prawns")["unsure"] == ["prawn"]
    assert read("my doctor warned me about soy")["unsure"] == ["soy"]
    assert "unsure" not in read("noodles in soy sauce")  # that is food
    # The "no" is about a word that no menu has, so it may be about the prawns too.
    assert read("prawns and mushrooms make me ill")["unsure"] == ["prawn"]
    assert "unsure" not in read("show me prawns, no mushrooms")
    assert "unsure" not in read("truffle egg fried rice")  # that is clearly a dish
    assert "unsure" not in read("prawns please")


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


@pytest.mark.parametrize(
    ("text", "portions"),
    [
        ("dosa from Paradise 2", {}),
        ("a dosa from Hotel Empire 24 please", {}),
        ("dosa at Blue Lagoon 7, no onion", {}),
        ("2 dosas from Paradise 5", {"dosa": 2}),
        # Here the number counts something, or it is a limit.
        ("from you 2 dosas", {"dosa": 2}),
        ("dosa from there, 2 plates", {"dosa": 2}),
        ("dosa, 12 main road", {}),
    ],
)
def test_the_number_of_a_place_counts_no_portions(text, portions):
    assert read(text).get("portions", {}) == portions


def test_a_number_after_at_can_be_a_limit():
    assert read("spice level at most 1") == {"max_spice_level": 1}
    assert read("rated at least 4") == {"min_rating": 4}


def test_place_names_are_not_food():
    assert take_out_places("best biryani in Hyderabad", "Hyderabad") == ("best biryani  ", None)
    assert take_out_places("hyderabadi biryani", "Pune") == ("hyderabadi biryani", None)
    assert take_out_places("chaat in new delhi", "Mumbai")[1] == "Delhi"
    assert take_out_places("dosa near HSR Layout", "Mumbai")[1] == "Bengaluru"


@pytest.mark.parametrize(
    ("text", "portions", "people"),
    [
        ("3 spicy veg dosas under 300", {"dosa": 3}, None),
        ("three really good masala dosas", {"masala dosa": 3}, None),
        ("2 masala dosas 3 vadas", {"masala dosa": 2, "vada": 3}, None),
        ("2 dosas, 3 vadas and a biryani", {"dosa": 2, "vada": 3}, None),
        ("masala dosa x2", {"masala dosa": 2}, None),
        ("masala dosa x 2, vada", {"masala dosa": 2}, None),
        ("dosa: 2, vada: 4", {"dosa": 2, "vada": 4}, None),
        ("masala dosa 2 plates", {"masala dosa": 2}, None),
        ("two plates of masala dosa", {"masala dosa": 2}, None),
        ("half a dozen vadas", {"vada": 6}, None),
        ("a dozen vadas and a couple of dosas", {"vada": 12, "dosa": 2}, None),
        ("mujhe do dosa chahiye", {"dosa": 2}, None),
        ("no onion, 2 dosas", {"dosa": 2}, None),
        ("deliver 2 dosas to flat 12 by 8 pm", {"dosa": 2}, None),
        ("a chicken biryani and 2 veg biryanis", {"biryani": 2}, None),
        ("2 dosas for 2 people", {"dosa": 2}, 2),
        ("dosa and vada for 3", {}, 3),
        ("we are 5, biryani please", {}, 5),
        ("biryani for a family of 4", {}, 4),
        # No number of portions
        ("dosa to flat 12", {}, None),
        ("dosa in 30", {}, None),
        ("dosa for 80", {}, None),
        ("dosa do", {}, None),
        ("do you have dosa", {}, None),
        ("the one with paneer", {}, None),
        ("my 3 year old wants a dosa", {}, None),
        ("1.5 plates of biryani", {}, None),
        ("1/2 plate biryani", {}, None),
        ("dosa rated 4 stars", {}, None),
        ("biryani under 300 in 30 minutes, spice 3", {}, None),
    ],
)
def test_how_many(text, portions, people):
    wishes = read(text)
    assert (wishes.get("portions", {}), wishes.get("people")) == (portions, people)
    assert "unknown" not in wishes


@pytest.mark.parametrize(
    ("text", "for_all"),
    [
        ("I'm vegetarian, chicken biryani and dosa", True),
        ("we are all pure veg", True),
        ("only jain food", True),
        ("biryani, veg only", True),
        ("hum shakahari hain", True),
        ("a chicken biryani and a veg biryani", False),
        ("is the veg biryani good", False),
    ],
)
def test_a_diet_of_a_person_or_of_one_dish(text, for_all):
    assert read(text).get("diet_for_all", False) is for_all


@pytest.mark.parametrize(
    ("text", "avoids", "unsure"),
    [
        # "No" about something else rules nothing out.
        ("no problem with egg", [], []),
        ("no worries. egg fried rice", [], []),
        ("not allergic to anything, egg please", [], []),
        ("I have no restrictions", [], []),
        ("no hurry, hmm, a dosa", [], []),
        ("order it without asking me, no need to confirm", [], []),
        # A "no" that belongs to nothing, next to an allergen: better ask.
        ("eggs and me are no friends", [], ["egg"]),
        ("egg is not my thing", ["egg"], []),
        ("I don't think egg is ok", [], ["egg"]),
        ("dont you dare put egg", [], ["egg"]),
        # Clear enough.
        ("not ok with egg", ["egg"], []),
        ("no need for egg", ["egg"], []),
        ("I don't do well with eggs", ["egg"], []),
        ("egg doesn't sit well with me", ["egg"], []),
    ],
)
def test_a_no_about_something_else(text, avoids, unsure):
    wishes = read(text)
    assert wishes.get("avoid_allergens", []) == avoids
    assert [w.removesuffix("s") for w in wishes.get("unsure", [])] == unsure
    assert "cannot_check" not in wishes


LISTS = ["{} and {}", "{}, {}", "{} or {}", "{}/{}", "{} & {}", "both {} and {}", "{} and also {}"]


@pytest.mark.parametrize("words", LISTS)
@pytest.mark.parametrize(
    "said",
    """
    {} make me ill | {} always make me feel sick | {} upset my stomach | {} give me a rash
    {} are bad for me | {} are not safe for me | {} aren't ok | {} don't agree with me
    {} allergy | {} free please | {} nahi | {} ke bina | {} are off limits | {} are both out
    never give me {} | don't send me {} | no {} | I'm allergic to {} | keep {} out | without {}
    """.replace("\n", "|").split("|"),
)
def test_no_is_about_the_whole_list(words, said):
    if not said.strip() or said.count("both") + words.count("both") > 1:
        return
    # Peanut butter has no dairy in it, and neither has almond milk.
    for one, other, tags in (
        ("peanuts", "eggs", ["egg", "peanut"]),
        ("soy sauce", "peanut butter", ["peanut", "soy"]),
        ("prawns", "almond milk", ["shellfish", "tree_nut"]),
    ):
        text = said.strip().format(words.format(one, other))
        assert read(text) == {"avoid_allergens": tags}, text


@pytest.mark.parametrize(
    ("text", "wishes"),
    [
        ("no peanuts and a dosa", {"dishes": ["dosa"], "avoid_allergens": ["peanut"]}),
        ("no onion and some paneer", {"dishes": ["paneer"], "diet": "jain"}),
        (
            "peanuts nahi aur 2 dosas",
            {"dishes": ["dosa"], "portions": {"dosa": 2}, "avoid_allergens": ["peanut"]},
        ),
        # Another allergen is one more thing to leave out.
        ("no peanuts and an egg", {"avoid_allergens": ["egg", "peanut"]}),
        ("no nuts and something with milk", {"avoid_allergens": ["dairy", "peanut", "tree_nut"]}),
        # And here nothing new begins.
        ("no egg or a dosa", {"avoid_allergens": ["egg"], "avoid_words": ["dosa"]}),
        ("I don't want a dosa and a vada", {"avoid_words": ["dosa", "vada"]}),
    ],
)
def test_a_wish_after_an_ingredient_to_leave_out(text, wishes):
    found = read(text)
    found.pop("only_sure_if_jain", None)
    assert found == wishes


def test_neither_nor():
    assert read("neither egg nor soy please") == {"avoid_allergens": ["egg", "soy"]}
    assert read("peanuts, egg, and prawns make me ill") == {
        "avoid_allergens": ["egg", "peanut", "shellfish"]
    }


@pytest.mark.parametrize("words", LISTS)
@pytest.mark.parametrize("said", ["I love {}", "{} please", "{} are great", "show me {}"])
def test_a_wish_for_two_foods_is_no_allergy(words, said):
    wishes = read(said.format(words.format("prawns", "eggs")))
    assert "avoid_allergens" not in wishes
    assert {"prawn", "egg"} <= set(" ".join(wishes["dishes"]).split())


@pytest.mark.parametrize(
    ("text", "wishes"),
    [
        # Who is allergic to paneer can't have milk either.
        ("I'm allergic to paneer", {"avoid_allergens": ["dairy"]}),
        ("egg and butter allergy", {"avoid_allergens": ["dairy", "egg"]}),
        ("intolerant to soy, lassi and raita", {"avoid_allergens": ["dairy", "soy"]}),
        ("no paneer", {"avoid_words": ["paneer"]}),
        # What comes after the allergy is a wish.
        (
            "I'm allergic to egg, butter chicken please",
            {"dishes": ["butter chicken"], "avoid_allergens": ["egg"]},
        ),
        ("allergic to egg, I want paneer", {"dishes": ["paneer"], "avoid_allergens": ["egg"]}),
        # Seafood is fish, too, and only its name tells.
        (
            "I'm allergic to seafood, a dosa please",
            {
                "dishes": ["dosa"],
                "avoid_allergens": ["shellfish"],
                "avoid_words": ["fish"],
            },
        ),
        (
            "no sea food or squid",
            {"avoid_allergens": ["shellfish"], "avoid_words": ["fish"]},
        ),
        ("seafood please", {"dishes": ["seafood"]}),
        ("allergic to semolina and hazelnuts", {"avoid_allergens": ["gluten", "tree_nut"]}),
        ("no whey, edamame or barley", {"avoid_allergens": ["dairy", "gluten", "soy"]}),
        # The languages of our cities.
        ("verkadalai allergy", {"avoid_allergens": ["peanut"]}),
        ("muttai aur kolambi nahi", {"avoid_allergens": ["egg", "shellfish"]}),
    ],
)
def test_other_names_for_an_allergen(text, wishes):
    assert read(text) == wishes


@pytest.mark.parametrize(
    ("text", "wishes"),
    [
        (
            "मुझे चिली पनीर चाहिए, मूंगफली से एलर्जी है",
            {"dishes": ["chilli paneer"], "avoid_allergens": ["peanut"]},
        ),
        # The same word with another sign for the nasal, and a letter with a dot below.
        ("मूँगफली नहीं", {"avoid_allergens": ["peanut"]}),
        ("बिना दूध और अंडे के", {"avoid_allergens": ["dairy", "egg"]}),
        ("दो मसाला डोसा और एक वड़ा", {"dishes": ["masala dosa", "vada"]}),
        ("३०० रुपये से कम में कुछ तीखा", {"max_price": 300, "min_spice_level": 3}),
        ("मैं शाकाहारी हूँ", {"diet": "veg", "diet_for_all": True}),
    ],
)
def test_hindi_in_its_own_script(text, wishes):
    found = read(in_latin(text))
    found.pop("portions", None)
    assert found == wishes and unread(in_latin(text)) == []


def test_words_in_a_script_that_code_cannot_read():
    assert unread(in_latin("मुझे बैंगन चाहिए!")) == ["बैंगन"]
    assert unread("எனக்கு தோசை, please") == ["எனக்கு", "தோசை"]
    assert unread("crème brûlée under ₹300 👍🏽 … 100% ½") == []


@pytest.mark.parametrize(
    ("text", "wishes"),
    [
        ("honestly, I guess a masala dosa after work", {"dishes": ["masala dosa"]}),
        ("oh wait, it's my girlfriend's birthday on Friday", {}),
        ("I'll have a better vada", {"dishes": ["vada"]}),  # not a butter vada
        ("Merry Christmas! Some quick bites, please", {"sort_by": "eta"}),
        ("something warm and juicy", {"like": ["warm"], "tastes": ["juicy"]}),
        # A dish word stays one, and what matters for someone's health is never dropped in silence.
        ("a light lunch", {"dishes": ["light"]}),
        ("I am diabetic", {"unstated": ["diabetic"]}),
        ("halal chicken", {"dishes": ["chicken"], "unstated": ["halal"]}),
        ("a low calorie lunch, high in protein", {"unstated": ["calorie", "protein"]}),
        ("a masala dosa for my navratri fast", {"dishes": ["masala dosa"], "unstated": ["vrat"]}),
        ("I'm fasting today", {"unstated": ["vrat"]}),
        ("a fast lunch, my fast delivery please", {"sort_by": "eta"}),
        # Next to an allergen, small talk is a warning.
        ("eggs and I broke up", {"dishes": ["egg"], "unsure": ["egg"]}),
        ("suddenly, prawns", {"dishes": ["prawn"], "unsure": ["prawn"]}),
        ("eggs feel too heavy", {"dishes": ["egg"], "like": ["heavy"], "unsure": ["egg"]}),
    ],
)
def test_small_talk_is_not_food(text, wishes):
    assert read(text) == wishes


def test_no_word_is_both_a_filler_and_small_talk():
    """A filler such as "please" says nothing at all, so it must not count as a warning."""
    assert not (SMALL_TALK | TASTES | UNSTATED) & _FILLER
    assert not SMALL_TALK & (TASTES | UNSTATED) and not TASTES & UNSTATED
