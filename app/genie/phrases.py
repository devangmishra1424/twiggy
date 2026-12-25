"""Sentences with only one meaning: "make it two", "where is my order", "what's the total".

They need no model, so the most common replies are instant and always right. A pattern has to match
the whole message: "make it two and add a coke" is more than that. Hindi gets here in Latin
letters, see app/core/hindi.py.
"""

import re
from collections.abc import Container, Iterable
from functools import cache
from typing import NamedTuple

from app.core.wishes import NUMBERS, SMALL_TALK, tokens


class Command(NamedTuple):
    kind: str
    number: int = 0
    words: str = ""
    lines: tuple[dict, ...] = ()  # the dishes of the cart that the message names
    unclear: tuple[str, ...] = ()  # the message for each dish that it can mean, if it's several
    said: str = ""  # the part of the message, if there is more in it


def clean(text: str) -> str:
    """Lowercase words with single spaces. A thumbs up becomes "yes"."""
    text = re.sub(r"[👍👌✅]", " yes ", re.sub(r"[👎❌]", " no ", text.lower()))
    text = re.sub(r"['’]", "", text)
    text = re.sub(r"[^\w\s₹]|_", " ", text)
    return " ".join(text.split())


# --- Slips of the tongue ---

_COUNT = rf"(?:\d{{1,5}}|{'|'.join(word for word in NUMBERS if word != 'do')})"
_WHICH = r"(?:the )?(?:first|second|third|fourth|fifth|sixth|last|[1-6](?:st|nd|rd|th))(?: one)?"
_NO_WAIT = r"(?:no|wait|sorry|actually|oops|rather|i mean|nahi)"
_SLIPS = [
    re.compile(
        rf"\b(?P<old>{thing})(?P<what>(?: (?!{_COUNT}\b)\w+){{0,3}}?)[\s,.!-]+"
        rf"(?:(?:oh|or|hmm+)[\s,.!-]+)?{_NO_WAIT}\b[\s,.!-]+"
        rf"(?:(?:{_NO_WAIT}|oh|just|make (?:it|that))[\s,.!-]+){{0,4}}"
        rf"(?P<new>{thing})(?= *(?:$|[,.!]|please\b|instead\b))",
        re.IGNORECASE,
    )
    for thing in (rf"(?<!\bthe )(?<!first )(?<!second )(?<!third )(?<!last ){_COUNT}", _WHICH)
]


def corrected(text: str) -> str:
    """ "Make it two, no wait, three" is "make it three". People do this when they speak."""
    for slip in _SLIPS:
        text = slip.sub(r"\g<new>\g<what>", text)
    return text


# --- The parts ---

_PLACES = {
    **{"first": 1, "1st": 1, "pehla": 1, "second": 2, "2nd": 2, "dusra": 2, "doosra": 2},
    **{"third": 3, "3rd": 3, "teesra": 3, "fourth": 4, "4th": 4, "fifth": 5, "5th": 5},
    **{"sixth": 6, "6th": 6, "last": -1},
}
_A_NUMBER = rf"(?P<number>(?!0+\b)\d{{1,3}}|{'|'.join(NUMBERS)})"  # "0 nuts" is a rule
_NUMBER = rf"(?:a )?{_A_NUMBER}(?: of)?"
_TO_A_NUMBER = _NUMBER.replace("<number>(?!0+\\b)", "<number>zero|")  # "make it 0" takes it out
_UP_TO_SIX = {word: n for word, n in NUMBERS.items() if n <= 6} | {str(n): n for n in range(1, 7)}
_PLACE = (  # "no one" is not number one
    rf"(?P<place>{'|'.join(_PLACES)}|no (?P<digit>[1-6])|"
    rf"(?:number |option |item |dish )(?P<word>{'|'.join(_UP_TO_SIX)}))"
)
_UNIT = r"(?: (?:plates?|portions?|pieces?|servings?))?"
_IT = r"(?:it|that|this|them|the quantity|quantity)"
_MY = r"(?:(?:my|the|our|this|that|mera|mere|meri|last|group|shared) )*"
_ORDER = rf"{_MY}(?:order|food|khana|delivery)"
_CART = rf"{_MY}(?:cart|kart|basket|bag)"
_NOW = (
    r"(?: (?:now|right now|so far|already|yet|still|again|currently|abhi|in total|in all|"
    r"altogether))*"
)
_SHOW = r"(?:(?:show|tell|let me see|let me check|see|view|open|check|give|can i see)(?: me)? )"

_SOME = (
    r"(?:(?:something|some other dish|one|an?|the) )?"
    r"(?:(?:a )?(?:bit|little|lot|way|much|thod[ai]) )*"
)
_COMPARED = (
    r"(?:less spicy|milder|not (?:so|as|that|too) spicy|spicier|more spicy|hotter|cheaper|"
    r"less expensive|too (?:spicy|hot|expensive|costly|pricey)|sast[aei]|"
    r"(?:kam|zyada|aur) (?:teekh[aei]|tikha|spicy|mirchi?)|"
    r"(?:bahut|zyada|kaafi) m[ae]h[ae]?ng[aei])"
)
_ONE = r"(?: (?:one|dish|option|version|thing|food))?"
SIZES = {
    **{"large": "large", "larger": "large", "big": "large", "bigger": "large"},
    **{"small": "regular", "smaller": "regular", "regular": "regular", "normal": "regular"},
    **{"medium": "regular", "combo": "combo", "special": "special"},
}
_SIZE = rf"(?P<size>{'|'.join(SIZES)})"
_PLACE_THERE = r"(?:the |this |that |their )?(?:restaurant|place|kitchen)"

_GET = r"(?:order|get|give|send|repeat|re ?order|have|i want|i will have|ill have)(?: me)?"
_THING = r"(?: (?:thing|order|food|meal|dish|dishes))?"

# Who else may add to the cart, and what they do there
_FRIEND = (
    r"(?:(?:my|the|our|some|other|all|both|a|few|couple|of|\d{1,2}|two|three|four|five|six|mere|"
    r"apne|sab) )*"
    r"(?:friends?|budd(?:y|ies)|(?:(?:room|flat|team|class|house) ?)?mates?|colleagues?|"
    r"co ?workers?|team|family|cousins?|brothers?|sisters?|siblings|husband|wife|partner|"
    r"(?:girl|boy)friend|parents|guests?|dost(?:o|on)?)"
)
_ALL = r"(?:everyone|everybody|all(?: of (?:us|them))?)"
_OTHERS = rf"(?:{_FRIEND}|(?:the )?others?|{_ALL}|(?:some|any)(?:one|body)(?: else)?)"
_MAY_I = (
    r"(?:(?:can|could|may|shall|should) (?:i|we) |(?:i|we) (?:want|need|would like) to |"
    r"(?:id|wed) like to |(?:i|we) wanna |lets |let (?:us|me) |how (?:do|can|could) (?:i|we) )"
)
_CHOOSE = r"(?:add|choose|pick|select|order|join|put|decide)"
_WHAT_THEY_ADD = (
    rf"(?: (?:in|something|anything|food|dishes|things|stuff|items|too|also|as well|here|"
    rf"what (?:they|he|she) (?:wants?|likes?)|(?:for |by )?themselves|on their own|"
    rf"their (?:own )?(?:food|dish(?:es)?|things|stuff|items|orders?|share|part)|"
    rf"(?:to|into|in) (?:it|this|{_CART}|{_ORDER})|"
    rf"(?:on|from|with) their (?:own )?(?:phones?|mobiles?|side|end)))*"
)
_LINK = r"(?:(?:a|an|the|my|our|that|this|cart|order|invite|invitation|sharing|share) )*link"
_YET = r"(?: (?:so far|now|yet|already))*"

_BEFORE = (
    r"(?:(?:hey|hi|hello|ok|okay|so|now|just|please|pls|plz|kindly|genie|can you|could you|"
    r"would you|bhai|yaar|actually|yes|yeah|haan|no|nahi|but|and|oh|wait|sorry|well|hmm|then|"
    r"lekin) )*"
)
_AFTER = r"(?: (?:please|pls|plz|now|genie|bhai|yaar|instead|then|for me|thanks|thank you|na))*"

# --- The sentences ---

_SENTENCES = {
    "share": [
        rf"{_MAY_I}?share (?:it|this|{_CART}|{_ORDER}|{_LINK})(?: (?:with|to) {_OTHERS})?",
        rf"{_MAY_I}?order (?:(?:food|something|it|this) )?(?:together(?: with {_OTHERS})?|"
        rf"with {_FRIEND}|as a (?:group|team))",
        rf"(?:(?:{_MAY_I}|i |we )?(?:start|make|create|begin|open|do|place|have|want|need|set up)"
        r"(?: (?:me|us|it|this))? )?(?:a |the |one )?group (?:order|cart|ordering)"
        rf"(?: with {_OTHERS})?",
        rf"{_MAY_I}?(?:invite {_OTHERS}(?: to (?:{_CART}|{_ORDER}|it|this|join(?: (?:in|us|me))?|"
        rf"add (?:food|something)))?|add {_FRIEND} to (?:{_CART}|{_ORDER}))",
        rf"(?:{_MAY_I}?(?:i |we )?(?:send|give|get|make|create|text|whatsapp|generate|copy|have|"
        rf"need|want|show|where is|wheres|whats|what is)(?: (?:me|us|them|{_OTHERS}))? )?{_LINK}"
        rf"(?: (?:for|to|with) (?:them|us|me|it|this|{_OTHERS}|{_CART}|{_ORDER}|"
        rf"share(?: (?:it )?with {_OTHERS})?))*",
        rf"(?:(?:can|could|may|will|how (?:can|do|could|will)) {_OTHERS}|let (?:them|{_OTHERS})|"
        rf"{_FRIEND} (?:wants?|would like|wanna|likes?)(?: to)?) (?:(?:also|all|each|even|too) )*"
        rf"{_CHOOSE}{_WHAT_THEY_ADD}",
        rf"{_CART} share (?:karo|kar do|kardo|kare|kar(?:na|ni) hai|kaise kare[n]?)|"
        rf"link (?:bhejo|bhej do|do|de do|dedo|banao|bana do|chahiye)|{_FRIEND} (?:ke )?(?:saath|"
        rf"sath) order (?:karo|karna hai|karte hain?|karenge|kare[n]?)|{_FRIEND} ko (?:bhi )?"
        r"(?:invite (?:karo|kar do|karna hai)|link (?:bhejo|bhej do)|"
        r"(?:add|choose|select) karne do)",
    ],
    "friends": [
        rf"(?:what|which (?:dishes?|food|ones?)) (?:did|do|does|have|has|are|is) (?:{_FRIEND}|"
        rf"{_ALL}|the others|each (?:one|person|of (?:us|them)))(?: (?:all|already|just|each))* "
        r"(?:add(?:ed|ing)?|want(?:ed)?|chosen?|choose|choosing|chose|pick(?:ed|ing)?|"
        r"order(?:ed|ing)?|select(?:ed)?|have|having|had|take|taking|taken|get|getting|eat|eating)"
        rf"(?: (?:in|into|to) {_CART})?{_YET}",
        rf"(?:show (?:me )?)?who(?: (?:all|else|has|is))? (?:wants?|gets?|has|ordered|added|having|"
        rf"getting|takes?|taking|chose|chosen|picked|eats?|eating|took|asked for) (?:what|which"
        rf"(?: one| dish)?){_YET}",
        rf"who (?:added|ordered|wanted|wants|chose|picked|put|asked for|took) (?:this|that|it|"
        rf"these|them|the [a-z ]+?)(?: (?:in|into|to) {_CART})?",
        r"who(?:s| is) (?:this|that|it|the [a-z ]+?) for|for whom is (?:this|that|it|the [a-z ]+)|"
        r"whose (?:dish |food |order )?is (?:this|that|it|the [a-z ]+)|what is for whom",
        rf"(?:has|have|did|is|are) (?:{_FRIEND}|{_ALL}|(?:any|some)(?:one|body))(?: (?:all|already|"
        r"yet|else))* (?:chosen?|chose|choosing|choose|picked|picking|added|adding|add|joined|"
        rf"joining|join|done|finished|decided|decide|ready|in){_YET}{_WHAT_THEY_ADD}{_YET}",
        rf"have they (?:all )?(?:chosen|joined|added|decided|picked){_WHAT_THEY_ADD}{_YET}",
        rf"who(?: all| else)?(?: (?:has|have|is|are)|s)?(?: (?:already|all|still))* (?:joined|in|"
        rf"choosing|done|adding|missing|not (?:done|ready|here)|with (?:me|us)){_YET}",
        rf"how many(?: (?:{_FRIEND}|people|of (?:them|us)))?(?: (?:have|has|are|is))?"
        rf"(?: (?:already|all))* (?:joined|done|choosing|adding){_YET}",
        rf"{_SHOW}(?:what )?{_FRIEND}(?: (?:dish(?:es)?|food|choices?|picks?|orders?|want|chose|"
        r"added|picked|have (?:chosen|added|picked)))?",
        r"kis(?:ne|ko) (?:kya )+(?:liya|mangaya|chahiye|(?:add|order|choose|select) kiya)(?: hai)?|"
        r"kaun kya (?:le raha hai|lega|kha raha hai|khayega)",
    ],
    "stop_sharing": [
        rf"(?:stop|end|finish) sharing(?: (?:it|this|{_CART}|{_ORDER}|{_LINK}))?"
        rf"(?: with {_OTHERS})?|unshare(?: (?:it|this|{_CART}))?",
        rf"(?:close|end|disable|delete|remove|turn off|cancel|deactivate|kill) {_LINK}|"
        r"(?:close|end|stop|finish) (?:the |my |our |this )?group (?:order|cart|ordering)",
        rf"(?:no ?(?:body|one)(?: else)?|no more {_FRIEND}) (?:can|should|may|must) "
        rf"{_CHOOSE}(?: (?:any ?more|more|else|now))*{_WHAT_THEY_ADD}|"
        rf"dont let (?:them|{_OTHERS}) {_CHOOSE}(?: (?:any ?more|more|else|now))*{_WHAT_THEY_ADD}",
        r"link band (?:karo|kar do|kardo)|share karna band (?:karo|kar do)",
    ],
    "quantity": [
        rf"(?:make|change|set|keep) {_IT}(?: to)? {_TO_A_NUMBER}{_UNIT}",
        rf"{_NUMBER}{_UNIT} (?:kar (?:do|dena|dijiye)|kardo)",
        rf"(?:i want |i need |give me |get )?{_NUMBER}{_UNIT} of (?:it|that|them|these|those)",
        rf"(?:just|only|sirf) {_NUMBER}{_UNIT}(?: (?:of (?:it|them)|chahiye))?",
    ],
    "more": [
        rf"(?:add |get |i want |give me )?{_A_NUMBER} (?:more|extra){_UNIT}"
        r"(?: of (?:it|that|them|those))?",
        r"(?:add )?another(?: one)?(?! instead)",
        rf"(?:{_A_NUMBER} aur|aur ek)(?: (?:do|chahiye|dena|kar do|(?:add|laga|da+l|bhej|de) (?:do|"
        r"karo|kar do|dena)))?",
    ],
    "less": [
        rf"{_A_NUMBER}{_UNIT} (?:less|fewer)|ek kam(?: kar do| karo)?",
        rf"(?:remove|take (?:away|out|off)|drop|minus) {_A_NUMBER}{_UNIT}"
        r"(?: of (?:it|them|those|these))?",
        rf"take {_A_NUMBER} (?:away|out|off)",
        rf"{_A_NUMBER} (?:hata|nikal) ?(?:do|dena|o)",
    ],
    "times": [
        r"(?:make (?:it|that|them) (?:a )?|(?:order |get )?)(?P<word>double|triple)"
        rf"(?: (?:it|that|them|everything|the quantity|{_ORDER}))?",
        r"(?P<word>twice) (?:as much|as many|that|the amount)",
    ],
    "how_many": [
        rf"(?:change|increase|reduce|decrease|update|edit|raise|lower) {_MY}"
        r"(?:quantity|amount|number(?: of (?:portions|plates))?|portions?)",
        r"(?:fewer|less|more) (?:portions|plates)",
    ],
    "change": [
        r"(?:(?:can|could|may) (?:i|we|you) |i (?:want|need) to |id like to |how (?:do|can) i )?"
        rf"(?:change|edit|modify|update|alter|adjust) (?:something(?: in)?|{_MY}(?:order|cart))"
        rf"(?: (?:in|of) {_ORDER})?",
    ],
    "pick": [
        r"(?:also )?(?:(?:add|order|get(?: me)?|give me|i want|i will take|ill take|ill have|"
        rf"lets go with|go with|take) )?(?:the )?{_PLACE}(?: (?:one|option|dish|wala|waala))?"
        r"(?: to (?:the |my )?cart)?(?: (?:too|also|as well|bhi))?"
    ],
    "swap": [
        rf"(?:swap|replace|change|exchange|switch)(?: out)? {_IT} (?:for|with|to|by) "
        rf"{_SOME}{_COMPARED}{_ONE}",
        r"(?:(?:make|get|give|find|show|choose|pick|suggest|want|need|prefer|i want|i need|id like|"
        rf"id prefer|i prefer)(?: me)?(?: {_IT})? )?{_SOME}{_COMPARED}{_ONE}",
        rf"(?:{_IT}|its|thats|the food|food)(?: is| was| looks| sounds| seems)? {_SOME}{_COMPARED}"
        r"(?: for (?:me|us))?",
    ],
    "size": [
        rf"(?:(?:make|change|turn) {_IT}(?: (?:to|into))? |i want |"
        r"i would like |id like |give me |get me |can i (?:get|have) |do they have )?"
        r"(?:(?:a|an|the) )?(?:much )?"
        rf"{_SIZE}(?: (?:one|portion|size|plate|version|serving))?",
    ],
    "others": [
        r"(?:(?:show|give|find|get|suggest)(?: me)? |i want |id like )?"
        r"(?:something|anything) (?:else|different)",
        r"(?:(?:show|give|suggest)(?: me)? |see )?(?:some |any |the )?(?:other|more|different) "
        r"(?:options?|choices|ones|dishes|suggestions|ideas)",
        r"(?:(?:show|give|suggest)(?: me)? |see |(?:is|are) there |do you have )?"
        r"(?:some |any |the |an )?alternatives?(?: (?:to|for) (?:it|this|that|these|those))?",
        r"what else(?: (?:do you have|have you got|is there|can i (?:get|have|order)))?",
        r"show (?:me )?more|(?:kuch )?aur (?:dikhao|batao|options?)|kuch (?:aur|alag)",
        r"none of (?:these|them|those)|not (?:these|those|(?:this|that)(?: one)?)|"
        r"neither(?: of them)?",
        r"i (?:dont|do not) (?:like|fancy) (?:it|these|those|them|(?:this|that)(?: one| dish)?)",
        r"(?:another|a different)(?: one| dish| option)? instead|a different (?:one|dish)",
    ],
    "again": [
        rf"(?:{_GET} )?(?:the )?same{_THING}(?: again| as (?:before|last time|yesterday|always))",
        rf"{_GET}(?: (?:it|that|this|the same))? again|re ?order(?: it| this| that)?",
        rf"{_GET} (?:my |the )?(?:last |previous )order(?: again)?",
        r"(?:my |the )?(?:last|previous) order again|(?:repeat|re ?order) (?:my |the )?order",
        r"(?:wahi|wohi|same)(?: order)? (?:phir se|dobara)(?: (?:kar|bhej|mangwa) do)?",
    ],
    "undo": [
        r"undo(?: (?:it|that|this|(?:the |my )?last (?:change|one|step)))?",
        r"(?:put|bring|add|get) (?:it|that|them) back|go back|(?:take|change) (?:it|that) back",
        r"wapas (?:karo|kar do|lao)",
    ],
    "order": [  # the one in the cart, or else the one on its way
        rf"(?:{_SHOW}|whats |what is |review )?(?:my|the|our|this)(?: current)? order{_NOW}",
    ],
    "track": [
        rf"(?:where is|wheres|track|show|check) {_ORDER}(?: status)?|track it",
        rf"where(?:s| is)(?: my| the)? (?:it|delivery (?:guy|boy|person|man|partner|agent)|rider|"
        rf"driver|courier){_NOW}",
        rf"when (?:do|will|can) (?:i|we) (?:get|have|receive) (?:{_ORDER}|it|this){_NOW}",
        rf"(?:i|we)(?: still)? (?:didnt|did not|havent|have not|never) (?:get|got|gotten|receive|"
        rf"received) (?:{_ORDER}|it|anything|any food){_NOW}",
        rf"(?:and )?when (?:will|does|is|do i get)(?: {_ORDER}| it| this)?(?: (?:come|coming|"
        rf"arrive|"
        rf"arriving|get here|reach(?: me)?|be (?:here|delivered|ready|there))){_NOW}",
        rf"(?:and )?how (?:long|soon|much longer|much time|many (?:more )?minutes)(?: (?:more|will|"
        rf"does|until|till|before|to|left|is|now|i|it|this|take|be|have|wait|arrives?|comes?|gets?|"
        rf"here|go|{_ORDER}))*",
        rf"(?:{_SHOW}|whats |what is |any )?(?:the )?(?:status|eta|updates?)"
        rf"(?: (?:of|on|for) (?:it|{_ORDER}))?|{_ORDER} (?:status|updates?)",
        rf"(?:is|are|has|have|did) (?:it|{_ORDER}|the (?:rider|driver))(?: (?:been|out|already))* "
        r"(?:on (?:its|the|his|her|their) way|coming|come|here|ready|cooked|done|arrived?|late|"
        r"left|"
        r"delayed|delivered|picked up|for delivery|being (?:made|cooked|prepared))"
        rf"(?: the (?:restaurant|kitchen))?{_NOW}",
        rf"(?:it|{_ORDER}) (?:(?:still|is|isnt|is not|hasnt|has not|havent|didnt|did not|been|so|"
        rf"very) )+(?:arrived?|come|here|late|delayed|delivered){_NOW}",
        rf"(?:{_ORDER} )?(?:kab (?:tak )?(?:aa?yega|aa?ega|milega|pahunchega)|"
        r"ka(?:han?|ha|dhar|idhar) (?:tak )?(?:hai|pahuncha)|kidhar hai|kitn[ai] (?:time|der|samay)"
        r"(?: (?:aur|lagega|lagegi|baki|hai))*)",
        rf"(?:status of|kahan hai|kaha hai|kab aayega) {_ORDER}|{_ORDER} status",
    ],
    "last": [
        r"what (?:was|is|did i have)(?: in)? (?:my |the )?(?:last|previous|latest) order",
        r"what did (?:i|we) (?:just )?(?:order|get|have|eat)(?: last(?: time)?| before|"
        r" yesterday)?",
    ],
    "orders": [
        rf"{_SHOW}?(?:(?:my|all|the|our|past|old|previous|last|recent) )+orders|"
        rf"{_SHOW}?(?:my |the )?(?:order|past) history",
    ],
    "cancel": [
        rf"cancel (?:it|that|this|{_ORDER})",
        rf"{_ORDER} cancel(?: kar do| kardo| karo| kar dijiye)?",
    ],
    "may_cancel": [
        r"(?:i (?:want|need|would like|wish) to|id like to|can i|could i|may i|how (?:do|can) i|"
        rf"is it possible to)(?: still)? cancel(?: (?:it|that|this|{_ORDER}))?",
        rf"(?:stop|hold) (?:it|that|this|{_ORDER})|cancel (?:everything|it all|all(?: of it)?)",
        rf"dont (?:send|deliver|cook|prepare|bring) (?:it|that|this|{_ORDER})(?: any ?more)?",
        rf"i (?:dont|do not) (?:want|need) (?:it|that|this|{_ORDER})(?: any ?more| any longer)?",
        r"(?:i(?: have|ve)? )?changed my mind|"
        rf"(?:mujhe )?(?:{_ORDER} )?(?:cancel karna hai|mat bhejo|rok do)",
    ],
    "cart": [
        rf"{_SHOW}?{_CART}{_NOW}",
        r"(?:show me |tell me )?(?:whats|what (?:is|are|do i have|have (?:i|you|we)|did (?:i|you))"
        rf"(?: (?:got|added?|put))?)(?: there)?{_NOW} (?:in|into|to) {_CART}{_NOW}",
        r"what (?:did you|have you) (?:add(?:ed)?|pick(?:ed)?)",
        rf"is there (?:anything|something|food|any food) in {_CART}{_NOW}|is {_CART} empty{_NOW}",
        rf"{_CART} (?:dikhao|dikha do|batao|(?:mein|me) (?:kya(?: kya)?|kuch) hai(?: kya)?)",
    ],
    "total": [
        rf"(?:{_SHOW}|whats |what (?:is|was|will be|would be) )?{_MY}(?:(?:final|grand|full|order|"
        r"cart) )*(?:total|bill)(?: (?:price|cost|amount|bill|kitna (?:hai|hua|hoga)))?"
        rf"(?: (?:of|for) (?:it|this|{_ORDER}))?{_NOW}",
        rf"how much (?:is|was|for|does|did|will|would) (?:it all|everything|all(?: of)? (?:this|"
        rf"that|"
        rf"it)|the whole (?:thing|order)|{_ORDER}|{_CART}|{_MY}total)(?: (?:be|cost|"
        rf"come to))?{_NOW}",
        r"how much (?:is|was|does|did|will|would) (?:it|that|this)(?: (?:cost|be|come to))?|"
        rf"how much is in {_CART}|(?:how much|what) (?:do|will|should|must) (?:i|we)"
        rf"(?: (?:have|need) to)? (?:pay|owe){_NOW}",
        r"(?:total )?kitn[ae](?: (?:paise|paisa|rupaye|ka))?(?: (?:hua|hue|huye|hoga|lagega|"
        r"lagenge|"
        r"bana|dena|dene|hai|hain))+|kitna (?:total|bill)(?: hai| hua)?",
    ],
    "checkout": [
        r"(?:(?:go|proceed)(?: to)? )?(?:the )?check ?out|proceed(?: to (?:pay(?:ment)?|order))?",
        rf"(?:go ahead and |lets |i want to |id like to |im ready to )?(?:(?:place|confirm|book|"
        rf"finish|complete|submit|finali[sz]e) (?:it|this|{_ORDER})|(?:order|buy) (?:it|this|now|"
        r"them|these|all of (?:it|this|them)|everything))",
        r"go ahead and order|(?:im|i am|we are|were) (?:all )?(?:done|ready)"
        r"(?: to order| ordering)?",
        rf"(?:{_FRIEND}|{_ALL}|they|everyones|everybodys|theyre)(?: (?:is|are|has|have|all|now))* "
        rf"(?:done|ready|finished|chosen)(?: (?:choosing|adding|picking|their (?:food|dishes)))?"
        rf"{_YET}",
        r"(?:thats|that is|that will be|thatll be) (?:it|all|everything)(?: (?:for (?:now|today|"
        r"me)|"
        r"i (?:want|need)))?|nothing else|bas(?: itna hi)?|(?:lets )?pay now|send it",
        r"(?:order |place |book |confirm )+(?:kar do|kardo|kar dijiye|karo)",
    ],
    "empty": [
        rf"(?:clear|empty|delete|remove|throw(?: away| out)?|take out|drop) (?:(?:out )?{_CART}|"
        r"(?:everything|it all|all(?: of (?:it|them))?|all (?:the |my )?(?:items|dishes|food))"
        rf"(?: (?:from|in) {_CART})?)(?: out)?",
        rf"{_CART} (?:khali|saaf) (?:karo|kar do|kardo)|sab (?:hata do|hatao|nikal do)",
        r"(?:lets )?start (?:over|again|fresh|from scratch|(?:with )?a (?:new|fresh) (?:cart|"
        r"order))|"
        r"(?:a )?new (?:cart|order)",
    ],
    "others_out": [  # "make the dal two and remove the others"
        r"(?:remove|delete|drop|cancel|take out|clear) (?:all )?(?:of )?(?:the )?"
        r"(?:others?|rest|other (?:dishes|items|things|ones)|everything else)"
        r"|(?:the )?(?:others?|rest) (?:can|should|has to|have to) go|nothing else",
    ],
    "remove": [  # something that is not in the cart, for the rest see _ABOUT
        r"(?:remove|delete|drop|cancel|take out|hata do|hatao) (?:the |my )?(?P<words>[a-z ]+?)"
        rf"(?: from {_CART})?",
        r"(?:take|leave|throw|get) (?:the |my )(?P<words>[a-z ]+?) (?:out|off|away)",
        r"(?P<words>[a-z ]+?) (?:hata do|hatao|nikal do|remove kar do|remove karo)",
    ],
    "menu": [
        rf"{_SHOW}?(?:(?:the|their|its|full|whole|entire) )*menu(?: (?:of|from|"
        rf"at) {_PLACE_THERE})?",
        rf"what(?: else)? (?:do|does) (?:they|{_PLACE_THERE}) (?:have|sell|serve|make|"
        rf"offer)(?: else)?|"
        r"what(?:s| is)(?: else)? on (?:the|their) menu|menu (?:dikhao|batao)",
    ],
    "place": [
        r"(?:who|which (?:restaurant|place|kitchen)) (?:makes?|cooks?|sells?|sends?|is making|is) "
        r"(?:it|this|that)(?: from)?|which (?:restaurant|place|kitchen)",
        r"where (?:is|does) (?:it|this|that) (?:come )?from",
        rf"(?:is|hows|how is|how good is) {_PLACE_THERE}(?: (?:any )?(?:good|ok|okay|nice|open))?",
        rf"{_SHOW}?(?:more )?about {_PLACE_THERE}|(?:whats|what is) (?:the|their) rating",
    ],
    "why": [
        r"why(?: (?:this|that|these|it))?(?: (?:one|dish|place|restaurant))?|why did you (?:pick|"
        r"choose|suggest|recommend|add) (?:it|this|that|these|them)(?: one| dish)?",
    ],
    "open": [
        r"(?:(?:which|what|show me|show|list|see)(?: (?:all|the))* )?(?:restaurants?|places|"
        r"kitchens)"
        r"(?: (?:are|is|do you have|near|nearby|around|open|there|me|here|now|right now|available|"
        r"in my (?:area|city)))*",
        r"what(?: (?:cuisines?|kinds? of food|types? of food|food))(?: (?:do you have|are there|is "
        r"there|can i (?:get|order|have)))?",
    ],
    "best": [
        r"(?:is there )?(?:what|anything|something)(?: else)?(?: (?:that|which))? (?:goes|would go|"
        r"will go|to go)(?: (?:well|good))? (?:with|along with) (?:it|this|that|these|them)|"
        r"(?:and |with |add )?(?:a |some |any )?(?:side(?: dish)?|sides|side dishes)",
        r"(?:what|which(?: one| dish)?) (?:do|would|can|could|should) (?:you|i|we) (?:recommend|"
        r"suggest|pick|choose|eat|order|get|have|try|take)(?: (?:me|for me))?"
        r"(?: (?:today|tonight|here|for (?:breakfast|lunch|dinner)))?",
        r"(?:what(?:s| is)|anything) (?:good|nice|tasty|popular|trending|special|the best)"
        r"(?: (?:here|today|tonight|around here|near me))?",
        r"(?:(?:give|show|tell)(?: me)? |do you have |i need )?(?:(?:some|any|a few|your|the) )*"
        r"(?:recommendations?|suggestions?|ideas|best ?sellers?|top picks)(?: for me)?",
        r"(?:recommend|suggest)(?: me)?(?: (?:something|a dish|some food))?(?: good| nice)?",
        r"(?:show|suggest|recommend)(?: me| us)? (?:something|anything|what you(?:ve| have)"
        r"(?: got)?|(?:(?:some|any|a few|all|the|your|good|nice) )*(?:food|dishes|meals))"
        r"(?: (?:good|nice|tasty|yummy|new|to (?:eat|have|order)|for (?:me|us)))*",
        r"which (?:one )?(?:is|would be) (?:the )?(?:best|better)(?: one)?",
        r"kya (?:khau|khaun|khaye|accha hai|acha hai)|kuch (?:suggest karo|accha batao|acha batao)",
    ],
    "help": [
        r"help(?: me)?|i need help|what (?:all )?can (?:you|i) do(?: here| for me)?|what do you do|"
        r"how (?:does|do) (?:this|it|you|twiggy) work|"
        r"how (?:do|can) i (?:use (?:this|you)|order|start)(?: here| food)?|what can i (?:say|ask)|"
        r"madad|(?:aap|tum) kya (?:kar sakte|karte) ho",
    ],
    "thanks": [
        r"(?:ok |great |cool |nice )?(?:thanks|thank you|thankyou|thx|ty|shukriya|dhanyavaad)"
        r"(?: a lot| so much| very much| genie)?",
        r"great|cool|nice|awesome|good|bye|goodbye|good night|good job|well done|"
        r"you(?:re| are) (?:the best|great|awesome)",
    ],
}
_TIMES = {"double": 2, "twice": 2, "triple": 3}

# --- About dishes in the cart, which have become a # ---

_FROM = rf"(?: (?:from|out of|off|in|on|of) (?:it|here|there|{_CART}|{_ORDER}))?"
_ANY_MORE = r"(?: (?:any ?more|any longer|after all|at all|right now|today|either|too|also))*"
_WRONGLY = r"(?:wrong(?:ly)?|(?:(?:a|an|by|my|in|the) )*(?:mistake|accident|error))"
_I_WANT = (
    r"(?:(?:i|we)(?: only| just| still)? (?:want|need|would like|would want|will have|will take|"
    r"will get)|"
    r"(?:id|ill|well|wed) (?:like|have|take|want|get)|give me|get me|send me|show me|find me|"
    r"make me|let me have|(?:can|could|may) (?:i|we) (?:have|get)|get|give|find|show|suggest|"
    r"how about|what about)"
)
_IS_THERE = r"(?:is there|are there|do (?:you|they|we) have|have you got)"
_TOO = r"(?: (?:to|into|to be|as|for|in|be|up to|down to|only|just))*"
_VERY = r"(?: (?:any|really|very|too|so|that|actually|quite|also|still|a|an|the|bit|little|not))*"
_WHAT_IS = r"(?:whats|what (?:is|are|does|do|was)) "
_TELL = r"(?:(?:can|could) you )?(?:tell|show|give) (?:me|us)"
_FACT = (
    r"(?:(?:price|cost|rate|rating|score|stars?|spice(?: level)?|spiciness|allergens?|"
    r"listed allergens)(?: and )?)+"
)
_MEASURED = (
    r"(?:spicy|hot|mild|teekh[aei]|tikha|expensive|cheap|costly|m[ae]h[ae]?ng[aei]|sast[aei])"
)
_GOOD = (
    r"(?:good|nice|tasty|yummy|great|best|delicious|worth (?:it|the (?:money|price))|popular|"
    r"sweet|sour|big|large|small|filling|heavy|light|oily|creamy|crispy|dry|fresh|soft|healthy|"
    r"okay|ok|enough|accha|acchi|acha|achi)"
)
_OTHER = (
    r"(?:(?:something|anything|some other|any other|another|other|others|a different|different|"
    r"an alternative|alternatives|options?|else|new|dish|dishes|one|ones|thing|food|kuch|aur)"
    r"(?: |$))+"
)
_ABOUT = {
    "less": [
        rf"(?:remove|take (?:away|out|off)|drop|delete|cancel|minus|cut) {_A_NUMBER}{_UNIT}"
        rf"(?: of)? #{_FROM}",
        rf"take {_A_NUMBER}{_UNIT}(?: of)? # (?:out|off|away){_FROM}",
        rf"(?:{_I_WANT} |make it )?(?:{_A_NUMBER} )?(?:less|fewer)(?: of)? #",
        rf"(?:reduce|decrease|lower)(?: (?:the )?(?:quantity|amount|number|count)(?: of| for))? #"
        rf"(?: by {_A_NUMBER})?",
        rf"# (?:(?:{_A_NUMBER}|thoda) )?kam (?:karo|kar do|kardo)",
        rf"{_A_NUMBER}{_UNIT} # (?:less|fewer|kam)",
        rf"# {_A_NUMBER}{_UNIT} (?:less|fewer)",
    ],
    "more": [
        rf"(?:(?:add|{_I_WANT}|order) )?(?:(?:{_A_NUMBER}|an?(?: bit| little)?|some) )?"
        rf"(?:more|extra|additional|"
        rf"another){_UNIT}(?: of)? #(?: (?:too|also|as well))?",
        rf"(?:increase|raise|up|bump up)(?: (?:the )?(?:quantity|amount|number|count)"
        rf"(?: of| for))? #(?: by {_A_NUMBER})?",
        rf"(?:{_A_NUMBER} )?(?:aur|extra|zyada)(?: (?:ek|do))? #(?: (?:do|dena|chahiye|add karo|"
        r"add kar do))?",
        rf"# (?:{_A_NUMBER} )?(?:aur|extra|zyada|more)(?: (?:do|dena|chahiye|add karo|kar do))?",
        rf"{_A_NUMBER}{_UNIT} # (?:more|extra|aur|zyada)",
        r"(?:the )?same again for #",
    ],
    "times": [
        r"(?P<word>double|triple|twice) (?:(?:the )?(?:quantity|amount)(?: of| for) )?#",
        r"(?:make|get|take|have) (?:it |that )?(?P<word>double|triple)(?: (?:for|of))? #",
        r"(?:(?:make|get|take|have) )?# (?:a )?(?P<word>double|triple|twice)",
    ],
    "quantity": [
        rf"(?:make|change|set|keep|update|increase|raise|reduce|decrease|lower|bring|get|take|cut|"
        rf"turn|switch|have)(?: (?:the )?(?:quantity|amount|number|count|portions|plates)"
        rf"(?: of| for))? #(?: (?:quantity|amount|count|portions|plates))?{_TOO} "
        rf"{_TO_A_NUMBER}{_UNIT}",
        rf"(?:make|change|set|do|keep) (?:it|that|them) (?:to )?{_TO_A_NUMBER}{_UNIT}"
        r"(?: (?:for|on))? #",
        rf"(?:(?:{_I_WANT}|order|make|only|just|sirf) )*{_NUMBER}{_UNIT}(?: x)?(?: of)? #"
        r"(?: (?:only|chahiye|do|dena))?",
        rf"#(?: (?:and|make|let|it|that|be|should|x|quantity|to|only|just|i want|i need))* "
        rf"{_TO_A_NUMBER}{_UNIT}(?: (?:times|x|kar do|karo|kardo|chahiye|only))*",
    ],
    "remove": [
        rf"(?:remove|delete|drop|cancel|scrap|ditch|lose|cut|dump|omit|take (?:out|off|away)|"
        rf"throw (?:out|away)|kick out|get rid of|leave out|leave off|hatao|hata do) #{_FROM}",
        rf"(?:take|throw|kick|leave|get|cut|pull|keep) # (?:out|off|away|aside){_FROM}",
        r"# (?:ko )?(?:hata ?o|hata (?:do|dena|dijiye)|nikal ?o|nikal (?:do|dena|dijiye)|"
        r"(?:cancel|remove|delete) (?:karo|kar do|kardo)|rehne (?:do|dena)|chh?od ?o|chh?od do)",
        r"# (?:can|should|has to|must|may) go|(?:i|we) (?:can|could) do without #|"
        r"(?:i|ive|i have)(?: have)? changed my mind (?:about|on) #",
        rf"# (?:is|are|was|were) (?:(?:just|only|added|ordered|there) )*{_WRONGLY}|"
        r"(?:i|we)(?: ve| have| had)?(?: just)? (?:added|ordered|put|took|chose|picked|tapped|"
        rf"clicked)(?: on)? #(?: in(?: there)?)? {_WRONGLY}|# galti se .+|"
        r"(?:i|we) (?:accidentally|mistakenly|wrongly) (?:added|ordered|put|took|chose|picked) #",
        r"# (?:can you |please )?(?:remove|delete|drop|cancel)(?: (?:it|that|this|them|those))?|"
        r"# take (?:it|that|this|them|those) (?:out|off|away)",
    ],
    "keep": [
        r"(?:remove|delete|drop|cancel|take out|clear)(?: (?:everything|all|it all|the rest|else|"
        r"(?:all )?the others?))+(?: (?:except|but|besides|apart from|other than))+(?: for)? #",
        r"everything (?:except|but|besides|apart from|other than)(?: for)? #"
        r"(?: (?:can|should|has to|must) go| out)?",
        r"nothing (?:but|except|other than) #|(?:keep|leave) (?:only|just) #|(?:only|just) keep #|"
        r"(?:make|change) (?:it|that|this|(?:the|my) (?:order|cart)) (?:to )?(?:only|just) #|"
        r"(?:order|get|send|take)(?: me)? (?:only|just) #|(?:order|get|send|take)(?: me)? # only|"
        r"keep # and (?:remove|delete|drop|cancel|take out) "
        r"(?:the rest|the others?|everything else)",
    ],
    "swap": [
        rf"(?:swap|replace|change|exchange|switch|substitute|trade)(?: out)? #"
        rf"(?: (?:for|with|to|by|into))? {_SOME}{_COMPARED}{_ONE}",
        rf"(?:(?:{_I_WANT}|{_IS_THERE}|make|get|can|could)(?: you)?(?: make)? )?"
        r"#(?: (?:is|are|was|be|make (?:it|that|them)|looks?|"
        rf"sounds?|seems?|feels?|might be|may be|would be|will be))? {_SOME}{_COMPARED}{_ONE}"
        r"(?: for (?:me|us)| hai| wal[aei]| chahiye| karo| kar do)*",
        rf"(?:(?:{_I_WANT}|{_IS_THERE}) )?{_SOME}{_COMPARED}{_ONE}"
        r"(?: (?:than|instead of|for|as|in place of))? #",
    ],
    "instead": [
        rf"(?:swap|replace|change|exchange|switch|substitute)(?: out)? #"
        rf"(?: (?:for|with|to|by|into) {_OTHER})?",
        rf"(?:(?:{_I_WANT}|{_IS_THERE}|what|(?:id|i would) (?:prefer|rather have)) )?{_OTHER}"
        rf"(?:{_IS_THERE} |can i have )?(?:instead of|in place of|rather than|than|for|"
        r"to|other than) #",
        rf"(?:instead of|in place of|rather than) # (?:{_I_WANT} )?{_OTHER}",
        r"# (?:badal ?o|badal do|change (?:karo|kar do|kardo))",
    ],
    "size": [
        rf"(?:(?:{_I_WANT}|make|change|turn|upgrade|update|switch|swap|set) )?#{_TOO}"
        rf"(?: (?:a|an|the))?(?: (?:much|bit|little))* {_SIZE}"
        r"(?: (?:one|size|portion|plate|version|serving|chahiye|karo|kar do))*",
        rf"(?:(?:{_I_WANT}|make|order) )?(?:(?:a|an|the) )?(?:(?:much|bit|little) )*{_SIZE}"
        r"(?: (?:portion|plate|size|version|serving))?(?: of)? #",
    ],
    "ask": [  # what the menu says
        rf"(?:{_WHAT_IS}|{_TELL} )?(?:the )?(?:exact )?{_FACT}(?: (?:of|for|on))? #",
        rf"(?:{_WHAT_IS})?# {_FACT}",
        r"(?:how much|what)(?: (?:is|are|does|do|did|was|will|would))* #"
        r"(?: (?:cost|costs|be|come to|priced(?: at)?))?|how is # rated",
        rf"how (?:{_MEASURED}|well rated) (?:is|are|was) #",
        r"(?:which|what)(?: one| dish| of (?:them|these|those))? (?:is|has) #",
        rf"(?:is|are|was) #{_VERY} (?:{_MEASURED}|well rated)(?: for me)?",
        r"# (?:kitn[aei] (?:ka|ki|ke) (?:hai|hain)|kitn[aei] (?:hai|hain)|"
        r"ka (?:price|rate|daam)(?: (?:kya|kitna))?(?: hai)?)|"
        rf"(?:kya )?#{_VERY} {_MEASURED} hai(?: kya)?",
    ],
    "describe": [  # where a model knows more
        rf"{_WHAT_IS}#(?: (?:like|taste like|made (?:of|with|from)|exactly))*",
        rf"{_TELL} (?:(?:something|a bit|a little|all|everything) )*(?:more )?about #|"
        r"(?:more|details?|info(?:rmation)?)(?: (?:about|on|of))? #|(?:describe|explain) #",
        rf"how (?:{_GOOD}) (?:is|are|was) #|hows? (?:is |are |does )?#(?: taste)?",
        rf"(?:is|are|was) #{_VERY} {_GOOD}"
        r"(?: (?:portion|dish|one|choice|for (?:me|one|two|us|one person|two people)))*",
        rf"# (?:kais[aei]|kya) hai|(?:kya )?#{_VERY} {_GOOD} hai(?: kya)?",
    ],
    "why": [
        r"why(?: (?:did you|have you|do you|would you|is|are))?"
        r"(?: (?:pick|picked|choose|chosen|chose|add|added|suggest|recommend|take))? #"
        rf"(?: (?:there|in there|in {_CART}|in {_ORDER}))?",
    ],
}
# "No paneer" is also how people name what they can't eat. So this is only for "the paneer" and
# "kadai paneer", which are dishes.
_ABOUT_A_DEFINITE_ONE = {
    "fine": [
        r"(?:keep|leave) #(?: (?:in|there|as it is|as is))?|(?:i|we) (?:like|love) #|"
        r"dont (?:remove|delete|drop|touch|change|take(?: out)?) #(?: (?:out|away|off))?|"
        r"(?:(?:i|we)(?: still)? (?:want|need|would like|will have|will take)|(?:id|wed) like|"
        r"(?:ill|well) (?:have|take)) #|"
        r"# (?:is|are|looks?) (?:fine|good|ok|okay|perfect|great|right|nice)|"
        r"# (?:can|should|may) stay|# (?:theek|thik|sahi) hai",
    ],
    "remove": [
        r"(?:no|not|neither|without|minus|skip|exclude|avoid|forget(?: about)?) "
        rf"#{_FROM}{_ANY_MORE}",
        r"(?:(?:i|we)(?: really| actually)? )?(?:dont|do not|didnt|did not|no longer|wont|will not)"
        r"(?: really| actually)? (?:want|need|like|fancy|feel like|require|ask for|order)"
        rf"(?: to (?:have|eat|order))? #{_FROM}{_ANY_MORE}",
        r"#(?: (?:nahi|nahin|nai|mat))+(?: (?:chahiye|do|dena|bhejo|bhejna|dalo|karo|mangta))?|"
        r"# (?:is|are) not (?:needed|necessary|wanted|required)",
    ],
    "keep": [
        r"(?:(?:i|we) (?:only|just) (?:want|need)|(?:i|we) (?:want|need) (?:only|just)|"
        r"(?:only|just|sirf|bas)(?: (?:want|order|get|send))?) #",
        r"# (?:only|alone|hi)(?: chahiye)?",
    ],
    "more": [rf"(?:also )?add (?:an? |{_NUMBER}{_UNIT}(?: of)? )?#(?: (?:too|also|as well))?"],
}
_ONLY_A_NAME = {"name": [r"(?<!\bno )(?<!\bnahi )#"]}

# "Which one shall I add?"
_TAKES = (
    r"(?:(?:also|just|only|sirf|bas) )?(?:(?:add|order|get|take|pick|choose|select|have|give me|"
    r"get me|(?:lets )?go (?:with|for)|let me have|(?:can|could|may) (?:i|we) (?:have|get)|"
    r"(?:i|we)(?: only| just| still)? (?:want|need|would like|like|prefer|(?:will )?(?:have|take|"
    r"go (?:with|for)))|(?:id|ill|well|wed) (?:like|have|take|want|get|prefer|go (?:with|for))) )?"
)
_TO_THE_CART = r"(?: (?:to (?:the |my )?cart|too|also|as well|only|bhi|chahiye|de ?do|do|dena))*"
_ABOUT_A_CARD = {
    "pick": [
        rf"{_TAKES}(?:(?:{_NUMBER}{_UNIT}(?: x)?(?: of)?|an?) )?#{_TO_THE_CART}",
        rf"(?:make (?:it )?)?{_TAKES}#(?: (?:x|times|to))? {_NUMBER}{_UNIT}{_TO_THE_CART}",
        r"# (?:is|are|looks?|sounds?|seems?) (?:fine|good|ok|okay|perfect|great|right|nice)|"
        r"# (?:theek|thik|sahi) hai",
    ],
    "ask": [r"which (?:one |dish )?has #"],
    "narrow": [  # "not the first one", "the second one is too spicy"
        r"(?:no|not|nahi|skip|without|except|anything but|forget) #",
        r"(?:(?:i|we)(?: really| actually)? )?(?:dont|do not|didnt|did not|wont)"
        r"(?: really| actually)? (?:want|need|like|fancy|feel like)(?: to (?:have|eat|order))? #",
        r"# (?:nahi|nahin|nai|mat)(?: chahiye)?",
        rf"#(?: (?:is|are|looks?|sounds?|seems?|might be|would be))? {_SOME}{_COMPARED}{_ONE}"
        r"(?: for (?:me|us)| hai)?",
        rf"(?:(?:{_I_WANT}|{_IS_THERE}) )?{_SOME}{_COMPARED}{_ONE} than #",
    ],
    "describe": [r"(?:show me|what about|how about|hows about|and) #"],
}


_BECAUSE = (
    r"(?:because|coz|cuz|kyunki|so that|so(?= (?:the|we|they|my)\b)|"
    r"(?:as|since)(?= (?:i|im|i'm|we|were|we're|it|its|it's|my|they)\b))"
)
_BETWEEN = re.compile(
    # No comma as in "1,500", and "because" is part of the reason that it begins.
    rf"[;&+\n]|[,.](?!\d)|(?<!\d)[,.]|\b(?:and|aur|but|then|lekin|phir|also)\b|\s(?={_BECAUSE}\b)",
    re.IGNORECASE,
)
_NEXT_IN_A_LIST = re.compile(
    r"(?<=[a-z])(?<! for)(?<! in)(?<! under)(?<! within)(?<! below) "
    rf"(?=(?:\d{{1,2}}|{'|'.join(NUMBERS)}) (?!of\b|and\b|please\b|more\b)[a-z])",
    re.IGNORECASE,
)
_NEXT_VERB = re.compile(
    r"(?<=\w) (?=(?P<so>so )?(?:remove|delete|drop|cancel|add|make|change|swap|replace|take|put|"
    r"keep|get|give|show|find|i (?:want|need|dont|don't)|"
    rf"order (?:an?|the|it|this|that|some|me|us|\d+|{'|'.join(NUMBERS)}))\b)",  # "the upma order"
    re.IGNORECASE,
)
_NEXT_AMOUNT = re.compile(r"\b(\w+) (?:more|less|fewer|extra|another) (?=(\w+))", re.IGNORECASE)
# A sentence can end with one of these, and nobody says "it" before the verb that it belongs to.
_ENDS = {
    *("it", "that", "them", "those", "out", "off", "away", "less", "more", "only", "too", "now"),
    *("spicy", "hot", "mild", "expensive", "costly", "needed", *SIZES),
}
_SAYS_NOTHING = re.compile(rf"{_BEFORE}(?:thanks|thank you|please|ok|okay|yes|no|now)?{_AFTER}|")
_LOOSE_ENDS = re.compile(rf"^(?:\s|{_BETWEEN.pattern})+|(?:\s|{_BETWEEN.pattern})+$", re.IGNORECASE)
IS_A_REASON = re.compile(rf"\W*{_BECAUSE}\b", re.IGNORECASE)
ABOUT_IT = re.compile(r"\b(?:it|that|this|them|those|they)(?:['’]?(?:s|re))?\b", re.IGNORECASE)
STATES = re.compile(  # "it is too spicy", "the dal was cold", "we don't need it"
    rf"{_BEFORE}(?:(?:#|it|its|they|theyre|this|that|thats|these|those)"
    r"(?: (?:is|are|was|were|has|have|had|contains?|looks?|tastes?|seems?|sounds?|feels?|smells?|"
    r"doesnt|dont|isnt|arent|wont|didnt))?|"
    r"(?:i|we|he|she|they|nobody|no one|everyone|my \w+|the kids)(?: really| just| all| also)*"
    r" (?:dont|doesnt|cant|wont|hated?|dislikes?|never|liked?|loved?|enjoyed))\b(?!$)"
)
ASKS_FOR = re.compile(rf"\b{_I_WANT}\b", re.IGNORECASE)
CHANGES_IT = re.compile(
    rf"{_BEFORE}(?:make|change|set|keep|update|increase|raise|reduce|decrease|lower|bring|cut|"
    r"turn|swap|replace|exchange|switch|substitute|trade|double|triple)\b"
)


@cache
def _patterns(about: str = "") -> list[tuple[str, re.Pattern]]:
    sentences = {
        "": [_SENTENCES],
        "dishes": [_ABOUT, _ONLY_A_NAME],
        "definite": [_ABOUT, _ABOUT_A_DEFINITE_ONE, _ONLY_A_NAME],
        "cards": [_ABOUT_A_CARD, {kind: _ABOUT[kind] for kind in ("ask", "describe", "why")}],
    }
    return [
        (kind, re.compile(rf"{_BEFORE}(?:{sentence}){_AFTER}"))
        for part in sentences[about]
        for kind, them in part.items()
        for sentence in them
    ]


@cache
def words() -> frozenset[str]:
    """What such sentences are made of. "Price" is no misspelt rice."""
    said = [p.pattern for about in ("", "definite") for _, p in _patterns(about)]
    return SMALL_TALK | frozenset(re.findall(r"[a-z]{4,}", " ".join(said)))


def read_command(text: str, *, choosing: bool = False, ordering: bool = False) -> Command | None:
    """`choosing` is for a reply to "Which one?", where a bare "2" means the second one.
    `ordering` is for one to "Shall I place this order?", where it means two of it."""
    text = clean(text)
    if choosing and text in _UP_TO_SIX:
        return Command("pick", number=_UP_TO_SIX[text])
    if ordering and (m := re.fullmatch(rf"{_BEFORE}{_NUMBER}{_UNIT}{_AFTER}", text)):
        return Command("quantity", _as_number(m["number"]))
    return _first_that_fits(text, _patterns())


def portions_of_it(text: str) -> int | None:
    """2 for "yes, but two" and "add 2 of them", in reply to "Shall I add it?"."""
    i_want = rf"(?:(?:sure|add|make {_IT}(?: to)?|only|{_I_WANT}) )*(?:a )?"
    of_it = r"(?: of (?:it|them|that|those|these))?"
    is_enough = r"(?: (?:is|are|will be|would be) (?:enough|fine|good|okay|ok|plenty))?"
    said = rf"{_BEFORE}{i_want}{_TO_A_NUMBER}{_UNIT}{of_it}{is_enough}{_AFTER}"
    found = re.fullmatch(said, clean(text))
    return _as_number(found["number"]) if found else None


def read_about(sentence: str, is_definite: bool, is_card: bool = False) -> Command | None:
    """What they want with a dish in their cart, or on the screen, which is a # in the sentence."""
    if "#" not in sentence:
        return None
    about = "cards" if is_card else "definite" if is_definite else "dishes"
    return _first_that_fits(sentence, _patterns(about))


def _first_that_fits(text: str, patterns: list[tuple[str, re.Pattern]]) -> Command | None:
    for kind, pattern in patterns:
        if m := pattern.fullmatch(text):
            found = m.groupdict()
            if found.get("place"):
                number = _place(found)
            elif found.get("number"):
                number = _as_number(found["number"])
            else:
                number = _TIMES.get(found.get("word") or "", 0)
            return Command(kind, number, SIZES.get(found.get("size")) or found.get("words") or "")
    return None


class Part(NamedTuple):
    """A piece of a message, and where it stands."""

    text: str
    start: int
    stop: int


def parts(text: str, foods: Container[str] = ()) -> list[Part]:
    """ "Take the dal out, please, and make the paneer two" has two parts that say something.
    Phones write down no comma, so "remove the dal make the paneer two" has two as well, if
    `foods` has "dal"."""
    cuts = [found.span() for found in _BETWEEN.finditer(text)]
    if first := re.match(rf"\W*{_BEFORE}(?:{_I_WANT} )?{_A_NUMBER}\b", text, re.IGNORECASE):
        cuts += [found.span() for found in _NEXT_IN_A_LIST.finditer(text, first.end())]
    for found in _NEXT_VERB.finditer(text):
        [*_, word] = tokens(text[: found.start()]) or [""]
        if found["so"] or word in foods or word in NUMBERS or word.isdigit() or word in _ENDS:
            cuts.append(found.span())
    for found in _NEXT_AMOUNT.finditer(text):  # "more dal less rice"
        if all(word in foods for word in tokens(f"{found[1]} {found[2]}")):
            cuts.append((found.end(1), found.end(1) + 1))
    parts, start = [], 0
    for cut, end in [*sorted(cuts), (len(text), len(text))]:
        if cut >= start and not _SAYS_NOTHING.fullmatch(clean(text[start:cut])):
            parts.append(Part(text[start:cut], start, cut))
        start = max(start, end)
    return parts


def without(text: str, done: Iterable[Part]) -> str:
    """What is left of a message after some of its parts."""
    for part in sorted(done, key=lambda part: part.start, reverse=True):
        text = f"{text[: part.start]} {text[part.stop :]}"
    text = _LOOSE_ENDS.sub("", text)
    return "" if _SAYS_NOTHING.fullmatch(clean(text)) else text


def _as_number(word: str) -> int:
    return 0 if word == "zero" else NUMBERS.get(word) or int(word)


# --- One of several ---

# "The last one" and "option 2", but not "my last order".
_WHICH_ONE = re.compile(
    rf"\b(?:the |my )?{_PLACE}\b(?(digit)|(?(word)|"
    r"(?: (?:one|option|dish|item|meal|card|wal[ai]|waal[ai])\b|"
    r"(?= (?:out|off|away|to|from|is|\d)\b)|(?=(?: and| aur)* #)|(?=\W*$))))",
    re.IGNORECASE,
)
_CHOOSING = (
    r"\b(?:the|that|this|one|with|from|it|its|is|i|id|ill|like|want|take|have|get|give|add|me|just|"
    r"only|mean|meant|please|pls|plz|genie|to|my|cart|order|wala|waala|wali|waali|chahiye)\b"
)


def which_one(text: str, it: str = "it") -> tuple[int, str]:
    """2 for "is there egg in the second one?", and the question with `it` instead. 0 if it's
    about all of them, and -1 for the last."""
    found = _WHICH_ONE.search(text)
    if not found:
        return 0, text
    return _place(found.groupdict()), f"{text[: found.start()]}{it}{text[found.end() :]}"


def _place(found: dict[str, str | None]) -> int:
    counted = found["digit"] or found["word"]
    return _UP_TO_SIX[counted.lower()] if counted else _PLACES[(found["place"] or "").lower()]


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
    return set(tokens(re.sub(_CHOOSING, " ", clean(text)))) if "?" not in text else set()
