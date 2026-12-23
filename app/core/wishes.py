"""Turns everyday words into filters: "spicy veg under 300 in 30 min, no peanuts".

This is plain pattern matching, with no AI model, so it is instant, free and predictable. Three
places use it: the query of search_restaurants, the search box in the web app, and Genie when no
model is available.

It never guesses about safety. If someone says "no sesame" and the dataset has no sesame tag, the
word ends up in `cannot_check`, so the caller can say so.
"""

import re
from difflib import get_close_matches
from typing import Literal

from pydantic import BaseModel

from app.core import diet

SortBy = Literal["recommended", "rating", "eta", "price"]

_SPELLINGS = {
    "biriyani": "biryani", "briyani": "biryani", "biriani": "biryani", "panneer": "paneer",
    "dosai": "dosa", "idly": "idli", "wada": "vada", "chhole": "chole", "choley": "chole",
    "chilly": "chilli", "chili": "chilli", "chow": "noodle", "chowmein": "noodle",
    "shrimp": "prawn", "jhinga": "prawn", "murgh": "chicken", "murgi": "chicken",
    "chiken": "chicken", "lamb": "mutton", "goat": "mutton", "gosht": "mutton",
    "machli": "fish", "machhi": "fish", "kekda": "crab", "anda": "egg", "chawal": "rice",
    "golgappa": "pani",
}  # fmt: skip
# Words that mean a cuisine even though no dish name contains them.
_CUISINE_WORDS = {
    "South Indian": "tiffin udupi",
    "North Indian": "punjabi mughlai",
    "Chinese": "chinese indochinese",
    "Street Food": "chaat snack",
    "Desserts": "dessert sweet mithai meetha",
    "Healthy": "healthy light diet fitness",
    "Seafood": "seafood coastal",
    "Biryani": "",
}
_FILLER = set(
    """
    a an the and or of to in on at for from with by near nearby me my i im we us our you your it
    its is are am be was that this these those some something anything everything any all one
    order get give want need like love would could should can please pls plz just really very
    show find search have has had eat eating food dish meal item cuisine thing stuff option
    lunch dinner breakfast brunch supper today tonight tomorrow now later morning evening night
    good nice tasty yummy delicious great amazing decent fresh hungry feel feeling craving mood
    recommend recommended suggest suggestion whatever they arrive arrives arriving deliver
    delivered delivery come reach within under home office house party friend family people person
    restaurant place shop kitchen outlet menu open available there here do does what which who
    how so too also ok okay hey hi hello yes no not without mujhe kuch koi chahiye khana khane
    ka ki ke ko hai hain mein se wala wali bhai yaar aur dena dedo mangwa mangao karo kar do
    make add put but two three four five six seven eight nine ten couple few problem idea thank
    preference rush thing
    """.split()
)

_ALLERGEN = "(?:" + "|".join(sorted(diet.ALLERGEN_WORDS, key=len, reverse=True)) + ")s?"
_NEGATIVE = (
    r"(?:no|without|avoid(?:ing)?|minus|skip|bina|allergic to|allerg(?:y|ies) to|intolerant to|"
    r"can ?not (?:have|eat)|cant (?:have|eat)|dont (?:want|eat|like|have))(?: any| the)?"
)
_MONEY = r"(?:₹|rs\.?|inr|rupees?|rupaye?|bucks|/-)"
_SPICY = r"(?:spic(?:y|es?|ed)|hot|te+kh\w*|tikh\w*|chatpat\w*)"


class Wishes(BaseModel):
    """What the words asked for. Only the parts that were said are filled in."""

    words: list[str] = []  # dish, cuisine or restaurant words
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] | None = None
    avoid_allergens: list[str] = []
    avoid_words: list[str] = []
    max_price: int | None = None
    max_eta_minutes: int | None = None
    min_rating: float | None = None
    min_spice_level: int | None = None
    max_spice_level: int | None = None
    sort_by: SortBy | None = None
    corrected: dict[str, str] = {}  # spelling we changed
    cannot_check: list[str] = []  # things to avoid that the dataset says nothing about


def tokens(text: str) -> list[str]:
    """Lowercase words without a plural s, so "Dosas" and "dosa" are the same word."""
    found = re.findall(r"[a-z0-9]+", text.lower())
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in found]


def cuisine_tokens(cuisine: str) -> set[str]:
    return set(tokens(f"{cuisine} {_CUISINE_WORDS.get(cuisine, '')}"))


def read_wishes(text: str, vocabulary: set[str]) -> Wishes:
    """`vocabulary` is every word a dish, cuisine or restaurant uses. It fixes spelling."""
    wishes = Wishes()
    rest = f" {text.lower().replace('’', '').replace(chr(39), '')} "
    rest = re.sub(r"(?<=\d),(?=\d{3})", "", rest)
    rest = re.sub(r"\b(\d+)\s*k\b", r"\g<1>000", rest)

    def take(pattern: str) -> re.Match | None:
        """Finds a phrase and removes it, so no word is read twice."""
        nonlocal rest
        found = re.search(pattern, rest)
        if found:
            rest = f"{rest[: found.start()]} , {rest[found.end() :]}"
        return found

    # Time before money, because "in 30 minutes" also looks like a price limit.
    if take(r"\b(?:in |within |under )?(?:half an hour|half hour|aadhe? ghante?)\b"):
        wishes.max_eta_minutes = 30
    elif take(r"\b(?:in |within |under )?(?:an|one|1|ek) (?:hour|hr|ghante?)\b"):
        wishes.max_eta_minutes = 60
    elif m := take(r"\b(\d{1,3})\s*-?\s*(?:minutes?|mins?)\b"):
        wishes.max_eta_minutes = int(m[1])

    stars = r"(?:above |over |at least )?([1-5](?:\.\d)?)"
    if m := take(rf"\b{stars}\s*\+?\s*stars?\b") or take(rf"\brat(?:ed|ing) {stars}\+?"):
        wishes.min_rating = float(m[1])

    take(rf"\b(?:above|over|more than|at least|minimum)\s*{_MONEY}?\s*\d{{2,5}}\s*{_MONEY}?")
    limit = r"(?:under|below|less than|within|up ?to|max(?:imum)?|not more than|at most|budget)"
    for pattern in (
        rf"\b{limit}(?: is| of)?\s*{_MONEY}?\s*(\d{{2,5}})\b\s*{_MONEY}?",
        rf"\b(\d{{2,5}})\s*{_MONEY}?\s*(?:ke andar|se kam|ke neeche|tak|max|or less)\b",
        rf"(?:{_MONEY}\s*(\d{{2,5}}))\b",
        rf"\b(\d{{2,5}})\s*{_MONEY}",
    ):
        if m := take(pattern):
            wishes.max_price = int(m[1])
            break

    avoid: set[str] = set()
    joined = rf"{_ALLERGEN}(?:(?:\s*(?:,|/|&)\s*|\s+)(?:(?:and|or|nor|no|any)\s+)*{_ALLERGEN})*"
    phrases = (rf"\b{_NEGATIVE}\s+{joined}\b", rf"\b{joined}[ -]*(?:free|allerg\w*|intoleran\w*)\b")
    for pattern in phrases:
        while m := take(pattern):
            for word in re.findall(rf"\b{_ALLERGEN}\b", m[0]):
                avoid.update(diet.allergens_named(word))
    if take(r"\begg ?less\b"):
        avoid.add("egg")

    if take(rf"\b(?:not|no|non|without|zero)\s+(?:(?:too|very|so|that|much)\s+)?{_SPICY}\b"):
        wishes.max_spice_level = 1
    elif take(rf"\b(?:less|low|lightly|kam)\s+{_SPICY}\b|\b(?:mild|bland|phee?ka)\b"):
        wishes.max_spice_level = 2
    elif take(rf"\bmedium(?:\s+{_SPICY})?\b"):
        wishes.min_spice_level, wishes.max_spice_level = 2, 3
    elif take(rf"\b(?:very|extra|super|really|bahut)\s+{_SPICY}\b|\bfiery\b"):
        wishes.min_spice_level = 4
    elif take(rf"\b{_SPICY}\b"):
        wishes.min_spice_level = 3

    if take(r"\bnon[ -]*veg(?:etarian)?\b"):
        wishes.diet = "nonveg"
    if take(r"\begg[ie]tarian\b"):
        wishes.diet = "eggetarian"
    if take(r"\bvegan\b"):
        wishes.diet = "veg"
        avoid.update(["dairy", "egg"])
    if take(r"\b(?:pure[ -]*)?(?:vegetarian|veggie|shakahari|veg)s?\b"):
        wishes.diet = "veg"
    if take(r"\bjain\b"):
        wishes.diet = "jain"

    if take(r"\b(?:cheap(?:est)?|budget|affordable|inexpensive|sast[aie])\b"):
        wishes.sort_by = "price"
    elif take(r"\b(?:fast(?:est)?|quick(?:est|ly)?|jaldi|asap|soon(?:est)?)\b"):
        wishes.sort_by = "eta"
    elif take(r"\b(?:best|top|popular|famous)(?: rated)?\b"):
        wishes.sort_by = "rating"

    def known(word: str) -> str | None:
        """The word as our catalogue spells it."""
        word = _SPELLINGS.get(word, word)
        if word in vocabulary:
            return word
        if len(word) >= 4:
            if any(v.startswith(word) for v in vocabulary):
                return word
            close = get_close_matches(word, vocabulary, n=1, cutoff=0.8)
            return close[0] if close else None
        return None

    while m := take(rf"\b{_NEGATIVE}\s+(\w+)"):
        (word,) = tokens(m[1])[:1] or [""]
        if word and word not in _FILLER:
            if known(word):
                wishes.avoid_words.append(known(word))
            else:
                wishes.cannot_check.append(word)

    for word in tokens(rest):
        if word.isdigit() or word in _FILLER:
            continue
        spelled = known(word) or word
        if spelled != word and _SPELLINGS.get(word) != spelled:
            wishes.corrected[word] = spelled
        if spelled not in wishes.words:
            wishes.words.append(spelled)
    wishes.avoid_allergens = sorted(avoid)
    return wishes


def describe(w: Wishes) -> str | None:
    """One line that says how the words were read, so a mistake is easy to spot."""
    parts = [" ".join(w.words)] if w.words else []
    if w.diet:
        parts.append(f"{w.diet} only")
    if w.min_spice_level is not None:
        parts.append(f"spice {w.min_spice_level} or more")
    if w.max_spice_level is not None:
        parts.append(f"spice {w.max_spice_level} or less")
    if w.max_price is not None:
        parts.append(f"up to ₹{w.max_price}")
    if w.max_eta_minutes is not None:
        parts.append(f"within {w.max_eta_minutes} minutes")
    if w.min_rating is not None:
        parts.append(f"rated {w.min_rating:g} or more")
    if w.avoid_allergens:
        parts.append("without " + " or ".join(a.replace("_", " ") for a in w.avoid_allergens))
    if w.avoid_words:
        parts.append("no " + " or ".join(w.avoid_words))
    if w.sort_by:
        parts.append(f"sorted by {w.sort_by}")
    return ", ".join(parts) or None
