"""What Twiggy does not do: take payments, give discounts, or bring food tomorrow at 8.

People ask about these in any food app, and a model would make something up. So code answers. What
else the message says still counts: "a dosa for tomorrow" gets this answer, and a dosa.
"""

import re
from typing import NamedTuple

from app.core import places, weather
from app.genie import steps
from app.genie.speak import listed
from app.genie.turn import Turn


class _Fact(NamedTuple):
    words: re.Pattern  # what stands here is taken out of the message, so it may hold no rule
    answer: str
    unless: re.Pattern | None  # then it is about something else
    instead: str  # what stands in its place


def _fact(words: str, answer: str, *, unless: str = "", instead: str = "") -> _Fact:
    return _Fact(
        re.compile(rf"\b(?:{words})", re.IGNORECASE),
        answer,
        re.compile(rf"\b(?:{unless})", re.IGNORECASE) if unless else None,
        f" {instead} ",
    )


_PLACES = "|".join(name.lower() for city, areas in places.AREAS.items() for name in (city, *areas))
_CLOCK = r"\d{1,2}(?:[:.]\d\d)? ?(?:am|pm|a\.m|p\.m|oclock|baje)\b"
_DAY = r"(?:day after )?tomorrow\b(?: (?:morning|afternoon|evening|night|noon))?"
_IT = r"(?: (?:it|this|that|them|the food|my food|my order|the order|the meal))?"
_FOOD = r"(?:my |the |our )?(?:food|order|meal|dish)"
_NOTE = (
    r"(?:a |the |my |some |any |this )?(?:special |cooking |delivery )?(?:notes?|instructions?)\b"
)
_THEM = (
    r"(?:them|him|her|the (?:chef|cook|kitchen|restaurant|rider|driver|delivery (?:guy|boy|"
    r"person|man|partner)))"
)
_ON_TOP = (  # and not "extra butter chicken", which is a dish
    r"(?:cheese|butter|ghee|cream|salt|sugar|gravy|sauces?|chutneys?|sambar|onions?|mayo|"
    r"mayonnaise|ketchup|toppings?|masala)\b(?! (?!please|pls|in|on|with|and|for|too|also|if|to|"
    r"this|that|it)\w)"
)
_KITCHEN = "I can't pass on notes to the kitchen or the rider. A dish comes as the menu lists it."
_TROUBLE = (
    "I'm a program, and nobody else reads this chat. I can tell you where your order is, and "
    "cancel it until it leaves the kitchen."
)

_FACTS = (
    _fact(
        rf"(?:for |on )?{_DAY}(?:,? (?:at|around|by) (?:{_CLOCK}|\d{{1,2}}\b))?|"
        rf"(?:pre ?order|schedule[ds]?)\b{_IT}(?: (?:an order|a delivery|delivery))?|"
        rf"later today\b|next week\b|(?:at|for|around) {_CLOCK}|"
        rf"(?:deliver(?:ed|y)?|send|bring|come|arrive|reach){_IT}(?: (?:to )?(?:me|us|here))? "
        rf"(?:at|around) (?:{_CLOCK}|\d{{1,2}}\b)",
        "Every order starts right away, so I can't plan one for later.",
        unless=r"(?:exam|meeting|flight|train|interview|match|trip)\b[^.,!?]*"
        rf"(?:tomorrow|{_CLOCK})",
    ),
    _fact(
        r"(?:how (?:do|can|should|will) (?:i|we) pay|(?:can|could|may) (?:i|we) pay|pay(?:ing)? "
        r"(?:by|with|via|using|through|on delivery|later|online)|payment(?: (?:options?|methods?|"
        r"modes?))?|(?:by |with |via )?(?:upi|g ?pay|google pay|phone ?pe|paytm|net ?banking|"
        r"(?:credit|debit) cards?)|cash(?: on delivery)?|cod)\b(?: (?:by |with |via )?(?:cards?|"
        r"cash|upi|on delivery)\b)*",
        "You don't pay anything in this app, so there is no card or UPI to set up.",
        unless=r"how much\b",
    ),
    _fact(
        r"(?:any |the |a |no )?(?:(?:delivery|packing|packaging|platform|service|hidden|extra|"
        r"additional|convenience|surge|other) (?:fees?|charges?|costs?)|fees?|gst|tax(?:es)?|"
        r"free delivery|delivery (?:is )?free|is delivery free)\b",
        "Nothing comes on top of the menu prices. The total in your cart is what the order costs.",
    ),
    _fact(
        r"(?:is there (?:a |any )?|the |a |what is the |whats the )?min(?:imum)? (?:order|amount|"
        r"cart)(?: (?:value|amount))?\b",
        "There is no minimum order.",
    ),
    _fact(
        r"(?:(?:use|apply|have|got|enter|any|some|a|the|my) )*(?:coupons?|promo(?: ?codes?)?|"
        r"vouchers?|cash ?back|discounts?)(?: codes?)?\b(?: \w*\d\w*)?|(?:any|the best|best|"
        r"todays?|"
        r"special|latest|current) (?:offers?|deals?)\b|offers\b|(?:deals|bogo)\b",
        "There are no coupons or offers here. A dish costs what the menu says.",
    ),
    _fact(
        r"(?:which|what|how many) (?:other )?(?:cities|city)\b[^.,!?]*",
        "Twiggy delivers in {cities}.",
    ),
    _fact(
        r"(?:(?:change|update|edit|correct|set|use) )?(?:my |the |a |to |an )*(?:new |different |"
        r"wrong |another |other |delivery )?(?:address|location)\b|"
        rf"(?:deliver(?:y|ed|ing)?{_IT} (?:to|at) (?:my |the |our |a )?|(?:to|at) (?:my|our) )"
        rf"(?:office|home|work(?:place)?|hostel|hotel|friends?|parents?|place|house|flat|{_PLACES}|"
        r"bangalore|bombay|madras)\b(?! (?:food|style|cooked|made))(?: (?:place|house|home)\b)?|"
        r"(?:to|at) \d+[^.,!?]{0,30}\b(?:street|road|nagar|lane|colony|cross|main|block|sector|"
        r"apartments?|floor|layout|marg)\b|do you deliver (?:to|in|at)\b[^.,!?]*|"
        r"where (?:are|do|will|can|does|is) (?:you|it) (?:be )?(?:deliver(?:ing|y|ed)?|going)\b"
        r"(?: (?:it|to|this))*",
        "An order goes to the address in your profile: {address}. You can change it there.",
    ),
    _fact(
        r"(?:(?:something|anything) to drink|(?:(?:a|an|some|any|the|cold|soft|hot|fresh|cutting|"
        r"iced?|one|two|\d) )*(?:drinks?|beverages?|juices?|coke|coca cola|cola|pepsi|sprite|fanta|"
        r"sodas?|lassis?|chaas|buttermilk|chai|tea|coffee|(?:milk ?)?shakes?|smoothies?|"
        r"mocktails?|water bottles?|bottles? of water|beers?|wine))\b",
        "No kitchen here sells drinks.",
        unless=r"(?:no|not|without|avoid|never|cant|dont|allerg\w+|intoleran\w+)\b",
    ),
    _fact(
        rf"(?:add|leave|write|send|pass|give|include)(?: {_THEM})? {_NOTE}(?: (?:to|for) {_THEM})?|"
        rf"{_NOTE} (?:to|for) {_THEM}|(?:special|cooking|delivery) instructions?\b|"
        rf"(?:please )?(?:tell|ask) {_THEM} (?:to|not to|that)\b|"
        r"(?:ring|use) the (?:door)?bell\b|leave it (?:at|with|outside)(?: the)?(?: \w+)?|"
        r"(?:send |add |include |with |without |no |need )+(?:cutlery|spoons?|forks?|napkins?|"
        r"tissues?|straws?|plastic)\b|call me (?:when|before|once|on|at)\b|"
        r"contactless(?: delivery)?\b|"
        rf"(?:with |and |add )*(?:extra|more) {_ON_TOP}|(?:with |and )*less (?:oil|salt|sugar)\b",
        _KITCHEN,
        unless=r"(?:no|not|without|avoid|never|cant|dont|allergic)\b[^.,;!?]*"
        rf"(?:extra|more) {_ON_TOP}",
    ),
    _fact(
        r"(?:get |give |want |have )?(?:me )?(?:(?:a|my|the) )?(?:refund(?:ed|s)?|money back)\b",
        "You paid nothing in this app, so there is nothing to give back.",
    ),
    _fact(
        r"(?:talk|speak|connect|chat|transfer|get)(?: me)?(?: (?:to|with))? (?:an? |"
        r"the )?(?:real )?"
        r"(?:human|person|agent|someone|somebody|support|manager|representative|staff|customer \w+)"
        r"\b|customer (?:care|service|support)\b(?: number)?|helpline\b|(?:contact|call) support\b|"
        r"support (?:number|team)\b|(?:have |make |file |raise |want to )*(?:a |any )?"
        r"complain(?:ts?|ing)?\b",
        _TROUBLE,
    ),
    _fact(
        rf"(?:{_FOOD} (?:was|were|came|arrived|is|are|has|tastes?|tasted)|"
        r"it (?:was|came|arrived|tasted)) (?:\w+ )?(?:cold|stale|bad|wrong|spoil(?:t|ed)|burnt|"
        r"raw|missing|incomplete|terrible|awful|horrible)\b|"
        r"(?:they|you|he|she|the (?:restaurant|kitchen|rider|driver)) (?:forgot|missed|left out|"
        r"(?:didnt|did not) (?:send|bring|give|pack|include|deliver))(?: (?:me|us))?"
        rf"(?: to (?:send|bring|give|pack|include|add))? (?:{_FOOD}|something|one|it)\b|"
        r"(?:i |we )?(?:got|received|was sent) (?:the |a |an )?(?:wrong|other|incomplete) (?:order|"
        r"food|dish|item|meal)\b|(?:an? |the )?(?:item|dish|something) (?:is|was) missing\b",
        f"I'm sorry about that. {_TROUBLE}",
    ),
    _fact(
        r"(?:how many|what are the|count the|show the) (?:calories|carbs|grams)\b(?: (?:are |is )?"
        r"(?:in|does)\b)?|how (?:big|large) (?:is|are)\b|portion sizes?\b|how many (?:people )?"
        r"(?:does|will|can|do) (?:it|one|this|that|they) (?:serve|feed)\b|serves how many\b|"
        r"is (?:it|this|that|the food) (?:healthy|fattening|good for (?:me|(?:my )?(?:health|diet)|"
        r"weight loss))\b",
        "The menus don't list calories, weights or how many a portion feeds.",
        instead="show",  # "how many calories are in a dosa" is no order of a dosa
    ),
    _fact(
        r"(?:whats|what is|hows|how is|tell me|check) the (?:weather|temperature)\b(?! good)"
        r"(?: (?:like|today|now|right now|outside|there|here|in \w+))*|"
        r"(?:is it|will it) (?:rain(?:ing)?|(?:hot|cold|sunny) (?:outside|today|there))\b"
        r"(?: (?:outside|today|tonight|now|right now|there|in \w+))*",
        "{weather}",
    ),
    _fact(
        r"are you (?:an? )?(?:real |actual )?(?:human|person|(?:chat ?)?bot|robot|machine|ai|real|"
        r"chatgpt|gemini)\b|who (?:are you|made you|built you|is this)\b|what are you\b|"
        r"(?:(?:aap|tum) )?kaun (?:ho|hai) (?:aap|tum)\b|(?:aap|tum) kaun (?:ho|hai)\b|"
        r"(?:whats |what is )?your name\b|am i (?:talking|speaking|chatting) (?:to|with) (?:a |"
        r"an )?"
        r"(?:real )?(?:human|person|bot|robot|machine|ai)\b",
        "I'm Genie, the ordering assistant of Twiggy. I'm a program and no person.",
    ),
    _fact(
        r"how are you(?: (?:doing|today|feeling))*\b(?! different)|how(?:s| is) it going\b|"
        r"(?:(?:aap|tum) )?kais[ei] (?:ho|hain?)(?: (?:aap|tum))?$|kya ha+l(?: cha+l)?(?: hai)?\b|"
        r"kya chal raha(?: hai)?\b",
        "All good here, thank you!",
    ),
)


def read(text: str) -> tuple[list[str], str]:
    """The answers, and what is left of the message."""
    rest = re.sub(r"['’]", "", text)
    answers = []
    for fact in _FACTS:
        if fact.words.search(rest) and not (fact.unless and fact.unless.search(rest)):
            rest = fact.words.sub(fact.instead, rest)
            answers.append(fact.answer)
    return list(dict.fromkeys(answers)), " ".join(rest.split()) if answers else text


def tell(turn: Turn) -> bool:
    """Says what they should know, and goes on with the rest of the message. False if there was
    nothing to say."""
    answers, rest = read(turn.said)
    if not answers:  # "the dal was cold", right after they have ordered it
        answers, rest = read(steps.about_the_order(turn, "my food"))
    if not answers or (rest and "my food" in rest):
        return False
    address, city = turn.user.address, turn.user.city
    if city.lower() not in address.lower():
        address = f"{address}, {city}"
    known = {
        "address": address,
        "cities": listed(sorted(places.AREAS)),
        "weather": weather.in_words(city),
    }
    for answer in answers:
        turn.say(answer.format(**known))
    turn.said = rest
    turn.read(rest)
    return True
