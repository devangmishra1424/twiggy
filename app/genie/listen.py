"""Hears a yes and a no, and what kind of message it is.

Whether someone said yes to an order is the decision that matters most, so no model makes it. The
words have to match the whole message: "yes, but make it two" is a change to the order and no yes.
Hindi gets here in Latin letters, see app/core/hindi.py.
"""

import re

from app.genie.phrases import clean, which_one

_YES = (
    r"y|ye+s+|ye+a+h*|ye+p+|yu+p+|sure|ok+|ok+a+y+|k|confirm(?:ed)?|proceed|absolutely|definitely|"
    r"certainly|correct|done|fine|perfect|ha+n*(?:ji)?|ji|jee|bilkul|pakka|chalega|th(?:ee|i)k"
)
_YES_PHRASES = (
    r"go ahead(?: and (?:order|place|book|confirm)(?: (?:it|this|the order|my order))?)?|"
    r"go for it|do it|please do|lets do it|lets go|of course|sounds good|looks good|"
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
    "share": rf"share (?:{_THAT}|the cart|my cart)|make (?:one|it|a link)",
}
_NO_TO = {
    "add": r"keep my cart",  # and "no, something else" is a command
    "take_out": rf"keep {_THAT}",
    "cancel": rf"keep (?:{_THAT}|the order|my order)",
    "share": r"(?:just|only) me",
}
# Words that change nothing around a yes or a no.
_POLITE = r"please|pls|plz|it|this|the|my|order|now|actually|genie|bhai|yaar|sir|maam|hai"


def says_yes(text: str, to: str = "order") -> bool:
    """A clear yes and nothing else. "Ok?" is a question, and "ok thanks" could mean anything."""
    text, laughter = clean(text) if "?" not in text else "", r"(?:ha ?){2,}"
    phrases = f"{_YES_TO[to]}|{_YES_PHRASES}" if to in _YES_TO else _YES_PHRASES
    without_thanks = re.sub(rf"(?<!\S)(?:{_THANKS})(?!\S)", "", text)
    words = _YES if without_thanks == text else _CLEAR_YES
    return not re.fullmatch(laughter, text) and _only(without_thanks, words, phrases)


def says_no(text: str, to: str = "order") -> bool:
    phrases = f"{_NO_TO[to]}|{_NO_PHRASES}" if to in _NO_TO else _NO_PHRASES
    return "?" not in text and _only(clean(text), _NO, phrases)


# Not as clear as "cancel my order", but a model may cancel after this, and code may ask.
MAY_CANCEL = re.compile(r"\bcancel|\b(?:stop|don'?t want|nahi chahiye|mat bhej|band karo|rok do)\b")


# "Also a raita" adds to the cart. "A raita" may replace what Genie only proposed.
ALSO = re.compile(
    r"^\W*(?:and|also|plus|add|aur)\b|\b(?:also|too|as well|along with|with (?:it|that)|bhi)\b"
)


# "Make it jain", and not "make me a dosa".
CHANGES_IT = re.compile(
    r"^\W*(?:(?:(?:can|could|would) (?:you|we|i)|please|pls|plz|now|ok|okay|and|but|actually|wait|"
    r"oh|genie),? )*"
    r"(?:make|change|swap|replace|exchange|switch|turn) (?:it|that|this|them|the|my)\b"
)


_ABOUT_IT = re.compile(
    r"^(?:is|are|was|were|does|do|did|how|what|whats|when|why|any|contains?|kya|kitna|kitne)\b.*"
    r"\b(?:it|this|that|these|those|they|them|contains?|is ?me(?:in)?)\b"
    r"|\bis ?me(?:in)? .*\bhai kya\b"
)


# "What's good in this weather?" and "when it is hot outside" are not about a dish.
_AROUND_THEM = re.compile(
    r"\b(?:this|that|such) (?:\w+ )?(?:weather|rain|climate|hour|time|morning|afternoon|evening|"
    r"night|season)\b|\b(?:in|for) this (?:heat|cold)\b|"
    r"\bit is (?:\w+ )?(?:raining|(?:hot|cold|humid|sunny) (?:outside|today|here|out))\b"
)


LAST_ORDER = re.compile(r"\b(?:my |the |our )?(?:last|previous|latest) order\b", re.IGNORECASE)


def asks_about_it(text: str) -> bool:
    """ "Is it spicy?" is about the dish in the cart, and no wish for spicy food. "Is the second
    one spicy?" and "was my last order spicy?" are no wishes either."""
    text = clean(which_one(LAST_ORDER.sub("it", text))[1])
    return _ABOUT_IT.search(_AROUND_THEM.sub("", text)) is not None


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
    said = re.search(rf"{_I_AM}(non )?({'|'.join(_DIETS)})\b", clean(text))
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
        said = clean(part) if "?" not in part else ""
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
        said = clean(part).replace("non veg", "nonveg") if "?" not in part else ""
        for pattern in _FINE_AGAIN:
            if m := re.fullmatch(rf"{_BEFORE_FINE}{pattern}{_AFTER_FINE}", said):
                foods.append(m["food"])
                break
    return foods
