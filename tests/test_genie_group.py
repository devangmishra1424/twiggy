"""Who eats together, as people say it. What counts somebody is no rule for all food, and what is
not about people stays what it was."""

import pytest

from app.genie import group


@pytest.fixture(autouse=True)
def with_menus(database):
    """The words of the dishes, so that "party thali" is known to be one."""


@pytest.mark.parametrize(
    ("said", "people", "diets"),
    [
        ("plan a dinner for 4 under 1500", 4, {}),
        ("help me plan a birthday party for 10", 10, {}),
        ("a feast for six", 6, {}),
        ("a party for 12 with 2 biryanis on the plan", 12, {}),
        ("a mix of dishes for 3", 3, {}),
        ("something for everyone, we are 4", 4, {}),
        ("4 log ke liye khana plan karo, ek jain hai", 4, {"jain": 1}),
        ("4 adults and 2 kids, plan something for lunch", 6, {}),
        ("plan dinner for me and my wife", 2, {}),
        ("2 veg and 2 non-veg people", 4, {"veg": 2, "nonveg": 2}),
        ("one of us is Jain, plan lunch for 5", 5, {"jain": 1}),
        ("we are 6, 2 vegetarians", 6, {"veg": 2}),
        (
            "we are 5: one jain, two veg, others eat everything",
            5,
            {"jain": 1, "veg": 2, "nonveg": 2},
        ),
        ("order food for a party of 12, half of them are veg", 12, {"veg": 6}),
        ("two of us don't eat meat, plan dinner for five", 5, {"veg": 2}),
        (
            "my friend and I are vegetarian, the other two eat everything",
            4,
            {"veg": 2, "nonveg": 2},
        ),
        ("me, my wife and my parents, plan a dinner, my parents are jain", 4, {"jain": 2}),
        ("plan dinner for 3, he's jain and she is vegetarian", 3, {"jain": 1, "veg": 1}),
        ("dinner for me and my vegetarian wife", 2, {"veg": 1}),
        ("dinner with a jain friend", 2, {"jain": 1}),
        ("lunch for 7, 3 veg, 2 jain", 7, {"veg": 3, "jain": 2}),
        ("plan a dinner for 4, two of us eat chicken", 4, {"nonveg": 2}),
        ("chinese for 4 under 1200", 4, {}),
        ("something spicy for 3", 3, {}),
        ("plan a dinner for me", 1, {}),
    ],
)
def test_who_eats(said, people, diets):
    read = group.read(said)
    assert read is not None and read.asks
    assert (read.people, read.diets) == (people, diets)


@pytest.mark.parametrize(
    "said", ["plan dinner", "plan a meal for my family", "food for the whole family", "a party"]
)
def test_nobody_said_how_many(said):
    read = group.read(said)
    assert (read.people, read.diets, read.asks) == (None, {}, True)


@pytest.mark.parametrize(
    "said",
    [
        "dinner for 4 people",  # nothing to go on, so Genie asks what they feel like
        "3 party thalis",
        "2 veg biryanis and 2 chicken biryanis",
        "a veg biryani and a chicken biryani for two",
        "chicken biryani for two",
        "4 veg thalis",
        "one of us is jain, a dosa please",
        "we are vegetarian",
        "dessert for two",
        "my usual for 4",
        "show me some dosas for the school party",
        "25 veg hakka noodles for a party",
        "10 dosas and 5 vadas for the office party",
        "I have dinner plans at 8, get me a snack",
    ],
)
def test_no_meal_for_a_group(said):
    assert group.read(said) is None


@pytest.mark.parametrize(
    ("said", "people", "diets"),
    [
        ("4", 4, {}),
        ("about 10", 10, {}),
        ("4 or 5", 5, {}),
        ("3-4", 4, {}),
        ("two of us", 2, {}),
        ("just me", 1, {}),
        ("we are six", 6, {}),
        ("not sure", None, {}),
        ("two of them are jain", None, {"jain": 2}),
        ("one of us is jain, a dosa please", None, {"jain": 1}),
        ("actually 5", 5, {}),
        ("no, 5 now", 5, {}),
    ],
)
def test_while_they_are_planning(said, people, diets):
    read = group.read(said, planning=True, so_far=6)
    assert (read.people, read.diets, read.asks) == (people, diets, False)


@pytest.mark.parametrize(
    ("said", "people", "diets"),
    [
        ("two more are coming", 8, {}),
        ("2 more friends are joining", 8, {}),
        ("2 guests more", 8, {}),
        ("plus one", 7, {}),
        ("add one more person", 7, {}),
        ("another friend is coming", 7, {}),
        ("my sister is also coming", 7, {}),
        ("my parents and my brother are coming too", 9, {}),
        ("one more jain friend is coming", 7, {"jain": 1}),
        ("two more friends who are vegetarian", 8, {"veg": 2}),
        ("a friend is joining, he is jain", 7, {"jain": 1}),
        ("two more are coming, so we are 9", 9, {}),
        ("one less", 5, {}),
        ("one person less", 5, {}),
        ("one vegetarian less", 5, {}),
        ("two of us can't come", 4, {}),
        ("my wife isn't coming", 5, {}),
        ("me and my wife can't make it", 4, {}),
        ("one of my friends dropped out", 5, {}),
        ("he is not coming", 5, {}),
        # These are no people, or not known by number.
        ("my kids are coming too", None, {}),
        ("one more is vegetarian", None, {"veg": 1}),
        ("two more dishes", None, {}),
        ("one more dessert", None, {}),
        ("my son isn't eating eggs", None, {}),
        ("one of us can't eat peanuts", None, {}),
    ],
)
def test_who_joins_and_who_drops_out(said, people, diets):
    read = group.read(said, planning=True, so_far=6)
    assert (read.people, read.diets) == (people, diets)


def test_who_joins_is_added_to_those_with_the_same_diet():
    for said in ("one more vegetarian", "one more is vegetarian", "a friend joins, he is veg"):
        assert group.read(said, planning=True, so_far=6).adds, said
    assert not group.read("two of us are vegetarian", planning=True, so_far=6).adds


def test_the_last_one_does_not_drop_out():
    assert group.read("three of us can't come", planning=True, so_far=2).people == 1


def test_how_many_they_said_before():
    assert group.read("a mix for everyone") is None
    assert group.read("a mix for everyone", before=4).people == 4
    assert group.read("chinese", before=4).people == 4
    assert group.read("dosa", before=4) is None  # four of the same is what they want
    more = group.read("two more are coming, one of them is jain", before=4)
    assert (more.people, more.diets, more.asks) == (6, {"jain": 1}, True)
    assert group.read("one of us can't come", before=4).people == 3
    assert group.read("two more are coming") is None  # more than how many?


def test_a_limit_for_the_dish_of_before():
    """ "Under 800 for 4 people" after "masala dosa" is about four masala dosas."""
    assert group.read("under 800 for 4 people").people == 4
    assert group.read("under 800 for 4 people", refines=True) is None
    assert group.read("chinese for 4 people", refines=True).people == 4


def test_what_the_user_eats():
    assert group.read("I'm vegetarian, my three friends eat non-veg. Plan a dinner").own == "veg"
    assert group.read("my wife is vegetarian, I eat everything, plan dinner for us").own == "nonveg"
    assert group.read("plan a dinner for 5, one of us is Jain").own is None


@pytest.mark.parametrize(
    ("said", "left"),
    [
        ("plan a dinner for 6 under 2000, one of us is Jain", "under 2000"),
        ("family dinner for 5, my son is allergic to nuts", "my son is allergic to nuts"),
        ("plan a jain dinner for 3", "jain"),
        ("my kids are vegetarian, plan a dinner for 4", "my kids are vegetarian"),
    ],
)
def test_every_other_wish_stays(said, left):
    """Above all an allergy, and a diet that counts for everyone or for nobody knows how many."""
    assert left in group.read(said).text
