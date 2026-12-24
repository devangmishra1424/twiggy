"""Which dishes of the cart a message means: "the dal", "the second one", "both of them".

`phrases.read_about` then finds out what they want with these dishes. It gets the message with a #
in place of each dish, so "take the dal makhani out" and "take the last one out" are the same.
"""

import re
from collections.abc import Iterator
from difflib import get_close_matches
from typing import NamedTuple

from app.core import diet
from app.core.match import answers_to
from app.core.recommend import base_name
from app.core.wishes import JAIN_AVOIDS, NUMBERS, tokens, usual_spelling
from app.genie import phrases

_WORD = re.compile(r"[\w₹]+(?:['’]\w+)*|[,&+]")
_THE = {"the", "my", "that", "this", "those", "these", "your", "our"}
_ONE = {"one", "dish", "item", "wala", "waala", "wali", "waali"}
_ONES = {"ones", "dishes", "items", "wale", "waale"}
_EACH_OF = {"both", "all", "each", "every", "dono", "saare", "sab"}
_FIRST_OR_LAST = re.compile(
    r"\b(?:the |my )?(?P<end>first|last) (?P<many>two|three|[23])(?: (?:one|dishe|item)s)?\b"
)
_ALL = re.compile(
    r"\b(?:(?P<both>both)|each|every(?: ?one| dish| item)|(?:them|these|those) all|"
    r"all (?:of )?(?:the )?(?:them|these|those|three|four|five|dishes|items))"
    r"(?: of)?(?: (?:them|these|those|(?:the )?(?:dish(?:es)?|items?)|one))?\b"
)
_MOST = {  # "the cheapest one", and "which one is cheaper"
    "price": (
        (r"most (?:expensive|costly)|priciest|costliest|dearest", r"more (?:expensive|costly)"),
        (r"cheapest|least \w+ive", r"cheaper|less expensive"),
    ),
    "spice_level": (
        (r"spiciest|hottest|most spicy", r"spicier|hotter|more spicy"),
        (r"mildest|least spicy", r"milder|less spicy"),
    ),
    "rating": (
        (r"(?:best|highest|top) rat(?:ed|ing)", r"rated (?:higher|better)|better rated"),
        (r"(?:worst|lowest) rat(?:ed|ing)", r"rated (?:lower|worse)|worse rated"),
    ),
    "eta_minutes": ((r"slowest", r"slower"), (r"fastest|quickest|soonest", r"faster|quicker")),
}
_BY_NUMBER = re.compile(  # "I'll take 1 and 3"
    r"\b(?:(?:options?|numbers?|items?|dish(?:es)?|no) )?(?P<all>[1-6](?:(?: and| aur)+ [1-6])+)$"
)
_BETWEEN_NUMBERS = re.compile(r"(?<=\b[1-6]) ?[,&+] ?(?:and )?(?=[1-6]\b)")


_SEVERAL = re.compile(r"#(?:(?: (?:and|aur|nor|plus|also|,|&|\+))* #)+")
_EITHER = re.compile(r"#(?: or #)+")
_NO_BUT = re.compile(r"^\W*(?:no|nahi|nope)\s*[,.!;:]+\s*", re.IGNORECASE)  # "no, the paneer"
_TIMES = re.compile(r"\b(?:x(\d{1,2})|(\d{1,2})x)\b", re.IGNORECASE)  # "dal x3"
_ENDS_WITH_A_NUMBER = re.compile(rf"\b(?:\d+|{'|'.join(NUMBERS)}) $", re.IGNORECASE)
_NOT = {"dont", "not", "no", "without", "neither", "never", "didnt", "wont"}


_IN_ORDER = ("first", "second", "third", "fourth", "fifth", "sixth")


class _Mention(NamedTuple):
    start: int  # of these words in the message
    stop: int
    lines: list[dict]
    is_definite: bool
    all_of_them: bool = False  # "both upmas", and not one of them


class Meant(NamedTuple):
    sentence: str  # the message, with # in place of the dishes
    lines: list[dict]
    is_definite: bool  # "the paneer" or "kadai paneer", and not any paneer
    unclear: list[str]  # the message for each dish that "the paneer" can mean, if it's several
    by_place: bool = False  # "the second one"


def readings(said: str, lines: list[dict]) -> Iterator[Meant]:
    """The most likely one first. "Make the dal large" is about a size, but "remove the large
    dal" is not, and "make the dal one" is a number, but "remove the dal one" is not."""
    if not lines:
        return
    said = _BETWEEN_NUMBERS.sub(" and ", _TIMES.sub(r"\1\2", _NO_BUT.sub("", said)))
    if found := _by_place(phrases.clean(said), lines):
        yield found
    seen = set()
    for sizes in (True, False):
        for one in (True, False):
            if (found := _by_name(said, lines, sizes, one)) and found.sentence not in seen:
                seen.add(found.sentence)
                yield found


def _by_place(text: str, lines: list[dict]) -> Meant | None:
    def of(meant: list[dict], found: re.Match) -> Meant:
        return Meant(f"{text[: found.start()]}#{text[found.end() :]}", meant, True, [], True)

    if (found := _ALL.search(text)) and len(lines) > 1:
        return of(lines, found) if len(lines) == 2 or not found["both"] else None
    for fact, extremes in _MOST.items():
        facts = [line.get(fact, line.get(f"unit_{fact}")) for line in lines]
        for (the_most, more), most in zip(extremes, (max, min), strict=True):
            the_one = rf"(?:the |my )?(?:{the_most})(?: (?:one|dish|item))?"
            if found := re.search(rf"\b(?:{the_one}|(?<=which one is )(?:{more}))\b", text):
                known = None not in facts and facts.count(most(facts)) == 1
                return of([lines[facts.index(most(facts))]], found) if known else None
    if found := _FIRST_OR_LAST.search(text):
        many = {"two": 2, "three": 3}.get(found["many"]) or int(found["many"])
        there = lines[:many] if found["end"] == "first" else lines[-many:]
        return of(there, found) if len(lines) >= many else None
    if found := _BY_NUMBER.search(text):
        places, sentence = [*map(int, re.findall(r"\d", found["all"]))], f"{text[: found.start()]}#"
    else:
        place, sentence = phrases.which_one(text, it="#")
        places = [place]
        while len(places) < len(lines):  # "the first and the last one"
            place, longer = phrases.which_one(sentence, it="#")
            joined = _SEVERAL.sub("#", longer)
            if not place or joined.count("#") > 1:
                break
            places, sentence = [place, *places], joined
    if not places[0] or max(places) > len(lines):
        return None
    there = {lines[place - 1 if place > 0 else -1]["dish_id"]: None for place in places}
    return Meant(sentence, [x for x in lines if x["dish_id"] in there], True, [], True)


def _by_name(said: str, lines: list[dict], sizes: bool, one: bool) -> Meant | None:
    names = [set(tokens(line["name"])) for line in lines]
    if not sizes:
        names = [name - phrases.SIZES.keys() for name in names]
    found = [(m[0], m.start(), m.end()) for m in _WORD.finditer(said)]
    words = [re.sub(r"['’]", "", word.lower()) for word, _, _ in found]
    marks = [_named_in(word, names) for word in words]
    for i, word in enumerate(words):
        if _as_in(word, names) in phrases.SIZES and _is_of_another(i, words, marks):
            marks[i] = set()

    parts: list[str] = []
    meant: list[_Mention] = []
    i = 0
    while i < len(words):
        there, end = marks[i], i + 1
        while there and end < len(words) and there & marks[end]:
            there, end = there & marks[end], end + 1
        run = {_as_in(word, names) for word in words[i:end]} if there else set()
        followed = one and end < len(words) and words[end] in _ONE | _ONES
        if not there or (not followed and all(map(_is_a_rule, run))):
            parts.append(words[i])
            i += 1
            continue
        before = _words_before(parts)
        start = found[i - len(before)][1]
        del parts[len(parts) - len(before) :]
        every = not _EACH_OF.isdisjoint(before) or (followed and words[end] in _ONES)
        fits = sorted(there if every else {n for n in there if names[n] == run} or there)
        whole = any({*tokens(base_name(lines[n]["name"]))} <= run for n in fits)
        end += followed
        is_definite = bool(before) or whole or followed
        meant.append(
            _Mention(start, found[end - 1][2], [lines[n] for n in fits], is_definite, every)
        )
        parts.append("#")
        i = end
    if not meant:
        return None

    unclear = [x for x in meant if len(x.lines) > 1 and not x.all_of_them][:1]
    sentence = " ".join(parts)
    if not _NOT & {*parts}:  # "I don't want the dal or the rice" is about both
        choice = _EITHER.search(sentence)
        if choice and not unclear:
            first = sentence[: choice.start()].count("#")
            these = meant[first : first + choice[0].count("#")]
            unclear = [_Mention(these[0].start, these[-1].stop, [x.lines[0] for x in these], True)]
    sentence = _SEVERAL.sub("#", sentence.replace("# or #", "# and #"))
    return Meant(
        " ".join(word for word in sentence.split() if word not in {",", "&", "+"}),
        list({line["dish_id"]: line for mention in meant for line in mention.lines}.values()),
        all(mention.is_definite for mention in meant),
        [_with_one(said, mention, line, lines) for mention in unclear for line in mention.lines],
    )


def _is_of_another(size: int, words: list[str], marks: list[set[int]]) -> bool:
    """ "Remove the large upma" or "the upma, large", where only the vada is large. The upma that
    they mean is not there, and nobody named the vada."""
    after = marks[size + 1] if size + 1 < len(words) else set()
    comma = size > 0 and words[size - 1] == ","
    before = marks[size - 1 - comma] if size > comma else set()
    return not marks[size] & (after or before or marks[size])


def _words_before(parts: list[str]) -> list[str]:
    """ "The" in "remove the dal", and "all of the" in "remove all of the large ones"."""
    start = len(parts)
    while start and parts[start - 1] in _THE | _EACH_OF | {"of"}:
        start -= 1
    if {*parts[start:]} <= {"of"}:  # "two of dal"
        return []
    while parts[start] == "of":
        start += 1
    return parts[start:]


def _with_one(said: str, mention: _Mention, line: dict, lines: list[dict]) -> str:
    """The message as if they had named this dish. Two of them can have the same name."""
    name, place = line["name"], lines.index(line)
    before = said[: mention.start]
    if sum(other["name"] == name for other in lines) > 1:
        name = f"the {_IN_ORDER[place]} one" if place < len(_IN_ORDER) else "the last one"
        if _ENDS_WITH_A_NUMBER.search(before):  # "two of the second one"
            name = f"of {name}"
    return f"{before}{name}{said[mention.stop :]}"


def _named_in(word: str, names: list[set[str]]) -> set[int]:
    """The dishes that have this word in their name. "Makhni" is close enough."""
    usual = _as_in(word, names)
    return {n for n, name in enumerate(names) if answers_to(name, usual)}


def _as_in(word: str, names: list[set[str]]) -> str:
    usual, known = usual_spelling(word), set().union(*names)
    if word in phrases.words() or answers_to(known, usual) or len(usual) < 5:
        return "" if word in phrases.words() and usual not in known else usual
    return next(iter(get_close_matches(usual, known, n=1, cutoff=0.83)), usual)


def _is_a_rule(word: str) -> bool:
    """ "Remove the egg" is about all dishes with egg, for someone who may not be able to eat it."""
    return bool(diet.allergens_named(word)) or word in JAIN_AVOIDS or word == "veg"
