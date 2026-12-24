"""What a dish is like, and in which weather it is good.

No menu says that a vada is crisp or that a dal warms you up, but everyone who knows the dish does.
So "something crispy for the rain" needs no model.

These words only choose among the dishes that fit everything else. If none of them is like that,
all stay, and the note says so. They never tell anything about allergens or diet, which come from
the menu alone.
"""

import re
from functools import lru_cache
from typing import Literal

Weather = Literal["rain", "heat", "cold"]

# A dish is like this if all words of one entry are in its name.
_LIKE = {
    "crispy": "vada, dosa, fish fry, manchurian, chilli paneer, puri, chikki",
    "warm": "dal, curry, chole, biryani, khichdi, sambar, paratha, pav bhaji, butter chicken, "
    "rogan josh, kadai paneer, butter masala, crab masala, chettinad chicken, gulab jamun",
    "filling": "biryani, thali, chole, paratha, dal, curry, noodles, fried rice, pav bhaji, "
    "masala dosa, chicken bowl, butter chicken, rogan josh, kadai paneer, butter masala, "
    "crab masala, chettinad chicken",
    "cool": "custard, rasmalai, salad, sprouts, puri, lemon rice",
    "creamy": "butter chicken, dal makhani, butter masala, rasmalai, custard",
    "tangy": "puri, sprouts, lemon rice, dabeli",
    "soft": "idli, upma, khichdi, rasmalai, gulab jamun, custard",
}
_ALSO = {
    "crispy": "crisp crunchy karara karari kurkura kurkure",
    "warm": "warming comforting comfort soothing steaming piping garam garma garmagaram",
    "filling": "heavy hearty satisfying bhari bhaari",
    "cool": "cooling refreshing thanda thande chilled",
    "creamy": "rich indulgent",
    "tangy": "sour khatta",
    "soft": "fluffy",
}
WORDS = {word: like for like, also in _ALSO.items() for word in (like, *also.split())}

_GOOD_IN = {
    "rain": "vada, dosa, fish fry, manchurian, chilli paneer, pav bhaji, kathi roll, paratha, "
    "khichdi",
    "heat": _LIKE["cool"],
    "cold": _LIKE["warm"],
}
WHY = {"rain": "Good in the rain", "heat": "Good in this heat", "cold": "Good in this cold"}


def is_like(name: str, word: str) -> bool:
    """Whether a dish with this name is `word`, such as "crunchy"."""
    return _is_one_of(name, _LIKE[WORDS[word]])


def is_good_in(name: str, weather: Weather) -> bool:
    return _is_one_of(name, _GOOD_IN[weather])


@lru_cache(maxsize=5000)
def _is_one_of(name: str, dishes: str) -> bool:
    words = set(re.findall(r"[a-z]+", name.lower()))
    return any(set(dish.split()) <= words for dish in dishes.split(", "))
