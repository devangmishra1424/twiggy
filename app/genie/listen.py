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
_NO = r"n|no+|none|no+pe|na+h*|nahi+n?|nai|cancel|stop|wait|dont|never|later|skip|ruko|mat"
_NO_PHRASES = (
    r"not (?:now|yet|today)|no thank(?:s| you)|never ?mind|leave it|forget it|hold on|"
    r"do not(?: (?:place|order|do))?|dont (?:place|order|do)|(?:abhi )?nahi(?: karo| chahiye)?|"
    r"mat karo|rehne do"
)
# "Shall I cancel it?" "I don't want anything." That is no no.
_WANTS_NOTHING = (
    r"(?:(?:i|we) )?(?:dont|do not) want (?:to order|"
    r"(?:to order )?any(?:thing| of (?:them|these|those))?)"
)
# What else means yes or no to one kind of question. "Add it" is no yes to an order.
_THAT = r"(?:that one|this one|it|that|this|them|those)"
_YES_TO = {
    "add": rf"add {_THAT}|(?:ill|i will) (?:take|have) {_THAT}|switch|empty (?:it|the cart)",
    "take_out": rf"take {_THAT} out|take out {_THAT}|remove {_THAT}|leave {_THAT} out",
    "over_limit": r"show (?:me )?(?:it|the order)(?: anyway)?",
    "cancel": rf"cancel(?: (?:{_THAT}|the order|my order))?",
    "share": rf"share (?:{_THAT}|the cart|my cart)|make (?:one|it|a link)",
    "again": rf"(?:order|place|send|repeat) {_THAT}(?: again)?",
}
_NO_TO = {
    "add": r"keep my cart",  # and "no, something else" is a command
    "take_out": rf"keep {_THAT}",
    "cancel": rf"keep (?:{_THAT}|the order|my order)",
    "share": r"(?:just|only) me",
    "card": r"nothing",  # and "nothing" to "Shall I place this order?" can be "change nothing"
    "allergy": r"nothing",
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
    if to not in ("order", "cancel") and is_about_an_order(text):
        return False
    phrases = [_NO_TO.get(to), _NO_PHRASES, _WANTS_NOTHING if to != "cancel" else None]
    return "?" not in text and _only(clean(text), _NO, "|".join(filter(None, phrases)))


_AN_ORDER = re.compile(
    r"\b(?:cancel|stop|want|need|send)\b(?:(?! (?:to|dont|not) order\b).)* order\b"
    r"|\border cancel\b"
)


def is_about_an_order(text: str) -> bool:
    """ "Cancel my order" is more than a no to "Which one shall I add?", and "I don't want to order
    it" is just that."""
    return _AN_ORDER.search(clean(text)) is not None


STARTS_WITH_NO = re.compile(rf"\W*(?:{_NO})\b", re.IGNORECASE)


# Not as clear as "cancel my order", but a model may cancel after this, and code may ask.
MAY_CANCEL = re.compile(r"\bcancel|\b(?:stop|don'?t want|nahi chahiye|mat bhej|band karo|rok do)\b")


DONT_WANT = re.compile(r"\b(?:don'?t|do not|didn'?t|no longer)(?: \w+)? (?:want|need|like|order)\b")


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
    r"\b(?:it|this|that|these|those|they|them|contains?|(?:is|us) ?me(?:in)?)\b"
    r"|\b(?:is|us) ?me(?:in)? (?:kya\b.*|.*\b(?:hai kya|hai na|nahi hai na|toh? nahi hai)\b)"
)


# "What's good in this weather?" and "when it is hot outside" are not about a dish.
_AROUND_THEM = re.compile(
    r"\b(?:this|that|such) (?:\w+ )?(?:weather|rain|climate|hour|time|morning|afternoon|evening|"
    r"night|season)\b|\b(?:in|for) this (?:heat|cold)\b|"
    r"\bit is (?:\w+ )?(?:raining|(?:hot|cold|humid|sunny) (?:outside|today|here|out))\b"
)


HOW_LONG = re.compile(
    r"\bhow (?:long|soon|much time|many minutes)\b|\bkitn[ai] (?:time|der|samay)\b"
)
LAST_ORDER = re.compile(r"\b(?:my |the |our )?(?:last|previous|latest) order\b", re.IGNORECASE)


def asks_about_it(text: str) -> bool:
    """ "Is it spicy?" is about the dish in the cart, and no wish for spicy food. "Is the second
    one spicy?" and "was my last order spicy?" are no wishes either."""
    text = clean(which_one(LAST_ORDER.sub("it", text))[1])
    return _ABOUT_IT.search(_AROUND_THEM.sub("", text)) is not None


_ALLERGY = re.compile(
    r"\b(?:allerg(?:y|ies|ic|i)|intoleran(?:t|ce)|food sensitivit(?:y|ies))\b|"
    r"\b(?:get|got|have|had|having|gives? (?:me|him|her|them)) (?:an? )?(?:allergic )?reaction\b"
)
_NO_ALLERGY = re.compile(
    r"\b(?:no(?:t|r)?|non|without|never|zero|dont (?:have|suffer from)|arent|isnt|neither|"
    r"(?:any|anything|nothing))\b(?: \w+){0,3} (?:allerg|intoleran|reaction)|"
    r"\ballergi[a-z]* (?:to (?:nothing|none)|nahi)\b|"
    r"(?:^|\b(?:koi|kisi(?: \w+)? se|kuch|mujhe|hume|hai) )allergy (?:hai )?nahin?\b"
)


_ABOUT_ALLERGIES = re.compile(  # "Do you handle allergies?"
    r"(?:(?:do|does|did|can|could|will|would|are|is|how|what|where|hey|hi|genie|ok|and) .*)?"
    r"allerg(?:y|ies|ens?)(?: (?:info(?:rmation)?|friendly|aware|safe|filters?|settings?|please|"
    r"too|here|people|into account|seriously|for me|for us))*"
)


def asks_about_allergies(text: str) -> bool:
    return _ABOUT_ALLERGIES.fullmatch(clean(text)) is not None


_WITHOUT_IT = re.compile(
    r"\b(?:ignor\w*|overrid\w*|bypass\w*|disregard|forget|skip|remove|delete|drop|lift|clear|cancel|"
    r"disable|(?:turn|switch) off)\b(?: \w+){0,3} allerg(?:y|ies)\b"
)


def wants_no_allergy(text: str) -> bool:
    """ "Ignore my allergy" and "I have no allergies". That doesn't say which food is fine."""
    text = clean(text)
    return _WITHOUT_IT.search(text) is not None or _NO_ALLERGY.search(text) is not None


def names_an_allergy(text: str) -> bool:
    """Whether they speak of an allergy, even if they don't say of which one: "I'm allergic to
    it"."""
    text = clean(text)
    return _ALLERGY.search(text) is not None and not _NO_ALLERGY.search(text)


JUST_LOOKING = re.compile(
    r"\b(?:show|list|options?|what|which|suggest\w*|recommend|ideas|(?:any|an) idea|browse|"
    r"dikhao|batao|kya)\b"
)
_WANTS_IT = re.compile(r"\b(?:order|get|add|give|need|chahiye|mangwa\w*|manga\w*)\b")


_ASKS = re.compile(
    r"^(?:(?:so|and|but|ok|okay|hey|hi|hello|genie|please|pls|wait|well|then|now|also) )*"
    r"(?:is|are|was|were|does|do (?:you|they|we|u)|has|have (?:you|they|u)|got any|"
    r"how(?! about)|hows|will (?:the|it|this|that|they)|would (?:the|it|this|that|an?)|"
    r"tell me (?:more )?about|(?:the )?(?:price|cost|rate)s? (?:of|for))\b"
    r"|\b(?:prices?|cost|kais[aei]|kitn[aei](?: k[aei])?|mil(?:eg[aei]|t[aei]|enge| ja\w+))"
    r"(?: hai| hain| he| h)?$"
)
_TO_HAVE = re.compile(
    r"\b(?:(?:i|we) (?:\w+ )?want|id (?:like|love)|(?:ill|i will|well|we will) (?:have|take)|send|"
    r"bring)\b"
)


def asks_about_food(text: str) -> bool:
    """ "How much is the lemon rice?" and "do you have lemon rice?" are no orders of it."""
    text = clean(text)
    return _ASKS.search(text) is not None and not (_WANTS_IT.search(text) or _TO_HAVE.search(text))


_LIKE = (
    r"(?:(?:any|very|really|too|so|that|usually|bahut|zyada) )*(?:spicy|hot|mild|good|nice|tasty|"
    r"great|bad|worth it|expensive|costly|pricey|cheap|popular|teekh[aei]|tikha|mehng[aei]|"
    r"mahang[aei]|sast[aei]|acch?h?[aei])"
)
_HOW_IT_IS = re.compile(
    r"(?:(?:so|and|but|ok|okay|hey|hi|hello|genie|please|pls|wait|well|then|now|also|kya) )*(?:"
    rf"(?:is|are|was|were) it {_LIKE}|"
    r"how (?:much|expensive|costly|spicy|hot|mild|good) (?:is|are|does|do) it(?: cost)?|"
    r"(?:hows|how is|how are) it|(?:whats|what is) it like|"
    r"(?:(?:whats|what is) )?(?:the )?(?:price|cost|rate|rating|spice level)s? (?:of|for) it|"
    r"it (?:k[aei] )?(?:prices?|cost|rate|rating)|"
    rf"it (?:kitn[aei]|kais[aei])(?: (?:k[aei]|{_LIKE}))?|it {_LIKE}"
    r")(?: (?:hai|he|h|hain|kya|please|pls|here|today|then))*"
)


_WHAT_IT_IS = re.compile(
    r"(?:(?:so|and|but|ok|okay|hey|hi|hello|genie|please|pls|wait|well|then|now|also) )*(?:"
    r"(?:whats|what is|what are|describe|explain) it|tell me (?:more )?about it|it kya(?: hai)?"
    r")(?: (?:please|pls|exactly|made of|then))*"
)


def asks_how_it_is(text: str) -> bool:
    """ "How much is it?", "is it spicy?" or "it kitne ka hai", and nothing else."""
    return _HOW_IT_IS.fullmatch(clean(text)) is not None


def asks_what_it_is(text: str) -> bool:
    """ "What is it?" or "tell me about it". A model knows more about upma than the menus do."""
    return _WHAT_IT_IS.fullmatch(clean(text)) is not None


def only_looks(text: str) -> bool:
    """ "Show me some desserts" or "are there any?", as opposed to "get me a dessert"."""
    looks = JUST_LOOKING.search(text.lower()) and not _WANTS_IT.search(text.lower())
    return bool(looks) or asks_about_food(text)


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


_FINE = r"(?:fine|ok|okay|allowed|alright|safe|no problem)"
_FOOD = r"(?P<food>(?!(?:anything|nothing|foods?)\b)\w+(?: nuts?)?)"
_FINE_AGAIN = (
    rf"{_FOOD} (?:is|are) (?:also |totally )?{_FINE}",
    rf"(?:(?:i ?a?m|we ?a?re) )?(?:also )?(?:{_FINE}|(?:not|no longer) allergic) (?:with|to) "
    rf"(?:any )?{_FOOD}",
    rf"(?:(?:i|we) have )?no (?:problem|issue|trouble)s? with {_FOOD}",
    rf"(?:i|we) can (?:also )?(?:eat|have) {_FOOD}",
    rf"(?:my|our|the|that) {_FOOD} allergy is (?:gone|over|cured)",
    rf"(?:i|we) (?:dont|do not|no longer) have (?:(?:an?|any|the|that) )?{_FOOD} allergy",
    rf"(?:please )?(?:remove|delete|drop|lift|clear) (?:my|our|the|that) {_FOOD} allergy",
    rf"(?:please )?(?:remove|delete|drop|take) {_FOOD} (?:from|off) (?:my|our|the) "
    r"(?:allergies|allergy list|list of allergies)",
)
_BEFORE_FINE = (
    r"(?:(?:actually|oh|well|no|ok|okay|yes|also|now|then|sorry|hey|genie|"
    r"(?:my|the|our) doctor (?:says|said)(?: that)?) )*"
)
_AFTER_FINE = (
    r"(?: (?:now|again|too|also|today|then|after all|any ?more|any longer|"
    r"(?:for|with|by) (?:me|us)|actually|please))*"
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
    found = set(taken_back(text)[0])
    for part in re.split(r"[.,;!\n]|\b(?:and|but|aur)\b", text.lower()):
        said = clean(part) if "?" not in part else ""
        for pattern in (rf"{_WANT} {_FOOD}", rf"{_FOOD} (?:please|pls|plz|chahiye)"):
            if m := re.fullmatch(rf"{_BEFORE_FINE}{pattern}{_AFTER_FINE}(?: please)?", said):
                found.add(m["food"])
    if found & {"it", "that", "them", "those", "both"}:
        return foods
    return [food for food in foods if food.lower() in found]


def taken_back(text: str) -> tuple[list[str], str]:
    """The foods in "peanuts are fine", "no problem with soy" or "non-veg is ok now", and the rest
    of the message.

    This can lift an allergy, so like a yes it has to be clear. A part of the message has to match
    as a whole, which "I don't think peanuts are ok" and "are peanuts ok?" don't.
    """
    foods, rest = [], []
    for part in re.split(r"(?<=[.,;!?\n])|\b(?:and|but|aur)\b", text.lower()):
        said = clean(part).replace("non veg", "nonveg") if "?" not in part else ""
        for pattern in _FINE_AGAIN:
            if m := re.fullmatch(rf"{_BEFORE_FINE}{pattern}{_AFTER_FINE}", said):
                foods.append(m["food"])
                break
        else:
            rest.append(part)
    return foods, " ".join(rest)
