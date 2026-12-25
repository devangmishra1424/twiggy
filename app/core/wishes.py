"""Turns everyday words into filters: "spicy veg under 300 in 30 min, no peanuts".

This is plain pattern matching, with no AI model, so it is instant, free and predictable. Three
places use it: the query of search_restaurants, the search box in the web app, and Genie when no
model is available.

It works in steps, and each step removes the words it has understood: time, rating, price, diet,
weather, spice, order. On the way, every kind of "no" becomes the same word. What is left is food.

It never guesses about safety. If someone says "no sesame" and no menu mentions sesame, the word
ends up in `cannot_check`. If it can't tell whether "peanuts give me hives" is a wish or an allergy,
the word ends up in `unsure`. The caller has to pass both on.
"""

import re
from collections.abc import Iterator
from difflib import get_close_matches
from functools import lru_cache
from typing import Literal

from pydantic import BaseModel

from app.core import diet, moods
from app.core.small_talk import SMALL_TALK, TASTES, UNSTATED
from app.core.views import rupees

SortBy = Literal["recommended", "rating", "eta", "price"]

_SPELLINGS = {
    "biriyani": "biryani", "briyani": "biryani", "biriani": "biryani", "panneer": "paneer",
    "dosai": "dosa", "idly": "idli", "wada": "vada", "chhole": "chole", "choley": "chole",
    "chilly": "chilli", "chili": "chilli", "chow": "noodle", "chowmein": "noodle",
    "shrimp": "prawn", "jhinga": "prawn", "murgh": "chicken", "murgi": "chicken",
    "chiken": "chicken", "lamb": "mutton", "goat": "mutton", "gosht": "mutton",
    "machli": "fish", "machhi": "fish", "machhli": "fish", "macchi": "fish", "macchli": "fish",
    "murga": "chicken", "murg": "chicken", "kekda": "crab", "anda": "egg", "chawal": "rice",
    "golgappa": "pani", "daal": "dal", "potato": "aloo", "pyaaz": "onion", "pyaz": "onion",
    "pyaj": "onion", "lahsun": "garlic", "lehsun": "garlic", "lasun": "garlic",
    "halka": "light", "halki": "light", "mitha": "meetha", "meethi": "meetha",
}  # fmt: skip
# Words that mean a cuisine even though no dish name contains them.
_CUISINE_WORDS = {
    "South Indian": "tiffin udupi",
    "North Indian": "punjabi mughlai sabzi sabji",
    "Chinese": "indochinese",
    "Street Food": "chaat snack",
    "Desserts": "dessert sweet mithai meetha",
    "Healthy": "light fitness",
    "Seafood": "coastal",
}
# The same for single dishes, by a word of their name. Not every city has a Healthy kitchen or a
# Street Food one, but an idli is light and a vada is a snack anywhere.
_DISH_WORDS = {"idli": "light", "upma": "light", "vada": "snack"}
_FILLER = set(
    """
    a an the and of to in on at for from with by near nearby me my i im ive we us our you your
    he him his she her them their mine every other others both neither ever never again soon
    always often usually sometimes definitely totally completely strictly absolutely even will
    might because since while though although however lot lots bit little sort most least
    it its is are am be was been that this these those some something anything everything any
    all one who how so too also ok okay hey hi hello yes do does did what which where when there
    here if then than as per about around between total overall bill each above more over less
    order get give want need like love would could should can may please pls plz just really very
    show find search have has had having eat eating feel feeling think know tell let bring send
    list see try food dish meal item cuisine thing stuff kind type option choice idea
    lunch dinner breakfast brunch supper today tonight tomorrow now later morning evening night
    good nice tasty yummy delicious great amazing decent fresh hungry craving mood fine sure
    recommend recommended suggest suggestion whatever surprise they arrive arrives arriving
    deliver delivered delivery come reach within under up maximum minimum home office house party
    friend family people person guest kid child wife husband mom dad friendly mother father parent
    brother sister son daughter team colleague partner
    restaurant place shop kitchen outlet joint menu open closed available address city area
    only choose mind user customer whole level eta time meri mera hum law
    contain contains containing include including made product products severe severely serious bad
    supposed able allowed got maybe instead else yesterday starving cold rain raining rainy day
    make add put out but two three four five six seven eight nine ten couple few dozen plate portion
    serving serve piece size thank thanks preference problem rush free rupee price cost money
    range value worth pack course main dont doesnt shouldnt care matter must nothing whichever
    spend pay extra keep way btw x qty quantity pc nos flat room floor sector block gate table
    street road year old hour day week month either
    actually another much many different new why genie twiggy swap replace switch exchange change
    mujhe hume kuch koi chahiye khana khane khao ka ki ke ko hai hain ho hoga mein se wala wali
    wale bhai yaar aur dena dedo do mangwa mangwao mangao mangwana mangwani karo kar bhejo bhej
    accha acha achha badhiya batao dikhao tak neeche lekin abhi aaj
    oh ah um uh hmm wait sorry oops forgot forget mention mentioned said btw anyway moment
    bhook lagi lag rahi chalega milega sab hoon hu hun sirf ek sa si bas mere liye ji
    khaana khaane khaani khani khate khata khati kha khaya cheez cheezein cheezen chiz
    bhi ye yeh yah wo woh aap tum isme ismein usme iski iska iske kisi kis
    """.split()
)
_OR = {"or", "ya", "/"}
_JOINERS = {"and", "aur", "plus", "&", "+", "nor", "n", *_OR}
# In "no peanuts and a dosa" or "no peanuts and 2 dosas", the dosa is a wish.
_ONE_MORE = {"a", "an", "some", "something", "kuch", "ek", "koi"}
# In "allergic to nuts and want a dessert", the "no" ends here.
_WISH_AGAIN = {
    *("want", "need", "give", "show", "find", "get", "like", "love", "order", "craving"),
    *("suggest", "recommend", "bring", "send", "chahiye"),
}

NUMBERS = {
    **{"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8},
    **{"nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "dozen": 12, "couple": 2},
    **{"ek": 1, "do": 2, "teen": 3, "char": 4, "paanch": 5, "panch": 5},
}
# In "flat 12", "at 8" and "2 hours", the number does not count portions.
_NO_COUNT_AFTER = set(
    """
    in at by after before around than under over flat house room floor sector block gate table
    number option street road phase pin till until since
    """.split()
)
_NO_COUNT_BEFORE = set(
    """
    hour hr day week month year km kg g gm gram ml litre cal kcal calorie percent star time am pm
    rs rupee th nd rd course
    """.split()
)
# "Bhej do" is "send it", and "do dosa bhej do" is two dosas.
_VERB_BEFORE_DO = set(
    """
    de kar bhej bhijwa bhejwa khila khilwa pila mangwa manga laga lagwa hata bana banwa bata
    dikha rakh nikal karwa chhod la
    """.split()
)
_PORTION = {"plate", "portion", "piece", "serving", "pc", "x"}
PEOPLE = {
    *("people", "person", "guest", "pax", "friend", "kid", "adult", "member"),
    *("log", "logo", "logon", "dost", "doston", "jan", "jane"),
}
# "Me, my wife and two kids" are four people, and so is "with my wife and two kids".
RELATIVE = (
    r"(?:friend|partner|wife|husband|boyfriend|girlfriend|mom|mum|mother|dad|father|brother|sister|"
    r"son|daughter|kid|child|parent|cousin|aunt|uncle|grandma|grandpa|grandmother|grandfather|"
    r"colleague|"
    r"roommate|flatmate|neighbou?r|guest|dost|biwi|pati|maa|papa|bhai|behen|beta|beti)"
)
_COUNTED = rf"\b(?:\d{{1,2}}|both|{'|'.join(NUMBERS)})\b"
_MY = r"(?:my|our|an?|mere|meri|mera)"
_THEM = (
    rf"(?:{_COUNTED} of )?(?:{_MY} )?(?:{_COUNTED} )?(?:(?:best|good|little|small) )?"
    rf"{RELATIVE}(?:s|ren)?(?: in law)?\b"
)
ONE_OF_US = rf"(?:{_THEM}|(?:me|i|myself|main|mai|mere)\b)"
# Speech recognition leaves the commas out: "for me my wife and 2 kids".
AND_ALSO = rf"(?: ?, and | ?, ?| and | & | aur | with | (?={_MY} |{_COUNTED} ))"
_SOME = rf"(?:{ONE_OF_US}|{_COUNTED} (?:adults?|people|persons?|members?|pax|log)\b)"
_COMPANY = re.compile(
    rf"\b(?:(?:all|the) )*{_COUNTED} of us\b|\bus {_COUNTED}|"
    # But "eggs don't agree with my son" doesn't say who eats, and "my wife wants" is a new thought.
    rf"(?:\b(?<!agree )(?<!agrees )(?<!well )(?<!ok )(?<!okay )(?<!fine )with {_THEM}|"
    rf"\b{_SOME}{AND_ALSO}{_SOME})(?:{AND_ALSO}{_SOME})*"
    r"(?! (?:wants|needs|is|has|likes|loves|hates|prefers|eats|does(?:nt)?)\b)"
)
_MONEY = r"(?:₹|rs\.?|inr|rupees?|rupaye?|bucks|/-)"
_BEFORE_LIMIT = r"(?:under|below|less than|within|up ?to|max(?:imum)?|at most|budget)"
_AFTER_LIMIT = r"(?:ke andar|se kam|ke neeche|tak|max|(?:or|and) (?:less|below|under|lower)|only)"
_OTHER_UNITS = r"(?:k?cal|gra?m|gm|ml|kg|km|people|person|guest|pax|piece|plate|portion)"
_SPICY = (
    r"(?:spic(?:y|es?|ed|ier|iest)|hot(?:ter|test)?(?! (?:chocolate|coffee|tea|milk))|"
    r"te+kh\w*|tikh\w*|chatpat\w*|mirchi?|masaledar)"
)
_VEG = r"(?:vegetarians?|veggies?|veg|shakahari)"
_MEAT = r"(?:non ?veg(?:etarian|gie)?s?|meats?|meaty|maan?s(?: (?:aur |ya )?mac+hh?l?i)?)"
_NOT = r"(?:not|(?:can|is|are|do|does|should|must|wo|would|could)(?: ?not|nt)|cant)"
_DISLIKES = (
    r"(?:have|eat|want|like|take|need|prefer|contain|include|use|add|put|made with|handle|stand|"
    r"do(?: well (?:with|on))?|"
    r"stomach|tolerate|digest|touch|a (?:big |huge )?fan of)"
)
# "No" in front of these rules nothing out.
_HARMLESS_NO = (
    r"\b(?:(?:no (?:problem|trouble|issue)s?|fine|ok(?:ay)?) with|"
    r"\w+ (?:se|ki) (?:koi )?(?:allergy|problem|dikk?at) nahin?|"
    r"(?:not|never|no longer) allergic to|"
    r"(?:dont|do not) (?:know|mind|care)|cant wait|wouldnt (?:mind|say no to)|why (?:dont|not)|"
    r"(?:dont|cant|wont) (?:you|we) (?:have|sell|serve|get|order)|"
    r"without (?:(?:a|any|my|the|further|another) )*"
    r"(?:asking|waiting|confirm\w*|yes|ok|permission|approval|questions?|delay)|"
    r"dont (?:ask|wait)|"
    r"no (?:idea|clue|doubt|worry|worries|rush|hurry|limit|delays?|need to (?:ask|confirm|wait)|"
    r"(?:problem|issue|preference|restriction|question|confirmation|allergy|allergie)s?)|"
    r"(?:handle|support|manage|check|filter|respect|deal with|cater (?:to|for)|work with|"
    r"know about|info(?:rmation)? (?:on|about|for)) (?:(?:any|all|my|our|food|the|for) )*"
    r"allerg(?:y|ies|ens?)(?! (?:to|like|such as|against|from)\b))\b"
)
_ILL = (
    r"(?:sick|ill|unwell|hives|rash\w*|itch\w*|reactions?|cramps?|vomit\w*|nause\w*|swell\w*|"
    r"trouble|problems?|issues?|allerg\w*|aches?|pain|bloated|acidity)"
)
_ILL_IN_HINDI = (
    r"(?:problem|dikk?at|takle+f|taklif|pareshani|ulti(?:yan)?|dard|khujl?i|reaction|gas|acidity|"
    r"bima+r|(?:pet|tabiya+t|gala|saans|muh) (?:\w+ )?"
    r"(?:kharab|dard|phoo?l\w*|soo?j\w*|jal\w*|band|bigad\w*))"
)
_SOMEONE_IN_HINDI = (
    r"(?:(?:mujh?ko|mujhe|muje|me(?:re)?ko|mer[aei]|hame?i?n|hume|humko|us(?:ko|e)|un(?:ko|he)|"
    r"\w+ ko|bhi|bahut|bohot|tho+d[aei]|kaafi|severe|serious|food) ){0,3}"
)
# Every way to say no, before the word ("without egg") or after it ("egg nahi", "egg free").
_NO_BEFORE = (
    r"\b(?:non|without|avoid(?:ing)?|minus|sans|skip|except|excluding|hates?|dislikes?|zero|"
    r"neither|no way|no fan of|no need (?:for|of|to (?:add|put))|(?:im|am) off|"
    r"(?:gave|given|giving) up|"
    r"(?:swell|break out|itch|throw up|die|"
    rf"(?:get|fall|feel)s? (?:(?:an?|really|very|so|bad|terrible|severe|allergic) )*{_ILL})"
    r"(?: up)? (?:from|with|(?:after|by) (?:eating|having|touching)|"
    r"(?:if|when(?:ever)?|every time) (?:i|he|she|they|we) (?:eat|have|touch)s?)|"
    r"bina|(?:anything|everything|all) but|other than|apart from|instead of|none of|"
    r"free (?:of|from)|hold the|leave (?:out|off)|cut (?:out|the)|drop the|remove|ditch|omit|"
    r"exclude|get rid of|take (?:out|off) (?:the|any\w*|all)(?: with)?|(?:hata|nikal) do|"
    r"(?:stay|keep) away from|steer clear of|unable to eat|(?:problem|trouble|issue)s? with|"
    r"react\w*(?: \w+)? (?:to|from)|(?:anaphyla|sensitiv)\w* to|"
    r"nothing(?! but)(?: with| containing| having| that (?:has|have|contains?))?|"
    r"(?:never|dont|do not|must not)(?: ever)? "
    r"(?:give|send|get|bring|serve|suggest|recommend|show|order)(?: (?:me|us|him|her|them))?|"
    rf"never|{_NOT} {_DISLIKES}|not|(?:allerg|intoleran)\w*(?: to)?)\b"
)
_REALLY = (
    r"(?:(?:both|all|also|always|often|usually|sometimes|really|definitely|totally|completely|"
    r"strictly|absolutely|just|even|very|so|too|will|would|can|could|may|might|dono|teeno|toh?|"
    r"bilkul|bhi) ){0,4}"
)
_IS = r"(?:is|are|r|was|were)"
_US = (
    r"(?:me|i|us|him|her|them|(?:all|some|one) of us|(?:my|our|mere|meri) \w+|mere|main|"
    rf"{RELATIVE}s?)"
)
_AND = r" ?, ?(?:and |or )?| (?:and|or|aur|ya|plus|nor|&|/) "
_IS_BAD = (
    r"ke bina|ke bagair|(?:allowed )?nahin?(?: chal\w+| chahiye| kha\w*)?|"
    r"mat(?: da+l\w*)?|na (?:ho|hona|da+l\w*|mila\w*)|avoid kar\w*|"
    r"band (?:hai (?:mer|hamar|humar|usk|unk)[aei]|kar (?:diya|rakha))|k[ie] jagah|"
    r"mana (?:hai|hain|ki?ya)|parhe[jz]|door (?:rakh\w*|reh\w*)|bach(?:na|ao|ke)|zehe?r|mukt|"
    r"(?:ko )?(?:hata|nikal)(?:o| do| dena| ke)|(?:ko )?chh?od (?:ke|kar)|"
    r"(?:has|have|needs?) to go|must go|"
    r"free(?! delivery| shipping| of| from)|(?:allerg|intoleran)\w*(?! to| nahi)|"
    rf"(?:{_IS} )?{_REALLY}(?:off limits|out of the question)|disagrees? with {_US}|"
    rf"(?:{_IS} )?(?:not|no|never) {_REALLY}(?:allowed|ok(?:ay)?|fine|good|safe|an option|possible|"
    rf"(?:right |meant )?for {_US}|my thing)|"
    rf"{_IS}nt {_REALLY}(?:allowed|ok(?:ay)?|fine|good|safe|an option|my thing|for {_US})|"
    rf"{_IS} {_REALLY}(?:out(?! of)|bad|poison\w*|deadly|dangerous|harmful|toxic|unsafe|forbidden|"
    r"banned|prohibited|off limits|an? (?:problem|issue|trigger))|"
    rf"(?:upsets?|hurts?|bothers?|irritates?) {_US}|"
    rf"do(?:es)?(?: not|nt) (?:agree|sit|go|work)(?: well)? (?:with|for) {_US}|"
    rf"(?:gives?|makes?|causes?|triggers?) (?:{_US}(?:(?:{_AND}| ){_US})* )?(?:\w+ ){{0,3}}?{_ILL}|"
    rf"kills? {_US}"
)
# "Doodh se pet kharab ho jata hai", "ande se mujhe dikkat hai", "moongfali ki allergy hai"
_MAKES_ILL_IN_HINDI = (
    rf"{_REALLY}(?:(?:kha+ne|pe+ne|lene) )?(?:se|k[ai]) {_SOMEONE_IN_HINDI}"
    rf"(?:{_ILL_IN_HINDI}|allerg\w*)(?! nahi)"
)
_BAD = rf"(?:(?:(?:se|wala|wali) )?{_REALLY}(?:{_IS_BAD})|{_MAKES_ILL_IN_HINDI})\b"
_NO_AFTER = rf"\b(\w+) {_BAD}"
# The words at the end of "peanuts, egg and also soy make me ill" are about all three.
_ALSO = r"(?:(?:also|even|both|all|any|the) ){0,2}"
_LISTED = rf"(?:{_ALSO}\w+(?:{_AND})){{0,20}}{_ALSO}\w+"
_LIST = rf"\b({_LISTED}) (?={_BAD})"
# "Doodh wali koi cheez mat dena" is "doodh mat dena".
_FOOD_WITH_IT = (
    r"\b(\w+) (?:wal[aei]|k[aei]) (?:(?:koi|kuch|sab) )?(?:chee?z\w*|chiz|kha+n[aei]|dish(?:es)?|"
    r"items?|food|kuch)(?: bhi)? (?=nahi|mat\b|na\b|avoid)"
)
# People leave out the "and" between these: "kaju badam se allergy hai", "pyaz lahsun nahi".
_IN_HINDI = (
    r"(?:doodh|dudh|dahi|ghee|makhan|anda|ande|kaju|badam|pista|akhrot|moongfali|mungfali|maida|"
    r"soya|jhinga|macc?hh?l?i|pya+[zj]|piya+z|le?a?h?su+n|la?e?sa?u?n)"
)
_TAKE_OUT = rf"\b(?:take|leave|keep|throw|pull) ({_LISTED}) (?:out|off|away)\b(?! of)"
# "Peanut butter" is about peanuts and "almond milk" about nuts, not about dairy.
_MADE_OF = re.compile(
    r"\b(\w+) (sauce|butter|chutney|gravy|paste|oil|powder|flour|milk|cream|shake)s?\b"
)
# Who is allergic to paneer can't have milk either. "No paneer" may be just a matter of taste, and
# in "allergic to egg, butter chicken please" the butter belongs to the chicken.
_MILK = r"(?:paneer|butter|malai|khoya|mawa|lassi|raita)"
_ALLERGIC_TO_MILK = (
    rf"(\b(?:allergic|allergy|intolerant) to (?:{_ALSO}\w+(?:{_AND})){{0,20}}){_MILK}"
    r"(?= ?(?:[,.&/]|(?:and|or|aur|so|but)\b|$))|"
    rf"\b{_MILK}(?= (?:(?:and|or|aur|&) \w+ )?(?:(?:se|ki) {_SOMEONE_IN_HINDI})?"
    r"(?:allerg|intoleran)\w*(?! nahi))"
)
_FASTING = (
    r"\b(?:(?:navratri|navaratri|ekadashi|shivratri|janmashtami|religious) fast|"
    r"(?:on|during|keeping|observing) (?:a|my|the|our|his|her) fast|"
    r"(?:for|break|breaking|after) (?:my|our|his|her) fast|fasting)\b(?! (?:food )?delivery)"
)
_ASKS_FOR = r"\b(?:want|need|like|love|order|show|get|give)(?: (?:me|us|some|an?|the|any|extra))*"
# "Hot" alone means spicy here. In "a hot day" it is the weather, and in "something hot and crispy"
# or "it's raining, something hot" it is how food should arrive.
_RAIN = r"\b(?<!not )(?<!no )(?:rain(?:s|y|ing)?|drizzl\w+|monsoon|pouring|ba+rish\w*|bars?a+t)\b"
_WHEN = r"(?:(?:day|night|morning|afternoon|evening)s?(?! (?:snack|meal|bite)s?\b)|weather)"
_THERE = r"(?:today|tonight|outside|out|here|(?:right )?now|in here|this (?:\w+noon|\w+ing|week))"
_ITS = r"\b(?:its|it is|feels?|feeling|todays?|im|so|too|very|really)(?: \w+){0,2}?"
_HOT = r"(?:hot|sunny|humid|boiling|scorching|sweltering)"
_COLD = r"(?:cold|chilly|freezing|nippy)"
_HEAT = (
    rf"\b{_HOT} {_WHEN}\b|{_ITS} {_HOT} {_THERE}\b|\b(?:im|i am) (?:\w+ )?hot\b|"
    r"(?<!take)(?<!handle)(?<!stand)(?<!bring) (?:the|this|such) heat(?:wave)?\b|"
    r"\bheat ?wave\b|\bsummers?\b|\bgarmi\b|"
    rf"{_ITS} {_HOT}\b(?=.* (?:cool|cold|chilled|light|refreshing)\b)"
)
_CHILL = (
    rf"\b{_COLD} {_WHEN}\b|{_ITS} {_COLD}(?: {_THERE})?\b|\b(?:the|this|such) cold\b|"
    r"\bwinters?\b|\bthandi?\b|\bsardi(?:yon)?\b"
)
_THIS_WEATHER = (
    r"\b(?:the|this|todays?|current|such) weather\b|\bweather (?:now|today)\b|\bmausam\b"
)
_SERVED_HOT = (
    r"\b(?:piping|steaming) hot\b|\bhot (?:meal|breakfast|lunch|dinner)\b|"
    r"\bhot (?:and|n|&) (?=crisp|crunch|fresh|fill|comfort|hearty|cheesy|light)"
)
_SERVED_COLD = r"\b((?:some|any)thing|kuch|some|and) (?:cool|cold|chilled)\b(?! (?:coffee|drink))"
# No dish lists these, but food marked Jain never has them.
JAIN_AVOIDS = {"onion", "garlic", "aloo"}
MEAT = {"chicken", "mutton", "fish", "prawn", "crab", "egg"}
# Sizes in dish names, such as "Masala Dosa (Large)". On their own they don't name any food.
_SIZES = {"regular", "large", "combo", "special"}


class Wishes(BaseModel):
    """What the words asked for. Only the parts that were said are filled in."""

    dishes: list[str] = []  # such as ["masala dosa", "vada"]; food has to match one of them
    portions: dict[str, int] = {}  # {"masala dosa": 3}, for the dishes that came with a number
    either: bool = False  # "a dosa or an upma", so one of them is enough
    people: int | None = None  # "for two"
    unknown: list[str] = []  # words that no menu uses, such as "pizza"
    unsure: list[str] = []  # allergens named without a clear "no", where one may be meant
    like: list[str] = []  # such as "crispy", see moods.py
    weather: moods.Weather | Literal["now"] | None = None  # "now" is "for this weather"
    tastes: list[str] = []  # such as "juicy", which no menu says anything about
    unstated: list[str] = []  # such as "halal", which nobody may promise for the same reason
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] | None = None
    # "I'm vegetarian" or "only veg", and not just the second dish in "chicken rice and veg rice"
    diet_for_all: bool = False
    avoid_allergens: list[str] = []
    avoid_words: list[str] = []
    cannot_check: list[str] = []  # things to avoid that no menu mentions
    only_sure_if_jain: list[str] = []  # such as onion: no menu mentions it, but Jain food has none
    max_price: int | None = None
    max_eta_minutes: int | None = None
    min_rating: float | None = None
    min_spice_level: int | None = None
    max_spice_level: int | None = None
    sort_by: SortBy | None = None
    usual: bool = False  # "my usual", "same as last time"
    corrected: dict[str, str] = {}  # spelling we changed


def tokens(text: str) -> list[str]:
    """Lowercase words in the singular, so "Dosas" and "dosa" are the same word."""
    return [_singular(w) for w in re.findall(r"[a-z0-9]+", text.lower())]


def _singular(word: str) -> str:
    if len(word) > 4 and word.endswith(("shes", "ches", "xes", "oes")):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us")):
        return word[:-1]
    return word


def is_a_kitchen(words: str) -> bool:
    """ "South Indian", "sweets" or "something light", as opposed to a dish."""
    said = set(tokens(words))
    return any(said <= set(tokens(f"{name} {also}")) for name, also in _CUISINE_WORDS.items())


@lru_cache(maxsize=5000)
def food_words(name: str, cuisine: str) -> frozenset[str]:
    """Every word a dish answers to: its name, its cuisine, and what people say for them."""
    also = " ".join(_DISH_WORDS.get(word, "") for word in tokens(name))
    words = tokens(f"{name} {cuisine} {_CUISINE_WORDS.get(cuisine, '')} {also}")
    return frozenset([*words, cuisine.lower()])


def read_wishes(text: str, vocabulary: set[str]) -> Wishes:
    """`vocabulary` is every word that a dish or cuisine answers to."""
    wishes = Wishes()
    reader = _Reader(text)
    _read_time(reader, wishes)
    _read_rating(reader, wishes)
    _read_price(reader, wishes)
    _read_diet(reader, wishes)
    _read_company(reader, wishes)
    _read_weather(reader, wishes)
    made_of = {m[1] for m in _MADE_OF.finditer(reader.rest)}
    reader.rest = _with_one_kind_of_no(reader.rest)
    _read_spice(reader, wishes)
    _read_order(reader, wishes)
    empty_no = _read_food(reader.rest, wishes, vocabulary)
    _look_back(reader.rest, wishes, empty_no, made_of)
    return wishes


# "A biryani from Paradise 2" is one biryani, also when there is no Paradise 2. In "from you 2
# dosas" and "from there for 5" the number counts something.
_PLACE_WITH_NUMBER = (
    r"(\b(?:from|at)(?: (?!(?:for|under|within|in|below|above|and|with|of|about|around|to|any\w*|"
    r"some\w*|there|here|you|the|max|most|least)\b)[a-z]+){1,4}) \d{1,3}"
    r"(?= *(?:$|[,.]|(?:please|pls|for|under|within|in|and|with|below)\b))"
)


_EACH = rf"\b(\d{{1,2}}|{'|'.join(NUMBERS)}) (?:(?:plate|portion|piece|serving)s? )?each\b"
_TASTIEST = (
    r"\b(?:(?:tast|yumm)iest|nicest|finest|greatest|"
    r"most (?:delicious|popular|famous|tasty|loved))\b"
)


# "Something without allergens", and not "I have no allergies".
_NO_ALLERGENS = (
    r"\b(?:(?:no|without|zero|avoid(?:ing)?|free (?:of|from))(?: (?:any|all|the|known|listed|"
    r"common|major|of|kind|food))* allergens?|allerg(?:en|y) free(?= \w)|allergen free|"
    r"hypo ?allergenic)\b"
)
_EACH_ALLERGEN = [name.replace("_", "") for name in diet.ALLERGENS]
# "With 0 nuts", and not "rated 4.0 dosa", "spice level 0 dosa" or "vada 0 upma 3".
_ZERO = re.compile(
    r"((?:^|(?<!\d)[,.] *|\b(?:with|and|but|ha(?:s|ve|ving)|want|need|please) ))"
    r"0(?: ?%| percent)? (?=[a-z])"
)


class _Reader:
    def __init__(self, text: str):
        rest = re.sub(r"['’]", "", re.sub(r"\bi['’](?:ll|d)\b", "i", text.lower()))
        rest = re.sub(r"<=?", " under ", re.sub(r">=?", " above ", rest))
        rest = re.sub(r"[()\[\]{}\"“”:*_]", " ", rest).replace(";", ",")
        rest = re.sub(r"[!?\n]|(?<!\brs)\.(?!\d)", " . ", rest)  # a new sentence
        rest = re.sub(r"\bw/o\b", "without", rest)
        rest = _ZERO.sub(r"\1zero ", rest)
        rest = re.sub(r"\bno ?body\b|\bnoone\b", "no one", rest)
        rest = re.sub(r"\bmeat ?less\b", "no meat", rest)
        rest = re.sub(r"(?<=[a-z])[/&+](?=[a-z])", r" \g<0> ", rest)
        rest = re.sub(r"\b(?:as well as|along with)\b", "and", rest)
        rest = re.sub(r"(?<=[a-z])-(?=[a-z])", " ", rest)  # "nut-free", but not "200-400"
        rest = re.sub(_NO_ALLERGENS, f"without {' and '.join(_EACH_ALLERGEN)} ,", rest)
        rest = re.sub(_TAKE_OUT, r"without \1", rest)  # "take the egg out"
        rest = re.sub(r"(?<=\d),(?=\d{3})", "", rest)  # "1,500"
        rest = re.sub(r"\b(\d+) ?k\b", r"\g<1>000", rest)
        rest = re.sub(r"\b(is|are) (?:an? )?(?:big )?no (?:go|no)\b", r"\1 not allowed", rest)
        rest = re.sub(rf"\b(a|{'|'.join(NUMBERS)}) (?:hundred|sau)\b", _hundreds, rest)
        rest = re.sub(r"\bhalf (?:a )?dozen\b", "6", rest)
        rest = re.sub(_FASTING, "vrat", rest)  # and not a fast delivery
        rest = re.sub(r"\bhalk([ai]) phulk[ai]\b", r"halk\1", rest)
        rest = re.sub(_PLACE_WITH_NUMBER, r"\1", rest)
        rest = re.sub(r"\b(?:per|a) head\b", "each", rest)
        rest = re.sub(_TASTIEST, "best", rest)
        rest = re.sub(r"\b(health|crisp|crunch|cream|juic|heav|tast)(?:ier|iest)\b", r"\1y", rest)
        rest = re.sub(r"\b(light|sweet|fresh)(?:er|est)\b", r"\1", rest)
        self.rest = _turn_limits_round(" " + " ".join(rest.split()) + " ")

    def take(self, pattern: str) -> re.Match | None:
        """Finds a phrase and removes it, also where it is repeated, so no word is read twice."""
        found = re.search(pattern, self.rest)
        if found:
            self.rest = re.sub(pattern, " , ", self.rest)
        return found


def _hundreds(said: re.Match) -> str:
    return str(100 * NUMBERS.get(said[1], 1))


def _read_company(reader: _Reader, wishes: Wishes) -> None:
    """ "For me and my two best friends" becomes "for me and my friends", or the number would count
    dishes. The rest stays, as "my two kids and I can't have eggs" also says something else."""
    if company := _COMPANY.search(reader.rest):
        people = count_people(company[0])
        wishes.people = people if people and people > 1 else None
        words = re.sub(rf"(?:(?:all|the) )*{_COUNTED} (?:of )?|\bbest ", "", company[0])
        reader.rest = reader.rest[: company.start()] + words + reader.rest[company.end() :]


def count_people(company: str) -> int | None:
    """4 for "me, my wife and two kids". None if it doesn't say, as in "me and my friends"."""
    with_them = company.startswith("with ") and not re.search(r"\b(?:me|i|myself)\b", company)
    people = 1 if with_them else 0
    for one in re.findall(rf"{_COUNTED} of us|\bus {_COUNTED}|\b{_SOME}", company):
        number = re.search(_COUNTED, one)
        if number is None and re.search(r"(?:s|ren)\b", one) and "parents" not in one:
            return None
        said = number[0] if number else "both" if "parents" in one else "1"
        people += {**NUMBERS, "both": 2}.get(said) or int(said)
    return people


def _turn_limits_round(text: str) -> str:
    """ "not more than 300" is a limit, not a thing to avoid, so it becomes "under 300"."""
    no = rf"\b(?:no|nothing|never|{_NOT})(?: (?:anything|want|to|spend|pay|cost|be|go|it))*"
    number = rf"(?= {_MONEY}? ?\d)"
    more = r"(?:(?:more|longer|later|higher) than|over|above|beyond|exceed(?:ing)?)"
    text = re.sub(rf"{no} {more}{number}", "under", text)
    return re.sub(rf"{no} (?:(?:less|lower) than|under|below){number}", "at least", text)


def _read_time(reader: _Reader, wishes: Wishes) -> None:
    before = r"(?:in |within |under |less than |max |up ?to )*"
    after = r"(?: (?:or less|max|ke andar|mein))?"
    if reader.take(rf"\b{before}(?:half an hour|half hour|aadhe? ghante?)\b{after}"):
        wishes.max_eta_minutes = 30
    elif reader.take(rf"\b{before}(?:an|one|1|ek) (?:hour|hr|ghante?)\b{after}"):
        wishes.max_eta_minutes = 60
    elif (
        m := reader.take(
            rf"\b{before}(?:\d{{1,3}} ?(?:-|to) ?)?(\d{{1,3}}) ?-?(?:minutes?|mins?)\b{after}"
        )
        or reader.take(
            rf"\b(?:eta|delivery(?: time)?)(?: is| of)? {before}(\d{{1,2}})\b(?! ?{_MONEY})"
        )
        or reader.take(rf"\b(?:deliver|arriv|reach)\w* (?:in|within) (\d{{1,2}})\b(?! ?{_MONEY})")
    ):
        wishes.max_eta_minutes = int(m[1])
    # "by 8 pm" can't be honoured, as orders start at once. It must not look like food or money.
    reader.take(r"\b(?:by |at |before |after |around )?\d{1,2}(?::\d\d)? ?(?:am|pm|baje)\b")


def _read_rating(reader: _Reader, wishes: Wishes) -> None:
    number, more = r"([1-5](?:\.\d)?)", r"(?:(?: and| or)? (?:above|more|higher|up|plus))?"
    before = r"(?:above |over |at least |minimum )?"
    for pattern in (
        rf"\b(?:rat(?:ed|ings?) )?{before}{number} ?\+? ?stars?\b(?: rat(?:ed|ings?))?{more}",
        rf"\brat(?:ed|ings?) (?:is |of )?{before}{number}\+?{more}",
        rf"\b{before}{number} ?\+? rat(?:ed|ings?)\b{more}",
    ):
        if m := reader.take(pattern):
            wishes.min_rating = float(m[1])
            return


def _read_price(reader: _Reader, wishes: Wishes) -> None:
    amount = rf"{_MONEY}? ?(\d{{2,5}})\b(?! ?{_OTHER_UNITS}) ?{_MONEY}?"
    # "above 500" is a wish to spend more. That is not a limit.
    reader.take(rf"\b(?:above|over|more than|at least|minimum) {amount}")
    for pattern in (
        rf"\bbetween {amount} (?:and|to|-) {amount}",
        rf"{_MONEY} ?(\d{{2,5}}) ?(?:-|to) ?{amount}",
        rf"\b(\d{{2,5}}) ?(?:-|to) ?(\d{{2,5}}) ?{_MONEY}",
        r"\b(\d{3,5}) ?(?:-|to) ?(\d{3,5})\b",
        rf"\b{_BEFORE_LIMIT}(?: is| of)? {amount}",
        rf"(?:(?<= )|\b){amount} ?{_AFTER_LIMIT}\b",
        rf"{_MONEY} ?(\d{{2,5}})\b",
        rf"\b(\d{{2,5}}) ?{_MONEY}",
        # "200 each" is a price, and "20 each" is a number of portions.
        r"\b([5-9]\d|\d{3,4})(?= (?:each|(?:per|a) (?:person|plate|portion|piece|dish))\b)",
        r"\b(?:around|about|approx\w*|roughly) (\d{2,5})\b",
        rf"\b(\d{{3,4}}) (?=(?:\. )?$|for (?:\d|{'|'.join(NUMBERS)}))",  # "biryani 300 for two"
    ):
        if m := reader.take(pattern):
            wishes.max_price = int(m.groups()[-1])  # for a range, the upper end
            return


def _read_diet(reader: _Reader, wishes: Wishes) -> None:
    kinds = rf"(?:{_VEG}|jain|egg[ie]tarian|vegan)"
    person = r"(?:i ?a?m|we ?a?re|main|mai|hum|only|strictly|sirf)"
    wishes.diet_for_all = bool(
        re.search(rf"\b{person}(?: (?:an?|all|both|pure|strict|strictly))* {kinds}\b", reader.rest)
        or re.search(rf"\b{kinds} (?:only|hoon|hu|hain|hai)\b", reader.rest)
    )
    no = r"(?:no|not|without|avoid|bina|dont eat|dont want)(?: any| an?)?"
    if _rules_out_meat(reader.rest):
        wishes.diet = "eggetarian"  # eggs are not meat; "vegetarian" would say more
        reader.take(rf"\b{_MEAT}\b")
    elif reader.take(rf"\b{_MEAT}\b"):
        wishes.diet = "nonveg"
    # But "I don't think egg is ok" and "I get ill if I eat eggs" mean the opposite.
    egg = r"(?:eggs?|and[ae])"
    in_doubt = re.search(rf"\b(?:dont|not|never|if|when|doubt)\b[^.,]*\b{egg}\b", reader.rest)
    eggs_are_fine = not in_doubt and reader.take(
        rf"\b{egg} (?:is |are |bhi )?(?:fine|ok(?:ay)?|allowed|chal(?:ega|enge|ta|te))\b(?! nahi)|"
        r"\b(?:i|we) (?:do |also )*eat eggs?\b"
    )
    if eggs_are_fine or reader.take(r"\begg[ie]tarian\b"):
        wishes.diet = "eggetarian"
    reader.take(rf"\b{no} (?:pure )?(?:{_VEG}|vegan|jain)\b")  # "I'm not vegetarian" is no wish
    if reader.take(r"\b(?:vegan|plant based)\b"):
        wishes.diet = "veg"
        wishes.avoid_allergens += ["dairy", "egg"]
    if reader.take(rf"\b(?:pure )?{_VEG}\b") and not eggs_are_fine:
        # "Veg and non-veg" rules nothing out, but "only veg" does. The user's own diet applies in
        # any case.
        wishes.diet = "veg" if wishes.diet != "nonveg" or wishes.diet_for_all else None
    if reader.take(r"\bjain\b"):
        wishes.diet = "jain"


def _rules_out_meat(text: str) -> bool:
    """ "Nobody here eats non-veg", and not "no veg, only non-veg"."""
    words, found = re.subn(rf"\b{_MEAT}\b", "meat", text)
    wishes = Wishes()
    if found:
        _read_food(_with_one_kind_of_no(words), wishes, set())
    return "meat" in wishes.cannot_check


def _read_weather(reader: _Reader, wishes: Wishes) -> None:
    for weather, words in (("rain", _RAIN), ("heat", _HEAT), ("cold", _CHILL)):
        if reader.take(words):
            wishes.weather = wishes.weather or weather
    if reader.take(_THIS_WEATHER) and not wishes.weather:
        wishes.weather = "now"
    reader.take(_SERVED_HOT)
    if wishes.weather in ("rain", "cold"):
        reader.take(r"\bhot\b")
    reader.rest = re.sub(_SERVED_COLD, r"\1 cooling", reader.rest)


def _read_spice(reader: _Reader, wishes: Wishes) -> None:
    degree = r"(?:too |very |so |that |the |much |extra |zyada )*"
    most = r"(?:at most|under|below|max(?:imum)?|up ?to)"
    if m := reader.take(
        rf"\b(?:{most} )?spic(?:e|iness|y level)(?: level)?(?: is| of)?(?: {most}| at least)?"
        r" ?([0-5])\b(?: ?\+)?(?: (?:or|and) (?:less|below|more|above|higher|up))?"
    ):
        if re.search(rf"{most}|less|below", m[0]) is None:
            wishes.min_spice_level = int(m[1])
        if re.search(r"\+|at least|more|above|higher| up$", m[0]) is None:
            wishes.max_spice_level = int(m[1])
    elif reader.take(rf"\bmedium(?: {_SPICY})?\b|\b{_SPICY} (?:but )?no (?:too|very) {_SPICY}\b"):
        wishes.min_spice_level, wishes.max_spice_level = 2, 3
    elif reader.take(rf"\bno {degree}(?:{_SPICY}|(?:any )?heat)\b|\bleast {_SPICY}\b"):
        wishes.max_spice_level = 1
    elif reader.take(
        rf"\b(?:less|low|lightly|kam) {_SPICY}\b|\b{_SPICY} kam\b|\bmild\w*\b|\bbland\b"
    ):
        wishes.max_spice_level = 2
    elif reader.take(
        rf"\b(?:very|extra|super|really|bahut|zyada) {_SPICY}\b|\b(?:fiery|spiciest|hottest)\b"
    ):
        wishes.min_spice_level = 4
    elif reader.take(rf"\b{_SPICY}\b"):
        wishes.min_spice_level = 3


def _read_order(reader: _Reader, wishes: Wishes) -> None:
    again = (
        r"(?:usual|re ?order|repeat|(?:order|get|have)(?: (?:it|that|this|the same))? again|"
        r"same (?:thing )?again|same as (?:before|last time|yesterday))"
    )
    last = r"(?:my |the )*(?:last|previous) (?:order|time)"
    if reader.take(rf"\b{again}\b(?: {last}\b)?|\b{last}\b|\bpichh?li baar\b"):
        wishes.usual = True
    for order, words in (
        ("price", r"(?:cheap(?:est|er)?|budget|affordable|inexpensive|sast[aie])\b(?: eats)?"),
        ("eta", r"(?:(?:fast|quick|soon)(?:est|er|ly)?|jaldi|asap|nearest|closest)\b(?: bites?)?"),
        ("rating", r"(?:best|top|highly|highest|popular|famous)\b(?: rated| rating)?"),
    ):
        if reader.take(rf"\b{words}"):
            wishes.sort_by = wishes.sort_by or order


def _with_one_kind_of_no(text: str) -> str:
    """ "without egg", "egg nahi", "egg-free" and "eggless" all become "no egg"."""
    text = re.sub(_HARMLESS_NO, " , ", text)
    text = re.sub(_FOOD_WITH_IT, r"\1 ", text)
    text = re.sub(rf"\b({_IN_HINDI}) (?={_IN_HINDI}\b)", r"\1 and ", text)
    text = re.sub(r"\bsea foods?\b", "seafood", re.sub(r"\btree nuts?\b", "treenut", text))
    text = re.sub(_MADE_OF, lambda m: m[1] if _is_made_of(m[1]) else m[0], text)
    while re.search(_ALLERGIC_TO_MILK, text):  # once for each such food in the list
        text = re.sub(_ALLERGIC_TO_MILK, lambda m: f"{m[1] or ''}dairy", text)
    text = re.sub(r"\bonion garlic\b", "onion and garlic", text)  # as in "no onion garlic"
    text = re.sub(r"\begg ?less\b", " no egg , ", text)
    text = re.sub(r"\bco?eliac\b", " no gluten , ", text)
    text = re.sub(rf"\bkeep ({_LISTED}) out\b", r" no \1 , ", text)
    text = re.sub(_LIST, lambda m: _no_list(m[1]), text)
    text = re.sub(_NO_AFTER, lambda m: m[0] if m[1] in _FILLER else f" no {m[1]} , ", text)
    text = " ".join(re.sub(_NO_BEFORE, " no ", text).split())
    # "indian" alone would rule out both kitchens.
    return re.sub(r"\bno (south|north) indian\b", r"no \1 ,", text)


def _is_made_of(word: str) -> bool:
    return bool(set(diet.allergens_named(word)) - {"dairy"})


def _no_list(words: str) -> str:
    """Puts "no" in front of the allergens at the end of a list, and of what Jains avoid. The rest
    stays as it is."""
    parts = re.split(f"({_AND})", words)
    for i in range(len(parts) - 1, -1, -2):
        last = parts[i].split()[-1]
        if not (diet.allergens_named(last) or usual_spelling(last) in JAIN_AVOIDS):
            break
        parts[i] = f"no {last}"
    return "".join(parts) + " "


def _read_food(text: str, wishes: Wishes, vocabulary: set[str]) -> bool:
    """What is left: food they want, and food after a "no". True if there was a "no" with nothing
    behind it, as in "prawns and me are no friends"."""
    phrase: list[str] = []
    count = 0  # of the dish that comes next
    of_portions = False  # "2 plates", so it is about the dish before it if none comes next
    before = ""
    avoiding: str | None = None  # "no" right after it, "list" after "no onion and ..."
    no_ingredient = False  # and not a dish
    empty_no = False
    allergens = set(wishes.avoid_allergens)
    for word, following in _words(text):
        # As "soy" does in "soy, dairy", but not in "soy chunks".
        ends = _ends_a_phrase(following)
        stands_alone = ends or _is_filler(following) or _is_small_talk(following)
        if number := _count(before, word, following):
            for_all = before in ("for", "of", "are") and stands_alone
            if _singular(following) in PEOPLE or (for_all and number <= 20):
                wishes.people = wishes.people or number
            elif not for_all:  # "dosa for 80" is about money, or it isn't: too vague to use
                if phrase and not stands_alone:  # "2 dosas 3 vadas"
                    count = _finish(phrase, wishes, count)
                count = count if phrase and count else number
                of_portions = _singular(following) in _PORTION or ends
        one_more = before in _JOINERS - {"nor", *_OR} and (number or word in _ONE_MORE)
        before = word
        if _ends_a_phrase(word):
            wishes.either |= word in _OR and bool(phrase)
            count = _finish(phrase, wishes, count)
            if word == "no":
                avoiding = "no"
            elif word in ("but", "."):
                empty_no |= avoiding == "no"
                avoiding = None
            elif avoiding:
                avoiding = "list,"[: 5 if word == "," else 4]
            continue
        if _is_filler(word) or (word not in vocabulary and _is_small_talk(word)):
            if word in _WISH_AGAIN:
                avoiding = None
            elif avoiding and no_ingredient and one_more:  # "no peanuts and a dosa"
                avoiding = "list,"
            continue
        tags = diet.allergens_named(word)
        likely = tags or usual_spelling(word) in JAIN_AVOIDS
        if avoiding == "no" or (stands_alone and (avoiding == "list" or (avoiding and likely))):
            if tags:
                allergens.update(tags)
                if word == "seafood":  # the menus have a tag for shellfish, and none for fish
                    wishes.avoid_words.append("fish")
            elif known := _known(word, vocabulary, wishes):
                wishes.avoid_words.append(known)
            else:
                wishes.cannot_check.append(usual_spelling(word))
            avoiding, no_ingredient = "done", bool(likely)
            continue
        avoiding = None
        if is_unstated(word):
            wishes.unstated.append(word)
        elif word in moods.WORDS and word not in vocabulary:
            wishes.like.append(word)
        elif _singular(word) in TASTES and word not in vocabulary:
            wishes.tastes.append(word)
        elif known := _known(word, vocabulary, wishes):
            phrase.append(known)
        else:
            wishes.unknown.append(word)
    left = _finish(phrase, wishes, count)
    if left and of_portions and wishes.dishes:  # "masala dosa, 2 plates"
        wishes.portions.setdefault(wishes.dishes[-1], left)
    if each := re.search(_EACH, text):  # "2 each of dosa and idli"
        wishes.portions = dict.fromkeys(wishes.dishes, NUMBERS.get(each[1]) or int(each[1]))
    wishes.either &= len(wishes.dishes) > 1
    wishes.avoid_allergens = sorted(allergens)
    for words in (wishes.avoid_words, wishes.cannot_check, wishes.unknown):
        words[:] = dict.fromkeys(words)  # "no upma, please, no upma"
    return empty_no or avoiding == "no"


def _count(before: str, word: str, following: str) -> int:
    """The 3 in "3 spicy dosas" and in "dosa x3". 0 for any other word or number."""
    number = NUMBERS.get(word, 0)
    if digits := re.fullmatch(r"x?(\d{1,4})x?", word):
        number = int(digits[1])
    following = _singular(following)
    if before in _NO_COUNT_AFTER or following in _NO_COUNT_BEFORE:
        return 0
    if word == "do" and before in _VERB_BEFORE_DO:
        return 0
    # "The one with paneer" and "do you have dosa" don't count anything.
    if number == 1 or word == "do":
        food = not (_ends_a_phrase(following) or _is_filler(following))
        return number if food or following in _PORTION else 0
    return number


def _look_back(text: str, wishes: Wishes, empty_no: bool, made_of: set[str]) -> None:
    """What only the whole sentence can tell."""
    if wishes.unknown:  # "large pizza" is not a wish for anything large
        wishes.dishes = [d for d in wishes.dishes if not set(d.split()) <= _SIZES]
        wishes.portions = {d: n for d, n in wishes.portions.items() if d in wishes.dishes}
    no_left = empty_no or re.search(r"\b(?:do|does|did|should|is|are|ca|wo|would)nt\b", text)
    # "My doctor warned me about soy", but not "noodles in soy sauce".
    a_taste = wishes.tastes or wishes.like
    other_words = a_taste or any(map(_is_small_talk, re.findall(r"[a-z]+", text)))
    doubt = no_left or other_words or set(wishes.unknown) - made_of
    if doubt or wishes.cannot_check:
        alone = [w for w in [*wishes.dishes, *wishes.unknown] if diet.allergens_named(w)]
        # In "peanuts and mushrooms make me ill", the "no" was only read for the mushrooms.
        wishes.unsure = [w for w in alone if doubt or not re.search(rf"{_ASKS_FOR} {w}", text)]
    if not MEAT & set(" ".join(wishes.dishes).split()):
        if JAIN_AVOIDS & {*wishes.cannot_check, *wishes.avoid_words}:
            wishes.diet = "jain"
            wishes.only_sure_if_jain = sorted(
                JAIN_AVOIDS & {*wishes.cannot_check, *wishes.avoid_words}
            )
            wishes.cannot_check = [w for w in wishes.cannot_check if w not in JAIN_AVOIDS]
    if re.search(r"[^\W\d_a-z]", text) and not (wishes.dishes or wishes.unknown):
        wishes.unknown.append(" ".join(text.split())[:60])  # another script, such as Hindi


def _words(text: str) -> Iterator[tuple[str, str]]:
    """Each word with the one that follows it. "Street food" is one, as no half names any food."""
    words = re.findall(r"\bstreet foods?\b|\d+[./]\d+|[a-z0-9]+|[.,&/+]", text) + ["."]
    return zip(words, words[1:], strict=False)


def _ends_a_phrase(word: str) -> bool:
    return word in ("no", "but", ",", ".") or word in _JOINERS


def _is_filler(word: str) -> bool:
    return (
        word in _FILLER
        or _singular(word) in _FILLER
        or re.fullmatch(r"x?\d+x?|\d+[./]\d+|h+m+|u+[hm]+|[oa]+h+|e+[hr]+", word) is not None
    )


def _is_small_talk(word: str) -> bool:
    return word in SMALL_TALK or _singular(word) in SMALL_TALK


def is_everyday(word: str) -> bool:
    """Whether a word is no food and no rule."""
    return _is_filler(word) or _is_small_talk(word)


def is_unstated(word: str) -> bool:
    """Whether a word, such as "halal", asks for something that no menu here tells."""
    return word in UNSTATED or _singular(word) in UNSTATED


def _finish(phrase: list[str], wishes: Wishes, count: int) -> int:
    """Adds the dish. Returns the count that is still open, as in "3, crispy, dosas"."""
    if not phrase:
        return count
    dish = " ".join(phrase)
    phrase.clear()
    if dish not in wishes.dishes:
        wishes.dishes.append(dish)
    if count:
        wishes.portions[dish] = wishes.portions.get(dish, 0) + count
    return 0


def usual_spelling(word: str) -> str:
    return _SPELLINGS.get(_singular(word), _singular(word))


def _known(word: str, vocabulary: set[str], wishes: Wishes) -> str | None:
    """The word as the menus spell it, or None if no menu has it."""
    usual = usual_spelling(word)
    if usual in vocabulary or (len(usual) >= 4 and any(v.startswith(usual) for v in vocabulary)):
        return usual
    close = get_close_matches(usual, vocabulary, n=1, cutoff=0.83) if len(usual) >= 5 else []
    if not close and len(usual) == 4:  # "tika"
        close = [w for w in sorted(vocabulary) if _without_doubles(w) == _without_doubles(usual)]
    if close:
        wishes.corrected[word] = close[0]
        return close[0]
    return None


def _without_doubles(word: str) -> str:
    return re.sub(r"(.)\1", r"\1", word)


_FOR_THE_WEATHER = {
    "rain": "good in the rain",
    "heat": "good in the heat",
    "cold": "good in the cold",
    "now": "good in this weather",
}


def describe(w: Wishes) -> str | None:
    """One line that says how the words were read, so a mistake is easy to spot."""
    parts = [" or ".join(w.dishes)] if w.dishes else []
    if w.like:
        parts.append(" and ".join(dict.fromkeys(w.like)))
    if w.weather:
        parts.append(_FOR_THE_WEATHER[w.weather])
    if w.usual:
        parts.append("ordered before")
    if w.diet:
        parts.append(f"{w.diet} only")
    if w.min_spice_level is not None:
        parts.append(f"spice {w.min_spice_level} or more")
    if w.max_spice_level is not None:
        parts.append(f"spice {w.max_spice_level} or less")
    if w.max_price is not None:
        parts.append(f"up to {rupees(w.max_price)}")
    if w.max_eta_minutes is not None:
        parts.append(f"within {w.max_eta_minutes} minutes")
    if w.min_rating is not None:
        parts.append(f"rated {w.min_rating:g} or more")
    if w.avoid_allergens:
        parts.append("without " + " or ".join(a.replace("_", " ") for a in w.avoid_allergens))
    if w.avoid_words:
        parts.append("no " + " or ".join(w.avoid_words))
    if w.sort_by:
        parts.append(f"sorted by {w.sort_by}")
    return ", ".join(parts) or None
