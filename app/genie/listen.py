"""Reads the messages that have only one meaning: yes, no, "make it two", "where is my order".

They need no model. That makes the most common replies instant, and it keeps the decision that
matters most, whether someone said yes to an order, out of a model's hands.

A pattern always has to match the whole message. "Yes, but make it two" is a change to the order and
no yes. Hindi gets here in Latin letters, see app/core/hindi.py.
"""

import re
from typing import NamedTuple

from app.core.wishes import NUMBERS, tokens

_YES = (
    r"y|ye+s+|ye+a+h*|ye+p+|yu+p+|sure|ok+|ok+a+y+|k|confirm(?:ed)?|proceed|absolutely|definitely|"
    r"certainly|correct|done|fine|perfect|ha+n*(?:ji)?|ji|jee|bilkul|pakka|chalega|th(?:ee|i)k"
)
_YES_PHRASES = (
    r"go ahead|go for it|do it|please do|lets do it|lets go|of course|sounds good|looks good|"
    r"(?:thats|its|(?:it|that) is|all) (?:right|fine|correct|perfect|ok(?:ay)?)|that works|"
    r"i(?: a)?m sure|i confirm|"
    r"(?:place|book|confirm|order) (?:it|this|the order|my order|this order)|"
    r"(?:order |book |confirm |place )?(?:kar do|kardo|kar de|kar dijiye|karo)|"
    r"(?:mangwa|manga|bhej|bhijwa) do|mangwao|mangao|th(?:ee|i)k hai"
)
# Together with a clear yes these change nothing. "Ok thanks" and "great" could mean anything.
_THANKS = r"(?:thanks|thank you)(?: so much| a lot)?|great|cool|nice|awesome"
_CLEAR_YES = r"y|ye+s+|ye+a+h*|ye+p+|yu+p+|sure|ha+n*(?:ji)?"
_NO = r"n|no+|no+pe|na+h*|nahi+n?|nai|cancel|stop|wait|dont|never|later|skip|ruko|mat"
_NO_PHRASES = (
    r"not (?:now|yet|today)|no thank(?:s| you)|never ?mind|leave it|forget it|hold on|"
    r"do not(?: (?:place|order|do))?|dont (?:place|order|do)|(?:abhi )?nahi(?: karo| chahiye)?|"
    r"mat karo|rehne do"
)
# What else means yes or no to one kind of question. "Add it" is no yes to an order.
_THAT = r"(?:that one|this one|it|that|this|them|those)"
_YES_TO = {
    "add": rf"add {_THAT}|(?:ill|i will) (?:take|have) {_THAT}|switch|empty (?:it|the cart)",
    "take_out": rf"take {_THAT} out|take out {_THAT}|remove {_THAT}|leave {_THAT} out",
    "over_limit": r"show (?:me )?(?:it|the order)(?: anyway)?",
    "cancel": rf"cancel(?: (?:{_THAT}|the order|my order))?",
}
_NO_TO = {
    "add": r"keep my cart",  # and "no, something else" is a command
    "take_out": rf"keep {_THAT}",
    "cancel": rf"keep (?:{_THAT}|the order|my order)",
}
# Words that change nothing around a yes or a no.
_POLITE = r"please|pls|plz|it|this|the|my|order|now|genie|bhai|yaar|sir|maam|hai"


def says_yes(text: str, to: str = "order") -> bool:
    """A clear yes and nothing else. "Ok?" is a question, and "ok thanks" could mean anything."""
    text, laughter = _clean(text) if "?" not in text else "", r"(?:ha ?){2,}"
    phrases = f"{_YES_TO[to]}|{_YES_PHRASES}" if to in _YES_TO else _YES_PHRASES
    without_thanks = re.sub(rf"(?<!\S)(?:{_THANKS})(?!\S)", "", text)
    words = _YES if without_thanks == text else _CLEAR_YES
    return not re.fullmatch(laughter, text) and _only(without_thanks, words, phrases)


def says_no(text: str, to: str = "order") -> bool:
    phrases = f"{_NO_TO[to]}|{_NO_PHRASES}" if to in _NO_TO else _NO_PHRASES
    return "?" not in text and _only(_clean(text), _NO, phrases)


# Not as clear as "cancel my order", but a model may cancel after this, and code may ask.
MAY_CANCEL = re.compile(r"\bcancel|\b(?:stop|don'?t want|nahi chahiye|mat bhej|band karo|rok do)\b")


# "Also a raita" adds to the cart. "A raita" may replace what Genie only proposed.
ALSO = re.compile(
    r"^\W*(?:and|also|plus|add|aur)\b|\b(?:also|too|as well|along with|with (?:it|that)|bhi)\b"
)


_ABOUT_IT = re.compile(
    r"^(?:is|are|was|were|does|do|did|how|what|whats|when|why|any|contains?|kya|kitna|kitne)\b.*"
    r"\b(?:it|this|that|these|those|they|them|contains?|is ?me(?:in)?)\b"
    r"|\bis ?me(?:in)? .*\bhai kya\b"
)


LAST_ORDER = re.compile(r"\b(?:my |the |our )?(?:last|previous|latest) order\b", re.IGNORECASE)


def asks_about_it(text: str) -> bool:
    """ "Is it spicy?" is about the dish in the cart, and no wish for spicy food. "Is the second
    one spicy?" and "was my last order spicy?" are no wishes either."""
    return _ABOUT_IT.search(_clean(which_one(LAST_ORDER.sub("it", text))[1])) is not None


JUST_LOOKING = re.compile(
    r"\b(?:show|list|options?|what|which|suggest\w*|recommend|ideas|(?:any|an) idea|browse|"
    r"dikhao|batao|kya)\b"
)
_WANTS_IT = re.compile(r"\b(?:order|get|add|give|need|chahiye|mangwa\w*|manga\w*)\b")


def only_looks(text: str) -> bool:
    """ "Show me some desserts", as opposed to "get me a dessert"."""
    text = text.lower()
    return JUST_LOOKING.search(text) is not None and not _WANTS_IT.search(text)


def _only(text: str, words: str, phrases: str) -> bool:
    marked = re.sub(rf"(?<!\S)(?:{phrases})(?!\S)", "+", text)
    marked = re.sub(rf"(?<!\S)(?:{words})(?!\S)", "+", marked)
    left = re.sub(rf"(?<!\S)(?:{_POLITE})(?!\S)", "", marked).split()
    return bool(left) and set(left) == {"+"}


def _clean(text: str) -> str:
    """Lowercase words with single spaces. A thumbs up becomes "yes"."""
    text = re.sub(r"[👍👌✅]", " yes ", re.sub(r"[👎❌]", " no ", text.lower()))
    text = re.sub(r"['’]", "", text)
    text = re.sub(r"[^\w\s₹]|_", " ", text)
    return " ".join(text.split())


# --- Simple commands ---

_PLACES = {
    **{"first": 1, "1st": 1, "pehla": 1, "second": 2, "2nd": 2, "dusra": 2, "doosra": 2},
    **{"third": 3, "3rd": 3, "teesra": 3, "fourth": 4, "4th": 4, "fifth": 5, "5th": 5},
    **{"sixth": 6, "6th": 6, "last": -1},
}
_NUMBER = rf"(?:a )?(?P<number>\d{{1,3}}|{'|'.join(NUMBERS)})(?: of)?"
_UP_TO_SIX = {word: n for word, n in NUMBERS.items() if n <= 6} | {str(n): n for n in range(1, 7)}
_PLACE = (  # "no one" is not number one
    rf"(?P<place>{'|'.join(_PLACES)}|no (?P<digit>[1-6])|"
    rf"(?:number |option )(?P<word>{'|'.join(_UP_TO_SIX)}))"
)
_UNIT = r"(?: (?:plates?|portions?|pieces?|servings?))?"
_IT = r"(?:it|that|this|them|the quantity|quantity)"
_ORDER = r"(?:my |the |this |that |mera |last )*(?:order|food|khana)"

_SOME = r"(?:(?:something|some other dish|one|an?|the) )?(?:(?:a )?(?:bit|little|lot|way|much) )*"
_COMPARED = (
    r"(?:less spicy|milder|not (?:so|as|that|too) spicy|spicier|more spicy|hotter|cheaper|"
    r"less expensive|too (?:spicy|hot|expensive|costly|pricey))"
)
_ONE = r"(?: (?:one|dish|option|version|thing|food))?"

_GET = r"(?:order|get|give|send|repeat|re ?order|have|i want|i will have|ill have)(?: me)?"
_THING = r"(?: (?:thing|order|food|meal|dish|dishes))?"

_COMMANDS = {
    "quantity": [
        rf"(?:make|change|set|keep) {_IT}(?: to)? {_NUMBER}{_UNIT}",
        rf"{_NUMBER}{_UNIT} (?:kar (?:do|dena|dijiye)|kardo)",
        rf"(?:i want |i need |give me |get )?{_NUMBER}{_UNIT} of (?:it|that|them|these|those)",
    ],
    "one_more": [r"(?:add )?(?:one more|another(?: one)?|1 more)", r"ek aur(?: do| chahiye)?"],
    "pick": [
        r"(?:also )?(?:(?:add|order|get(?: me)?|give me|i want|i will take|ill take|ill have|"
        rf"lets go with|go with|take) )?(?:the )?{_PLACE}(?: (?:one|option|dish|wala|waala))?"
        r"(?: to (?:the |my )?cart)?(?: (?:too|also|as well|bhi))?"
    ],
    "swap": [
        rf"(?:swap|replace|change|exchange|switch)(?: out)? (?:the |my )?[a-z ]+? "
        rf"(?:for|with|to|by) {_SOME}{_COMPARED}{_ONE}",
        r"(?:(?:make|get|give|find|show|choose|pick|suggest|want|need|prefer|i want|i need|id like|"
        rf"id prefer|i prefer)(?: me)?(?: {_IT})? )?{_SOME}{_COMPARED}{_ONE}",
        rf"(?:{_IT}|its|thats|the food|food)(?: is| was| looks| sounds| seems)? {_SOME}{_COMPARED}"
        r"(?: for (?:me|us))?",
    ],
    "others": [
        r"(?:(?:show|give|find|get|suggest)(?: me)? |i want |id like )?"
        r"(?:something|anything) (?:else|different)",
        r"(?:(?:show|give|suggest)(?: me)? |see )?(?:some |any |the )?(?:other|more|different) "
        r"(?:options?|choices|ones|dishes|suggestions|ideas)",
        r"what else(?: (?:do you have|have you got|is there|can i (?:get|have|order)))?",
        r"show (?:me )?more|(?:kuch )?aur (?:dikhao|batao|options?)|kuch (?:aur|alag)",
        r"none of (?:these|them|those)|not (?:these|those)|neither(?: of them)?",
    ],
    "again": [
        rf"(?:{_GET} )?(?:the )?same{_THING}(?: again| as (?:before|last time|yesterday|always))",
        rf"{_GET}(?: (?:it|that|this|the same))? again|re ?order(?: it| this| that)?",
        rf"{_GET} (?:my |the )?(?:last |previous )order(?: again)?",
        r"(?:my |the )?(?:last|previous) order again|(?:repeat|re ?order) (?:my |the )?order",
        r"(?:wahi|wohi|same)(?: order)? (?:phir se|dobara)(?: (?:kar|bhej|mangwa) do)?",
    ],
    "track": [
        rf"(?:where is|wheres|track|show|check) {_ORDER}(?: status)?",
        rf"{_ORDER} (?:status|kahan hai|kaha hai|kidhar hai|kab (?:aayega|ayega|tak aayega))",
        rf"(?:status of|kahan hai|kaha hai|kab aayega) {_ORDER}|track it",
        r"what (?:was|is|did i have)(?: in)? (?:my |the )?(?:last|previous) order",
        r"what did i (?:order|get|have|eat)(?: last(?: time)?| before| yesterday)?",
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
        r"(?:remove|delete|drop|cancel|take out|hata do|hatao) (?:the |my )?(?P<words>[a-z ]+?)"
        r"(?: from (?:the |my )?cart)?",
        r"(?P<words>[a-z ]+?) (?:hata do|hatao|nikal do|remove kar do|remove karo)",
    ],
    "thanks": [
        r"(?:ok |great |cool |nice )?(?:thanks|thank you|thankyou|thx|ty|shukriya|dhanyavaad)"
        r"(?: a lot| so much| very much| genie)?",
        r"great|cool|nice|awesome|good|bye|goodbye|good night",
    ],
}
# "The last one" and "option 2", but not "my last order".
_WHICH_ONE = re.compile(
    rf"\b(?:the )?{_PLACE}\b"
    r"(?(digit)|(?(word)|(?: (?:one|option|dish|meal|card|wala|waala)\b|(?=\W*$))))",
    re.IGNORECASE,
)
_BEFORE = (
    r"(?:(?:hey|hi|ok|okay|so|now|please|pls|plz|genie|can you|could you|bhai|yaar|actually|"
    r"yes|yeah|haan|no|nahi|but|and|oh|wait|sorry|lekin) )*"
)
_AFTER = r"(?: (?:please|pls|plz|now|genie|bhai|yaar|instead|then|for me))*"


class Command(NamedTuple):
    kind: str
    number: int = 0
    words: str = ""


def read_command(text: str, *, choosing: bool = False) -> Command | None:
    """`choosing` is for a reply to "Which one?", where a bare "2" means the second one."""
    text = _clean(text)
    if choosing and text in _UP_TO_SIX:
        return Command("pick", number=_UP_TO_SIX[text])
    for kind, patterns in _COMMANDS.items():
        for pattern in patterns:
            if m := re.fullmatch(rf"{_BEFORE}(?:{pattern}){_AFTER}", text):
                found = m.groupdict()
                if found.get("place"):
                    number = _place(found)
                else:
                    said = found.get("number") or "0"
                    number = NUMBERS.get(said) or int(said)
                return Command(kind, number, found.get("words") or "")
    return None


def which_one(text: str) -> tuple[int, str]:
    """2 for "is there egg in the second one?", and the question without it. 0 if it's about all
    of them, and -1 for the last."""
    found = _WHICH_ONE.search(text)
    if not found:
        return 0, text
    return _place(found.groupdict()), f"{text[: found.start()]}it{text[found.end() :]}"


def _place(found: dict[str, str | None]) -> int:
    counted = found["digit"] or found["word"]
    return _UP_TO_SIX[counted.lower()] if counted else _PLACES[(found["place"] or "").lower()]


_CHOOSING = (
    r"\b(?:the|that|this|one|with|from|it|its|is|i|id|ill|like|want|take|have|get|give|add|me|just|"
    r"only|mean|meant|please|pls|plz|genie|to|my|cart|order|wala|waala|wali|waali|chahiye)\b"
)


def chosen(text: str, options: list[str]) -> str | None:
    """The one option that "the egg one" or "the second one" means. None if that isn't clear."""
    command = read_command(text, choosing=True)
    if command and command.kind == "pick" and options and command.number <= len(options):
        return options[command.number - 1 if command.number > 0 else -1]
    words = words_of_choice(text)
    fitting = [name for name in dict.fromkeys(options) if words and words <= set(tokens(name))]
    return fitting[0] if len(fitting) == 1 else None


def words_of_choice(text: str) -> set[str]:
    """What "I'll take the one with paneer" says about it. Nothing for a question."""
    return set(tokens(re.sub(_CHOOSING, " ", _clean(text)))) if "?" not in text else set()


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


_FINE = r"(?:fine|ok|okay|allowed|alright|no problem)"
_FOOD = r"(?P<food>\w+(?: nuts?)?)"
_FINE_AGAIN = (
    rf"{_FOOD} (?:is|are) (?:also |totally )?{_FINE}",
    rf"(?:(?:i ?a?m|we ?a?re) )?(?:also )?(?:{_FINE}|not allergic) (?:with|to) (?:any )?{_FOOD}",
    rf"(?:(?:i|we) have )?no (?:problem|issue|trouble)s? with {_FOOD}",
    rf"(?:i|we) can (?:also )?(?:eat|have) {_FOOD}",
)
_BEFORE_FINE = r"(?:(?:actually|oh|well|no|ok|okay|yes|also|now|then|sorry|hey|genie) )*"
_AFTER_FINE = (
    r"(?: (?:now|again|too|also|today|then|after all|(?:for|with|by) (?:me|us)|actually))*"
)


_WANT = (
    r"(?:(?:i|we) )?(?:do |really |would |will |still |can )*"
    r"(?:want|need|like|love|prefer|eat|have|take|keep|add|include|with|yes)"
    r"(?: to (?:eat|have))?(?: some| the| an?)?"
)


def wanted(text: str, foods: list[str]) -> list[str]:
    """What they clearly want after "Do you want egg, or should I leave it out?".

    Like a yes and like `taken_back`, a part of the message has to match as a whole. "I want it"
    does. "I want it out" and "hmm, not sure" don't.
    """
    found = set(taken_back(text))
    for part in re.split(r"[.,;!\n]|\b(?:and|but|aur)\b", text.lower()):
        said = _clean(part) if "?" not in part else ""
        for pattern in (rf"{_WANT} {_FOOD}", rf"{_FOOD} (?:please|pls|plz|chahiye)"):
            if m := re.fullmatch(rf"{_BEFORE_FINE}{pattern}{_AFTER_FINE}(?: please)?", said):
                found.add(m["food"])
    if found & {"it", "that", "them", "those", "both"}:
        return foods
    return [food for food in foods if food.lower() in found]


def taken_back(text: str) -> list[str]:
    """The foods in "peanuts are fine", "no problem with soy" or "non-veg is ok now".

    This can lift an allergy, so like a yes it has to be clear. A part of the message has to match
    as a whole, which "I don't think peanuts are ok" and "are peanuts ok?" don't.
    """
    foods = []
    for part in re.split(r"(?<=[.,;!?\n])|\b(?:and|but|aur)\b", text.lower()):
        said = _clean(part).replace("non veg", "nonveg") if "?" not in part else ""
        for pattern in _FINE_AGAIN:
            if m := re.fullmatch(rf"{_BEFORE_FINE}{pattern}{_AFTER_FINE}", said):
                foods.append(m["food"])
                break
    return foods
