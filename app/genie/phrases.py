"""Sentences with only one meaning: "make it two", "where is my order", "what's the total".

They need no model, so the most common replies are instant and always right. A pattern has to match
the whole message: "make it two and add a coke" is more than that. Hindi gets here in Latin
letters, see app/core/hindi.py.
"""

import re
from functools import cache
from typing import NamedTuple

from app.core.wishes import NUMBERS, tokens


class Command(NamedTuple):
    kind: str
    number: int = 0
    words: str = ""


def clean(text: str) -> str:
    """Lowercase words with single spaces. A thumbs up becomes "yes"."""
    text = re.sub(r"[👍👌✅]", " yes ", re.sub(r"[👎❌]", " no ", text.lower()))
    text = re.sub(r"['’]", "", text)
    text = re.sub(r"[^\w\s₹]|_", " ", text)
    return " ".join(text.split())


# --- The parts ---

_PLACES = {
    **{"first": 1, "1st": 1, "pehla": 1, "second": 2, "2nd": 2, "dusra": 2, "doosra": 2},
    **{"third": 3, "3rd": 3, "teesra": 3, "fourth": 4, "4th": 4, "fifth": 5, "5th": 5},
    **{"sixth": 6, "6th": 6, "last": -1},
}
_A_NUMBER = rf"(?P<number>\d{{1,3}}|{'|'.join(NUMBERS)})"
_NUMBER = rf"(?:a )?{_A_NUMBER}(?: of)?"
_UP_TO_SIX = {word: n for word, n in NUMBERS.items() if n <= 6} | {str(n): n for n in range(1, 7)}
_PLACE = (  # "no one" is not number one
    rf"(?P<place>{'|'.join(_PLACES)}|no (?P<digit>[1-6])|"
    rf"(?:number |option )(?P<word>{'|'.join(_UP_TO_SIX)}))"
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

_SOME = r"(?:(?:something|some other dish|one|an?|the) )?(?:(?:a )?(?:bit|little|lot|way|much) )*"
_COMPARED = (
    r"(?:less spicy|milder|not (?:so|as|that|too) spicy|spicier|more spicy|hotter|cheaper|"
    r"less expensive|too (?:spicy|hot|expensive|costly|pricey))"
)
_ONE = r"(?: (?:one|dish|option|version|thing|food))?"
SIZES = {
    **{"large": "large", "larger": "large", "big": "large", "bigger": "large"},
    **{"small": "regular", "smaller": "regular", "regular": "regular", "normal": "regular"},
    **{"medium": "regular", "combo": "combo", "special": "special"},
}
_SIZE = rf"(?P<size>{'|'.join(SIZES)})"
# Something in the cart, which `commands.run` looks for there. In "change the dosa to a milder one"
# there is no number.
_A_DISH = r"(?P<words>(?!(?:it|that|this|them|me|us) )(?:(?!\b(?:to|and|for|with)\b)[a-z ])+?)"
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
        rf"(?:make|change|set|keep) {_IT}(?: to)? {_NUMBER}{_UNIT}",
        rf"{_NUMBER}{_UNIT} (?:kar (?:do|dena|dijiye)|kardo)",
        rf"(?:i want |i need |give me |get )?{_NUMBER}{_UNIT} of (?:it|that|them|these|those)",
        rf"(?:just|only|sirf) {_NUMBER}{_UNIT}(?: (?:of (?:it|them)|chahiye))?",
        rf"(?:make|change|set|keep) (?:the |my )?{_A_DISH}(?: to)? {_NUMBER}{_UNIT}",
    ],
    "more": [
        rf"(?:add |get |i want |give me )?{_A_NUMBER} (?:more|extra){_UNIT}"
        r"(?: of (?:it|that|them|those))?",
        r"(?:add )?another(?: one)?(?! instead)",
        r"ek aur(?: do| chahiye)?",
        rf"(?:add |get |i want |give me )?(?:{_A_NUMBER} (?:more|extra)|another(?! one\b))"
        rf"{_UNIT}(?: of (?:the|my|those|these))? {_A_DISH}",
    ],
    "less": [
        rf"{_A_NUMBER}{_UNIT} (?:less|fewer)|ek kam(?: kar do| karo)?",
        rf"(?:remove|take (?:away|out|off)|drop|minus) {_A_NUMBER}{_UNIT}"
        r"(?: of (?:it|them|those|these))?",
        rf"{_A_NUMBER} (?:less|fewer) {_A_DISH}",
        rf"take {_A_NUMBER} (?:away|out|off)",
        rf"(?:remove|take (?:away|out|off)|drop|minus) {_A_NUMBER}{_UNIT}(?: of)?"
        rf"(?: (?:the|my|these|those))? {_A_DISH}",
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
        rf"(?:swap|replace|change|exchange|switch)(?: out)? (?:the |my )?[a-z ]+? "
        rf"(?:for|with|to|by) {_SOME}{_COMPARED}{_ONE}",
        r"(?:(?:make|get|give|find|show|choose|pick|suggest|want|need|prefer|i want|i need|id like|"
        rf"id prefer|i prefer)(?: me)?(?: {_IT})? )?{_SOME}{_COMPARED}{_ONE}",
        rf"(?:{_IT}|its|thats|the food|food)(?: is| was| looks| sounds| seems)? {_SOME}{_COMPARED}"
        r"(?: for (?:me|us))?",
    ],
    "size": [
        r"(?:(?:make|change|turn) (?:it|that|(?:the |my )?[a-z ]+?)(?: (?:to|into))? |i want |"
        r"i would like |id like |give me |get me |can i (?:get|have) |do they have )?"
        r"(?:(?:a|an|the) )?(?:much )?"
        rf"{_SIZE}(?: (?:one|portion|size|plate|version|serving))?",
    ],
    "others": [
        r"(?:(?:show|give|find|get|suggest)(?: me)? |i want |id like )?"
        r"(?:something|anything) (?:else|different)",
        r"(?:(?:show|give|suggest)(?: me)? |see )?(?:some |any |the )?(?:other|more|different) "
        r"(?:options?|choices|ones|dishes|suggestions|ideas)",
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
    "track": [
        rf"(?:where is|wheres|track|show|check) {_ORDER}(?: status)?|track it",
        rf"where(?:s| is)(?: my| the)? (?:it|delivery (?:guy|boy|person|man|partner|agent)|rider|"
        rf"driver|courier){_NOW}",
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
    "remove": [
        r"(?:remove|delete|drop|cancel|take out|hata do|hatao) (?:the |my )?(?P<words>[a-z ]+?)"
        r"(?: from (?:the |my )?cart)?",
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


@cache
def _patterns() -> list[tuple[str, re.Pattern]]:
    return [
        (kind, re.compile(rf"{_BEFORE}(?:{sentence}){_AFTER}"))
        for kind, sentences in _SENTENCES.items()
        for sentence in sentences
    ]


def read_command(text: str, *, choosing: bool = False, ordering: bool = False) -> Command | None:
    """`choosing` is for a reply to "Which one?", where a bare "2" means the second one.
    `ordering` is for one to "Shall I place this order?", where it means two of it."""
    text = clean(text)
    if choosing and text in _UP_TO_SIX:
        return Command("pick", number=_UP_TO_SIX[text])
    if ordering and (m := re.fullmatch(rf"{_BEFORE}{_NUMBER}{_UNIT}{_AFTER}", text)):
        return Command("quantity", _as_number(m["number"]))
    for kind, pattern in _patterns():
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


def _as_number(word: str) -> int:
    return NUMBERS.get(word) or int(word)


# --- One of several ---

# "The last one" and "option 2", but not "my last order".
_WHICH_ONE = re.compile(
    rf"\b(?:the )?{_PLACE}\b"
    r"(?(digit)|(?(word)|(?: (?:one|option|dish|meal|card|wala|waala)\b|(?=\W*$))))",
    re.IGNORECASE,
)
_CHOOSING = (
    r"\b(?:the|that|this|one|with|from|it|its|is|i|id|ill|like|want|take|have|get|give|add|me|just|"
    r"only|mean|meant|please|pls|plz|genie|to|my|cart|order|wala|waala|wali|waali|chahiye)\b"
)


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
