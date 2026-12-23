"""Reads the messages that have only one meaning: yes, no, "make it two", "where is my order".

They need no model. That makes the most common replies instant, and it keeps the decision that
matters most, whether someone said yes to an order, out of a model's hands.

A pattern always has to match the whole message. "Yes, but make it two" is not a yes, so it goes
on to the model.
"""

import re
from typing import NamedTuple

from app.core.wishes import NUMBERS

_YES = (
    r"y|ye+s+|ye+a+h*|ye+p+|yu+p+|sure|ok+|ok+a+y+|k|confirm(?:ed)?|proceed|absolutely|definitely|"
    r"certainly|correct|done|fine|perfect|ha+n*(?:ji)?|ji|jee|bilkul|pakka|chalega|th(?:ee|i)k|"
    r"हाँ|हां|हा|जी"
)
_YES_PHRASES = (
    r"go ahead|go for it|do it|please do|lets do it|lets go|of course|sounds good|looks good|"
    r"(?:thats|its|(?:it|that) is|all) (?:right|fine|correct|perfect|ok(?:ay)?)|that works|"
    r"i(?: a)?m sure|i confirm|"
    r"(?:place|book|confirm|order) (?:it|this|the order|my order|this order)|"
    r"(?:order |book |confirm |place )?(?:kar do|kardo|kar de|kar dijiye|karo)|"
    r"(?:mangwa|manga|bhej|bhijwa) do|mangwao|mangao|th(?:ee|i)k hai|ठीक है|कर दो"
)
_NO = r"n|no+|no+pe|na+h*|nahi+n?|nai|cancel|stop|wait|dont|never|later|skip|ruko|नहीं|नही|मत|रुको"
_NO_PHRASES = (
    r"not (?:now|yet|today)|no thank(?:s| you)|never ?mind|leave it|forget it|hold on|"
    r"do not(?: (?:place|order|do))?|dont (?:place|order|do)|(?:abhi )?nahi(?: karo| chahiye)?|"
    r"mat karo|rehne do"
)
# Words that change nothing around a yes or a no.
_POLITE = r"please|pls|plz|it|this|the|my|order|now|genie|bhai|yaar|sir|maam|hai"


def says_yes(text: str) -> bool:
    """A clear yes and nothing else. "Ok?" is a question, and "ok thanks" could mean anything."""
    text, laughter = _clean(text) if "?" not in text else "", r"(?:ha ?){2,}"
    return not re.fullmatch(laughter, text) and _only(text, _YES, _YES_PHRASES)


def says_no(text: str) -> bool:
    return "?" not in text and _only(_clean(text), _NO, _NO_PHRASES)


# "Also a raita" adds to the cart. "A raita" may replace what Genie only proposed.
ALSO = re.compile(
    r"^\W*(?:and|also|plus|add|aur)\b|\b(?:also|too|as well|along with|with (?:it|that)|bhi)\b"
)


_ABOUT_IT = re.compile(
    r"^(?:is|are|does|do|how|what|whats|when|why|kya|kitna|kitne)\b.*"
    r"\b(?:it|this|that|these|those|they|them|contains?)\b"
)


def asks_about_it(text: str) -> bool:
    """ "Is it spicy?" is about the dish in the cart, and no wish for spicy food."""
    return _ABOUT_IT.search(_clean(text)) is not None


def _only(text: str, words: str, phrases: str) -> bool:
    marked = re.sub(rf"(?<!\S)(?:{phrases})(?!\S)", "+", text)
    marked = re.sub(rf"(?<!\S)(?:{words})(?!\S)", "+", marked)
    left = re.sub(rf"(?<!\S)(?:{_POLITE})(?!\S)", "", marked).split()
    return bool(left) and set(left) == {"+"}


def _clean(text: str) -> str:
    """Lowercase words with single spaces. A thumbs up becomes "yes"."""
    text = re.sub(r"[👍👌✅]", " yes ", re.sub(r"[👎❌]", " no ", text.lower()))
    text = re.sub(r"['’]", "", text)
    text = re.sub(r"[^\w\s₹\u0900-\u097f]|_", " ", text)  # keeps Hindi vowel signs
    return " ".join(text.split())


# --- Simple commands ---

_PLACES = {
    **{"first": 1, "1st": 1, "pehla": 1, "second": 2, "2nd": 2, "dusra": 2, "doosra": 2},
    **{"third": 3, "3rd": 3, "teesra": 3, "fourth": 4, "4th": 4, "fifth": 5, "5th": 5},
    **{"sixth": 6, "6th": 6, "last": -1},
}
_NUMBER = rf"(?:a )?(?P<number>\d{{1,3}}|{'|'.join(NUMBERS)})(?: of)?"
_PLACE = rf"(?P<place>{'|'.join(_PLACES)}|(?:number |option |no )(?P<digit>[1-6]))"
_UNIT = r"(?: (?:plates?|portions?|pieces?|servings?))?"
_IT = r"(?:it|that|this|them|the quantity|quantity)"
_ORDER = r"(?:my |the |this |that |mera |last )*(?:order|food|khana)"

_COMMANDS = {
    "quantity": [
        rf"(?:make|change|set|keep) {_IT}(?: to)? {_NUMBER}{_UNIT}",
        rf"{_NUMBER}{_UNIT} (?:kar (?:do|dena|dijiye)|kardo)",
        rf"(?:i want |i need |give me |get )?{_NUMBER}{_UNIT} of (?:it|that|them|these|those)",
    ],
    "one_more": [r"(?:add )?(?:one more|another(?: one)?|1 more)", r"ek aur(?: do| chahiye)?"],
    "pick": [
        r"(?:(?:add|order|get(?: me)?|give me|i want|i will take|ill take|ill have|lets go with|"
        rf"go with|take) )?(?:the )?{_PLACE}(?: (?:one|option|dish|wala|waala))?"
        r"(?: to (?:the |my )?cart)?"
    ],
    "track": [
        rf"(?:where is|wheres|track|show|check) {_ORDER}(?: status)?",
        rf"{_ORDER} (?:status|kahan hai|kaha hai|kidhar hai|kab (?:aayega|ayega|tak aayega))",
        rf"(?:status of|kahan hai|kaha hai|kab aayega) {_ORDER}|track it",
    ],
    "cancel": [
        rf"cancel (?:it|that|this|{_ORDER})",
        rf"{_ORDER} cancel(?: kar do| kardo| karo| kar dijiye)?",
    ],
    "cart": [r"(?:show |view |see |open |check )?(?:me )?(?:my |the )?cart", r"whats in my cart"],
    "checkout": [
        r"(?:go to )?check ?out",
        rf"(?:place|confirm|book) (?:it|this|{_ORDER})",
        r"order (?:it|this|now)",
        r"(?:thats|that is) (?:it|all)|nothing else|bas(?: itna hi)?",
    ],
    "empty": [
        r"(?:clear|empty|delete) (?:the |my )?cart",
        r"start (?:over|again|fresh)|remove (?:everything|all)|cart (?:khali|saaf) kar do",
    ],
    "remove": [
        r"(?:remove|delete|drop|take out|hata do|hatao) (?:the |my )?(?P<words>[a-z ]+?)"
        r"(?: from (?:the |my )?cart)?",
        r"(?P<words>[a-z ]+?) (?:hata do|hatao|nikal do|remove kar do|remove karo)",
    ],
    "thanks": [
        r"(?:ok |great |cool |nice )?(?:thanks|thank you|thankyou|thx|ty|shukriya|dhanyavaad)"
        r"(?: a lot| so much| very much| genie)?",
        r"great|cool|nice|awesome|good|bye|goodbye|good night",
    ],
}
_BEFORE = (
    r"(?:(?:hey|hi|ok|okay|so|now|please|pls|plz|genie|can you|could you|bhai|yaar|actually) )*"
)
_AFTER = r"(?: (?:please|pls|plz|now|genie|bhai|yaar|instead|then|for me))*"


class Command(NamedTuple):
    kind: str
    number: int = 0
    words: str = ""


def read_command(text: str) -> Command | None:
    text = _clean(text)
    for kind, patterns in _COMMANDS.items():
        for pattern in patterns:
            if m := re.fullmatch(rf"{_BEFORE}(?:{pattern}){_AFTER}", text):
                found = m.groupdict()
                if found.get("place"):
                    number = int(found["digit"] or _PLACES.get(found["place"], 0))
                else:
                    said = found.get("number") or "0"
                    number = NUMBERS.get(said) or int(said)
                return Command(kind, number, found.get("words") or "")
    return None


# --- Who someone is, as opposed to what they want right now ---

_I_AM = r"\b(?:i ?a?m|we ?a?re|main|mai|hum)(?: (?:a|an|pure|strict|strictly|also|both|all))* "
_DIETS = {
    "vegetarian": "veg", "veg": "veg", "veggie": "veg", "shakahari": "veg", "vegan": "veg",
    "jain": "jain", "eggetarian": "eggetarian", "eggitarian": "eggetarian",
}  # fmt: skip
YOU_CHOOSE = re.compile(
    r"\b(?:surprise me|you (?:choose|pick|decide)|your (?:choice|pick)|up to you|anything|whatever|"
    r"kuch bhi|tum (?:batao|chuno)|aap (?:batao|chuno))\b"
)


def diet_of_speaker(text: str) -> str | None:
    """ "I am vegetarian" holds for the whole chat. "A veg biryani" is only about that dish."""
    said = re.search(rf"{_I_AM}(non )?({'|'.join(_DIETS)})\b", _clean(text))
    return _DIETS[said[2]] if said and not said[1] else None


def taken_back(text: str) -> list[str]:
    """The foods in "peanuts are fine" or "non-veg is ok now"."""
    text = _clean(text).replace("non veg", "nonveg")
    pattern = r"\b(\w+(?: nuts?)?) (?:is|are) (?:also )?(?:fine|ok|okay|allowed|no problem)\b"
    return re.findall(pattern, text)
