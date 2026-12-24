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
from app.core.wishes import JAIN_AVOIDS, tokens, usual_spelling
from app.genie import phrases

_WORD = re.compile(r"[\w₹]+(?:['’]\w+)*|[,&+]")
_THE = {"the", "my", "that", "this", "those", "these", "your", "our"}
_ONE = {"one", "dish", "item", "wala", "waala", "wali", "waali"}
_FIRST_OR_LAST = re.compile(
    r"\b(?:the |my )?(?P<end>first|last) (?P<many>two|three|[23])(?: (?:one|dishe|item)s)?\b"
)
_ALL = re.compile(
    r"\b(?:(?P<both>both)|each|every(?: ?one| dish| item)|"
    r"all (?:of )?(?:the )?(?:them|these|those|three|four|five|dishes|items))"
    r"(?: of)?(?: (?:them|these|those|(?:the )?(?:dish(?:es)?|items?)|one))?\b"
)
_MOST = {
    "price": (
        r"(?:most (?:expensive|costly)|priciest|costliest)",
        r"(?:cheapest|least \w+ive)",
    ),
    "spice_level": (r"(?:spiciest|hottest|most spicy)", r"(?:mildest|least spicy)"),
}


_SEVERAL = re.compile(r"#(?:(?: (?:and|aur|nor|plus|also|,|&|\+))* #)+")
_EITHER = re.compile(r"#(?: or #)+")
_NO_BUT = re.compile(r"^\W*(?:no|nahi|nope)\s*[,.!;:]+\s*", re.IGNORECASE)  # "no, the paneer"
_NOT = {"dont", "not", "no", "without", "neither", "never", "didnt", "wont"}


_IN_ORDER = ("first", "second", "third", "fourth", "fifth", "sixth")


class _Mention(NamedTuple):
    start: int  # of these words in the message
    stop: int
    lines: list[dict]
    is_definite: bool


class Meant(NamedTuple):
    sentence: str  # the message, with # in place of the dishes
    lines: list[dict]
    is_definite: bool  # "the paneer" or "kadai paneer", and not any paneer
    unclear: list[str]  # the message for each dish that "the paneer" can mean, if it's several


def readings(said: str, lines: list[dict], by_place: bool = True) -> Iterator[Meant]:
    """The most likely one first. "Make the dal large" is about a size, but "remove the large
    dal" is not, and "make the dal one" is a number, but "remove the dal one" is not."""
    if not lines:
        return
    said = _NO_BUT.sub("", said)
    if by_place and (found := _by_place(phrases.clean(said), lines)):
        yield found
    seen = set()
    for sizes in (True, False):
        for one in (True, False):
            if (found := _by_name(said, lines, sizes, one)) and found.sentence not in seen:
                seen.add(found.sentence)
                yield found


def _by_place(text: str, lines: list[dict]) -> Meant | None:
    def of(meant: list[dict], found: re.Match) -> Meant:
        return Meant(f"{text[: found.start()]}#{text[found.end() :]}", meant, True, [])

    if (found := _ALL.search(text)) and len(lines) > 1:
        return of(lines, found) if len(lines) == 2 or not found["both"] else None
    for fact, extremes in _MOST.items():
        for words, most in zip(extremes, (max, min), strict=True):
            if found := re.search(rf"\b(?:the |my ){words}(?: (?:one|dish|item))?\b", text):
                wanted = most(_fact(line, fact) for line in lines)
                there = [line for line in lines if _fact(line, fact) == wanted]
                return of(there, found) if len(there) == 1 else None
    if found := _FIRST_OR_LAST.search(text):
        many = {"two": 2, "three": 3}.get(found["many"]) or int(found["many"])
        there = lines[:many] if found["end"] == "first" else lines[-many:]
        return of(there, found) if len(lines) >= many else None
    place, sentence = phrases.which_one(text, it="#")
    if place and place <= len(lines):
        return Meant(sentence, [lines[place - 1 if place > 0 else -1]], True, [])
    return None


def _fact(line: dict, name: str) -> int:
    return line[name if name in line else f"unit_{name}"]


def _by_name(said: str, lines: list[dict], sizes: bool, one: bool) -> Meant | None:
    names = [set(tokens(line["name"])) for line in lines]
    if not sizes:
        names = [name - phrases.SIZES.keys() for name in names]
    found = [(m[0], m.start(), m.end()) for m in _WORD.finditer(said)]
    words = [re.sub(r"['’]", "", word.lower()) for word, _, _ in found]
    marks = [_named_in(word, names) for word in words]

    parts: list[str] = []
    meant: list[_Mention] = []
    i = 0
    while i < len(words):
        there, end = marks[i], i + 1
        while there and end < len(words) and there & marks[end]:
            there, end = there & marks[end], end + 1
        run = {_as_in(word, names) for word in words[i:end]} if there else set()
        followed = one and end < len(words) and words[end] in _ONE
        if not there or (not followed and all(map(_is_a_rule, run))):
            parts.append(words[i])
            i += 1
            continue
        has_the = bool(parts) and parts[-1] in _THE
        if has_the:
            parts.pop()
        fits = [lines[n] for n in sorted({n for n in there if names[n] == run} or there)]
        whole = any({*tokens(base_name(line["name"]))} <= run for line in fits)
        end += followed
        start = found[i - has_the][1]
        meant.append(_Mention(start, found[end - 1][2], fits, has_the or whole or followed))
        parts.append("#")
        i = end
    if not meant:
        return None

    unclear = [mention for mention in meant if len(mention.lines) > 1][:1]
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


def _with_one(said: str, mention: _Mention, line: dict, lines: list[dict]) -> str:
    """The message as if they had named this dish. Two of them can have the same name."""
    name, place = line["name"], lines.index(line)
    if sum(other["name"] == name for other in lines) > 1:
        name = f"the {_IN_ORDER[place]} one" if place < len(_IN_ORDER) else "the last one"
    return f"{said[: mention.start]}{name}{said[mention.stop :]}"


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
