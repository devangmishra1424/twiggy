"""Who eats together, as in "plan a dinner for 6, two of us are vegetarian and one is Jain".

Everywhere else a diet that someone names is a rule for all food, which is the safe way to read
"Jain food, please". Here it belongs to some of the people, and the others may eat more. So only
words that clearly count somebody are read like that. The rest of the message stays as it was.
"""

import re
from collections import Counter
from typing import NamedTuple

from app.core import catalog, menus
from app.core.wishes import (
    AND_ALSO,
    NUMBERS,
    ONE_OF_US,
    PEOPLE,
    RELATIVE,
    Wishes,
    count_people,
    describe,
    is_a_kitchen,
    tokens,
)
from app.genie import listen

_MANY = 3  # From here on, nobody wants the same dish for everyone unless they name it.

_MEAL = (
    r"(?:meals?|dinner|lunch|brunch|breakfast|supper|foods?|menu|party|feast|treat|khana|"
    r"get ?together|celebration|something|order)"
)
# These ask for a whole meal. If they don't say for how many, Genie asks.
_PLANS = re.compile(
    rf"\bplan(?:ning)?\b(?=[^.!?]{{0,40}}\b{_MEAL}\b)|\b{_MEAL} (?:ka |ki |ko )?plan\b|"
    r"\b(?:an? )?(?:big )?(?:feast|banquet|buffet|potluck|party)\b|"
    r"\bfamily (?=(?:dinner|lunch|brunch|breakfast|meal|supper)\b)|"
    r"\b(?:for|with) (?:the |my |our )?(?:whole |entire )?family\b"
)
# These do as well, once it is clear that several people eat.
_VARIED = re.compile(
    r"\b(?:an? )?(?:nice |good |big )?(?:mix(?:ture)?|variety|assortment|spread)\b(?: of\b)?|"
    r"\b(?:selection|range) of\b|"
    r"\b(?:different|various|several|multiple|mixed) (?=(?:dishes|things|items|foods?)\b)|"
    r"\b(?:a (?:bit|little)|some|one) of (?:everything|each)\b|"
    r"\b(?:something|one)(?: different)? for (?:everyone|everybody|each|all)\b(?: of us\b)?|"
    r"\bsab ke liye\b"
)
# A search takes "for 30" for neither people nor money, as it can't tell. A plan is for people.
_FOR_MANY = re.compile(
    r"\bfor (\d\d)\b(?= *(?:$|[,.;:!?]|(?:under|within|below|and|with|in|on|at|tonight|today|"
    r"tomorrow|please)\b))"
)
# Of these, the ones that also begin names of dishes, such as "party thali" and "variety rice".
_NOUNS = ("feast", "banquet", "buffet", "party", "mix", "variety", "assortment", "spread")

_KINDS = {
    "nonveg": r"non ?veg(?:etarian)?s?|(?:every|any)thing(?! but| except)|sab ?kuch|meat|"
    r"(?:(?<=eat )|(?<=eats ))(?:chicken|fish|mutton)",
    "jain": r"jains?",
    "eggetarian": r"egg[ie]tarians?",
    "veg": r"(?:pure )?(?:vegetarians?|veggies?|veg|shakahari)",
}
_KIND = "(?:" + "|".join(rf"(?P<{name}>{words})" for name, words in _KINDS.items()) + ")"
_NUMBER = rf"(?:\d{{1,2}}|{'|'.join(NUMBERS)})"
_PERSON = rf"(?:(?:{'|'.join(sorted(PEOPLE))}|{RELATIVE}|other|one|more)(?:s|ren)?)"
_SOMEONE = (
    rf"\b(?:(?P<who>{ONE_OF_US}(?:{AND_ALSO}{ONE_OF_US})*)|"  # "my wife and I"
    r"(?:he|she|another|someone|somebody|(?:the )?other)(?: one)?|"
    rf"(?P<number>{_NUMBER}|half)(?: more)?(?: of (?:us|them|the \w+|my \w+|our \w+))?"
    rf"(?: {_PERSON})*)"
)
_ARE = (
    r"(?:(?:is|are|am|who|that|has|have|eats?|takes?|likes?|prefers?|wants?|keeps?|can|only|just|"
    r"also|all|both|strictly|strict|an?|hain?|khat[ae]) )*"
)
_DONT_EAT = (
    r"(?:who |that )?(?:do(?:es)? not|do(?:es)?n'?t|never|can(?:not|'?t)) (?:eat|have|take|touch) "
    r"(?:any )?(?:meat|non ?veg\w*|chicken|fish)\b"
)
# What may come next, as "2 veg biryanis" are no people.
_END = (
    r"(?:(?= *(?:$|[,.;:!?&+()\d]))|(?= (?:and|or|aur|but|with|for|in|under|within|below|up ?to|"
    rf"max|budget|hain?|eaters?|foods?|meals?|plates?|portions?|please|who|so|{_PERSON}|"
    rf"{_NUMBER})\b))"
)
_PHRASES = (
    rf"{_SOMEONE} {_DONT_EAT}",  # most people in India who say so leave out eggs as well
    rf"{_SOMEONE} {_ARE}{_KIND}{_END}",
    rf"\b(?:my|our|an?|the) {_KIND} (?P<relative>{RELATIVE})\b(?!s|ren)",  # "my vegetarian wife"
    rf"\b(?:with|and|including|plus) an? {_KIND}(?= *(?:$|[,.;:!?]))",
)
_THE_REST = re.compile(
    rf"\b(?:the |all )*(?:others?|rest|remaining|everyone else|everybody else|baa?ki)"
    rf"(?: of (?:us|them))?(?: {_PERSON})* {_ARE}{_KIND}{_END}"
)
_ME = re.compile(r"\b(?:i|me|myself|main|mai)\b")
_ONLY_ME = re.compile(r"\b(?:just|only) (?:for )?me\b|\bmyself\b|\balone\b|\bfor me$")
# "About 6" and "4 or 5", as answers to "How many of you eat?", and "no, 5 now" later on.
_NOTHING_BUT = re.compile(
    rf"\W*(?:(?:about|around|maybe|just|only|we|are|no|sorry|actually|make it|for)\W+)*"
    rf"(?:{_NUMBER} ?(?:-|to|or) ?)?({_NUMBER})(?: (?:now|instead|then|please))*\W*"
)

# "Two more dosas" are no people, and "my son isn't eating eggs" does not mean that he stays away.
_NO_FOOD = (
    r"(?= *(?:$|[,.;:!?&]|(?:and|who|that|with|for|now|please|today|tonight|at|on|so|then)\b))"
)
# While they are planning, somebody may join them or drop out.
_COMING = (
    r"(?: (?:is|are|will|also|be|now|might|going|to|come|coming|join|joining|there|over|along|us|"
    r"in|too|as well|with)\b)*"
)
_NOT_COMING = (
    r"(?:(?:(?:is|are|was|were|will|could|may|might|do|does|did) ?(?:not|n'?t)|can ?(?:not|'?t)|"
    r"won'?t)(?: (?:be|able|to))* (?:come|coming|join|joining|make it|there|eating)|"
    r"(?:(?:has|have|had|just) )*(?:dropped out|cancell?ed|backed out|bailed(?: out)?|left))"
    rf"{_NO_FOOD}"
)
_THEY = rf"(?P<who>{ONE_OF_US}(?:{AND_ALSO}{ONE_OF_US})*)"
_A_PERSON = rf"(?: {_KIND}(?: {_PERSON})*| (?:{'|'.join(sorted(PEOPLE))}|{RELATIVE})(?:s|ren)?)"
_JOINS = (
    rf"\b(?P<number>{_NUMBER}) (?:more|extra|additional)(?:{_A_PERSON})?{_COMING}{_NO_FOOD}",
    rf"\b(?:another|an? extra){_A_PERSON}{_COMING}{_NO_FOOD}",
    rf"\b(?P<number>{_NUMBER}){_A_PERSON} (?:more|extra)\b{_COMING}{_NO_FOOD}",
    rf"\b{_THEY} (?:(?:is|are|will|also|be) )*(?:comes?|coming|joins?|joining)\b{_COMING}",
    rf"(?:\bplus |\+ ?)(?P<number>{_NUMBER})(?: {_PERSON})*{_NO_FOOD}",
)
_DROPS_OUT = (
    rf"\b(?P<number>{_NUMBER})(?:{_A_PERSON})? (?:less|fewer)(?: {_PERSON})*{_NO_FOOD}",
    rf"\b(?:{_THEY}|(?P<number>{_NUMBER})(?: of (?:us|them|the \w+))?(?: {_PERSON})*|he|she|"
    rf"someone|somebody) {_NOT_COMING}",
    rf"\bminus (?P<number>{_NUMBER})\b{_NO_FOOD}",
)


class Group(NamedTuple):
    people: int | None  # None if they don't say how many
    diets: dict[str, int]  # how many of them keep to which. The others eat what the user eats.
    adds: bool  # these are more than those they named before
    own: str | None  # what the user eats, if they are one of those
    asks: bool  # for a new meal, and not only for a change to the one they are planning
    text: str  # the message without these words, but with everything else they wish for


def read(
    said: str,
    *,
    planning: bool = False,
    so_far: int | None = None,
    before: int | None = None,
    refines: bool = False,
) -> Group | None:
    """None if they don't ask for a meal for several people.

    `planning` is true while they are at it already, for as many as `so_far`. `before` is how many
    they said in the message before this one, and `refines` is true if "for four" can be about a
    dish that they named there.
    """
    text, plans = _take_out(_PLANS, _clean(said))
    text, varied = _take_out(_VARIED, text)
    if plans:
        text = _FOR_MANY.sub(r"for \1 people", text)
    joined = left = 0
    if planning or before:
        text, left = _count(_DROPS_OUT, text, "")
        text, joined = _count(_JOINS, text, "{} are {}")
    text, diets, others, halves, own, are_all = _who_eats_what(text)

    people = None
    if planning and (alone := _NOTHING_BUT.fullmatch(text)):
        people, text = _number(alone[1]), ""
    wishes = catalog.understand(text)
    if joined or left:
        people = wishes.people or max(1, (so_far or before or 1) + joined - left)
    elif text:
        people = wishes.people or (1 if _ONLY_ME.search(text) else before)
    if halves and people:
        diets[halves] += (people + 1) // 2
    counted = sum(diets.values())
    if (are_all and not people) or (people and people < counted):
        people = counted  # "2 veg and 2 non-veg"
    if others and people:
        diets[others] += people - counted

    several = bool(people and people > 1)
    mixed = several and bool(diets) and people != max(diets.values())
    # "Some dosas for the school party" may only be a look. "25 biryanis for a party" is an order.
    counted_dish = max(wishes.portions.values(), default=0) > 1 and "plan" not in said.lower()
    plans = plans and not (names_a_dish(wishes) and (counted_dish or listen.only_looks(said)))
    is_open = not (wishes.unknown or names_a_dish(wishes)) and describe(wishes)
    many = people and people >= _MANY and is_open
    is_new = bool(wishes.dishes) or not refines
    is_whole_meal = mixed or (several and varied) or (many and is_new) or joined or left
    asks = plans or (not planning and bool(is_whole_meal))
    adds = bool(joined or re.search(r"\b(?:more|another)\b", said.lower()))
    return Group(people, dict(diets), adds, own, asks, text) if asks or planning else None


def names_a_dish(wishes: Wishes) -> bool:
    """ "South Indian" is not one, and leaves open what comes on the table."""
    return wishes.usual or not all(map(is_a_kitchen, wishes.dishes))


def _clean(said: str) -> str:
    text = said.lower().replace("’", "'")
    text = re.sub(r"(?<=[a-z])-(?=[a-z])", " ", text)  # "non-veg"
    text = re.sub(r"\bi'?m\b", "i am", text)
    text = re.sub(r"'s (?=(?:an? |strict |pure |only )*(?:veg|jain|egg[ie]t|non))", " is ", text)
    return " ".join(text.split())


def _take_out(pattern: re.Pattern, text: str) -> tuple[str, bool]:
    """Without these words, unless they are part of a name, as in "party thali"."""
    found = pattern.search(text)
    if not found:
        return text, False
    following = tokens(text[found.end() :])[:1]
    is_name = found[0].endswith(_NOUNS) and menus.current().vocabulary & {*following}
    return (text, False) if is_name else (text.replace(found[0], " ", 1), True)


def _count(patterns: tuple[str, ...], text: str, they_eat: str) -> tuple[str, int]:
    """How many people these speak of. In the text, `they_eat` says what those with a diet eat."""
    people = 0

    def take(found: re.Match) -> str:
        nonlocal people
        said = found.groupdict()
        who, number = said.get("who"), said.get("number")
        some = count_people(who) if who else _number(number) if number else 1
        if not some:  # "my kids are coming", without a number
            return found[0]
        people += some
        if any(said.get(kind) for kind in _KINDS):
            return f" , {they_eat.format(some, _kind(said))} , "
        goes_on = re.match(r" (?:who|that)\b", found.string[found.end() :])  # "who are vegetarian"
        return f" , {some}" if goes_on else " , "

    for pattern in patterns:
        text = re.sub(pattern, take, text)
    return text, people


def _number(word: str) -> int:
    return NUMBERS.get(word) or int(word)


def _who_eats_what(
    text: str,
) -> tuple[str, Counter[str], str | None, str | None, str | None, bool]:
    """What is left of the text, how many keep to which diet, what the others eat, what half of
    them eat, what the user eats, and whether those who were counted are all of them."""
    diets: Counter[str] = Counter()
    others = halves = own = None

    def count(found: re.Match) -> str:
        nonlocal halves, own
        said = found.groupdict()
        who, number = said.get("who"), said.get("number")
        kind = _kind(said)
        if number == "half":
            halves = kind
            return " , "
        people = count_people(who) if who else _number(number) if number else 1
        if not people:  # "my kids are vegetarian", so it counts for all food
            return found[0]
        if who and _ME.search(who):
            own = kind
        diets[kind] += people
        return f"my {said['relative']}" if said.get("relative") else " , "

    if rest := _THE_REST.search(text):
        others = _kind(rest.groupdict())
        text = text.replace(rest[0], " , ", 1)
    for pattern in _PHRASES:
        text = re.sub(pattern, count, text)
    several = len(diets) > 1 or (own is not None and diets.total() > 1)
    return text, diets, others, halves, own, several and not (others or halves)


def _kind(said: dict[str, str | None]) -> str:
    return next((name for name in _KINDS if said.get(name)), "veg")
