"""What Genie says, and a filter for the model's text.

A model may word an answer, but only a tool call changes anything. So a sentence that claims an
order, a cancellation or a change to the cart is held back, and dropped unless a tool has done it.
The same goes for "it has no nuts" and "it is Jain", which have to agree with the menu.
"""

import re
from collections.abc import Callable, Collection, Iterable, Sequence
from types import SimpleNamespace
from typing import NamedTuple

from app.core import diet
from app.core.hindi import hindi_words
from app.core.menus import Menus
from app.core.small_talk import UNSTATED
from app.core.wishes import is_everyday, read_wishes, tokens
from app.core.wording import ID, without_ids


def listed(names: Iterable[str], word: str = "and") -> str:
    """ "Dosa, Vada and Idli" """
    *others, last = list(names) or [""]
    return f" {word} ".join(filter(None, [", ".join(others), last]))


def quoted(words: Iterable[str], word: str) -> str:
    return listed((f"'{w}'" for w in words), word)


def why_picked(dishes: list[dict], place: str) -> str:
    """ "I picked Dal Makhani from Tadka Express 33: good for lunch and rated 4.6." """
    picked = f"I picked {listed(dish['name'] for dish in dishes)} from {place}"
    reasons = listed(r[0].lower() + r[1:] for r in dishes[0].get("why", []))
    return f"{picked}: {reasons}." if reasons else f"{picked}."


def profile_says(rules: Iterable[str]) -> str:
    """`rules` is what they do by their profile, such as "avoid peanut"."""
    return (
        f"Your profile says you {listed(rules)}, so I keep to that. You can change it in your "
        "profile."
    )


def stays_out(allergens: list[str]) -> str:
    one = "it" if len(allergens) == 1 else "one of them"
    return (
        f"I still leave out anything with {diet.in_words(allergens)}. If you can have {one} again, "
        f'tell me, for example "{diet.in_words(allergens[:1])} is fine".'
    )


def nobody_can_tell(words: Iterable[str]) -> str:
    return f"The menus don't say anything about {quoted(words, 'and')}, so I can't check that."


def rules_noted(avoid: list[str], fine_again: list[str], stick_to: str | None) -> str:
    """ "Noted. I'll stick to vegetarian food and leave out anything with peanut." """
    parts = []
    if stick_to in diet.DIET_NAMES:
        parts.append(f"stick to {diet.DIET_NAMES[stick_to]} food")
    elif stick_to:
        parts.append("look at all food again")
    if avoid:
        parts.append(f"leave out anything with {diet.in_words(avoid)}")
    if fine_again:
        parts.append(f"no longer leave out {diet.in_words(fine_again)}")
    return f"Noted. I'll {listed(parts)}."


# --- The model's own words ---

_ORDERED = re.compile(
    r"\bi(?:['’]ve| have|['’]m| am)?(?: just| now| already| successfully)* "
    r"(?:placed|placing|ordered|ordering|booked|confirmed)\b"
    r"|\border(?:s|ed)?\b[^.!?]{0,40}\b(?:is|are|has been|was|got|being)\b[^.!?]{0,15}"
    r"\b(?:placed|confirmed|booked|processed|on (?:its|the) way|prepared)\b"
    r"|\border (?:placed|confirmed|booked)\b|^\W*(?:placed|ordered|confirmed)\b"
    r"|\b(?:placed|confirmed|booked) (?:your|the) order\b|\bon (?:its|their) way\b"
    r"|\border (?:ho g[ay]+a|kar diya|laga diya|(?:place|confirm)\w* (?:ho g[ay]+a|kar diya))\b"
    r"|ऑर्डर (?:हो|कर|प्लेस|कन्फर्म)[^.।?]{0,12}(?:गया|दिया)",
    re.IGNORECASE,
)
_CANCELLED = re.compile(
    r"\bi(?:['’]ve| have)?(?: just| now| already| successfully)* cancell?ed\b"
    r"|\b(?:is|are|has been|have been|was|were)(?: now| just| already| successfully)* cancell?ed\b"
    r"|\border cancell?ed\b|^\W*cancell?ed\b"
    r"|\bcancel (?:ho g[ay]+a|kar di[ya]+)\b|(?:कैंसल|कैंसिल|रद्द) (?:हो गया|कर दिया)",
    re.IGNORECASE,
)
_CHANGED = re.compile(
    r"\bi(?:['’]ve| have)?(?: just| now| also)* (?:added|removed|swapped|replaced|put)\b"
    r"|\b(?:has|have|is|are)(?: been| now)* (?:added|removed|swapped|replaced)\b"
    r"|^\W*(?:added|removed|swapped|replaced|updated)\b"
    r"|\b(?:is|are)(?: now)? in your cart\b"
    r"|\b(?:add|hata|daal|remove|swap|replace)(?: kar)? di[ya]+\b|(?:जोड़|डाल|हटा) दिया",
    re.IGNORECASE,
)
_NO_ALLERGENS = re.compile(
    r"\ballergens?[- ]free\b|\b(?:no|any|every|all|zero)(?: \w+)? allergens?\b", re.IGNORECASE
)
# Not the "Veg" of "Veg Hakka Noodles".
_A_DIET = re.compile(
    r"\b(?:vegetarian|jain|eggetarian|(?:pure|is|are|all) veg|veg (?:dish|option|choice|one)s?)\b",
    re.IGNORECASE,
)
_UNSTATED = re.compile(rf"\b(?:{'|'.join(sorted(UNSTATED))})s?\b", re.IGNORECASE)
_IF_YOU = re.compile(r"\b(?:once|after|when|if|until|unless) you\b", re.IGNORECASE)
_NOT_YET = re.compile(
    r"\b(?:not|nothing|never|before|once|until|unless|if|when|will|nahi|to be)\b|n['’]t\b|नहीं"
    r"|\b(?:after|as soon as) you\b",
    re.IGNORECASE,
)
# "I'll find you a dairy-free one" and "I'll place the order", which some models say and then stop.
_I_WILL = r"\b(?:i['’]?ll|i will|let me(?! know)|i['’]?m going to|i am going to)\b"
_LATER = re.compile(
    rf"{_I_WILL}[^.!?]{{0,25}}?\b(?:find|look|search|check|see what|browse)\b"
    rf"|{_I_WILL} (?:now |then |just |go ahead and )*(?:place|order|book)\b"
    r"|\bi(?:['’]?m| am) (?:now )?(?:looking|searching|checking)\b|^\W*(?:searching|checking)\b"
    r"|\b(?:one moment|just a (?:moment|minute|sec(?:ond)?)|hang on|please wait)\b"
    r"|\b(?:dhoo?ndh?|dekh|check kar)(?:ta|ti| raha| rahi| leta| leti)? (?:hoon|hun|hu)\b"
    r"|(?:देख|ढूंढ|ढूँढ|खोज)(?:ता|ती| रहा| रही| लेता| लेती) (?:हूँ|हूं)",
    re.IGNORECASE,
)
# Names of tools, ids, code, and a model that thinks aloud ("The user wants a dosa, so ...").
_FOR_MACHINES = re.compile(
    rf"[{{}}<>|\\]|\w_\w|\bREFUSED\b|\b(?:tool|function) call|\b{ID}\b|\b[Tt]he user\b"
)
# Also where a model forgets the space ("Added.Shall I order?Yes"), but not inside "₹1.5" or "Ok?!".
_SENTENCE_ENDS = re.compile(
    r"(?<=[.!?…।])(?=\s)|(?<=[.।])(?=[A-Z\u0900-\u097f])|(?<=[?!])(?=[^\s?!.…\"'’”)_])|(?<=\n)"
)
_A_NO = re.compile(
    r"\b(?:no|not|none|nothing|cannot|contains?|allerg\w*|closed|unavailable|unfortunately|sorry)\b"
    r"|n['’]t\b",
    re.IGNORECASE,
)
_MINUTES = re.compile(r"\b(\d+)(?: ?(?:-|–|to) ?(\d+))?[ -]?min(?:ute)?s?\b", re.IGNORECASE)
_RATING = re.compile(r"(?<![\d.])[0-5]\.\d(?!\d)")
_SIZE = re.compile(r" \([^)]*\)$")  # "Kadai Paneer (Large)"
_NAME = re.compile(r"\b[A-Z][a-z]+(?: [A-Z][a-z]+)+")  # models write dishes like this
# "Then no Egg Dosa", "milder than the Egg Dosa"
_NOT_THIS_ONE = re.compile(
    r"(?:\b(?:no|not|without|instead of|than|unlike|except|skip|avoid|remove|leave out|drop)"
    r"|n['’]t)\b[^.,;:!?\n]{0,15}$"
)
_AMOUNT = re.compile(
    r"(?:₹|\brs\.?|\binr) ?(\d[\d,]*)|\b(\d[\d,]*) ?(?:rs\b|rupees?\b|rupaye?\b)", re.IGNORECASE
)


def claims_an_order(sentence: str) -> bool:
    return _claims(_ORDERED, sentence)


def claims_a_cancellation(sentence: str) -> bool:
    return _claims(_CANCELLED, sentence)


def claims_a_change(sentence: str) -> bool:
    return _claims(_CHANGED, sentence)


def _claims(pattern: re.Pattern, sentence: str) -> bool:
    """ "Once you say yes, it is placed" is no claim. "It is placed and will arrive soon" is one."""
    found = pattern.search(sentence)
    if found is None or _IF_YOU.search(sentence):
        return False
    return _NOT_YET.search(sentence[: found.end()]) is None


def promised_absent(sentence: str) -> set[str]:
    """What a sentence says is not in the food: allergens, or vegetables that Jains avoid.

    This is the reader for "no nuts" from a user, pointed at a model.
    """
    if _is_question(sentence) or _IF_YOU.search(sentence):
        return set()
    if _NO_ALLERGENS.search(sentence):
        return set(diet.ALLERGENS)
    said = read_wishes(sentence, set())
    return {*said.avoid_allergens, *said.only_sure_if_jain}


def promised_diet(sentence: str) -> str:
    """ "jain" for "it is Jain-friendly", and "nonveg" if it promises nothing."""
    if _is_question(sentence) or _IF_YOU.search(sentence) or not _A_DIET.search(sentence):
        return "nonveg"
    return read_wishes(sentence, set()).diet or "nonveg"


def dishes_named_in(text: str, cards: list[dict]) -> list[dict]:
    """The dishes that a text recommends or lists, in its order."""
    by_name: dict[str, list[dict]] = {}
    for card in cards:
        by_name.setdefault(_SIZE.sub("", card["name"].lower()), []).append(card)
    if not by_name:
        return []
    text, named = text.lower(), []
    # The longest first, as "Paneer Biryani" is also in "Hyderabadi Paneer Biryani".
    names = "|".join(re.escape(name) for name in sorted(by_name, key=len, reverse=True))
    for found in re.finditer(names, text):
        if _NOT_THIS_ONE.search(text[: found.start()]):
            continue
        after = text[found.end() :].split("\n")[0][:50]

        def told_apart(card: dict, after=after) -> tuple[bool, bool, bool]:
            """Several restaurants sell a "Kadai Paneer", in several sizes."""
            size = _SIZE.search(card["name"].lower())
            place = re.sub(r" \d+$", "", card["restaurant_name"].lower())
            return card["price"] in amounts(after), place in text, bool(size) and size[0] in after

        best = max(by_name[found[0]], key=told_apart)
        if best not in named:
            named.append(best)
    return named


class Facts(NamedTuple):
    """What is true at the moment when a model's text is checked."""

    order_status: str | None = None  # of the order that a tool has just shown
    cart_changed: bool = False
    in_cart: Sequence[dict] = ()
    on_screen: Sequence[dict] = ()  # dish cards
    may_change: bool = False  # the model goes on after this text, so it can still add a dish
    # What code leaves out for this user anyway, so a model may say so before it has a dish.
    avoided: Collection[str] = ()
    diet: str = "nonveg"


def _promise(sentence: str, facts: Facts) -> tuple[set[str], str] | None:
    """The allergens and the diet it speaks of, beyond what code makes sure of anyway."""
    absent, kind = promised_absent(sentence) - set(facts.avoided), promised_diet(sentence)
    if absent or diet.stricter(kind, facts.diet) != facts.diet:
        return absent, kind
    return None


def _promises_too_early(sentence: str, facts: Facts) -> bool:
    """ "It has no nuts", about an order that the next step may change."""
    promise = facts.may_change and _promise(sentence, facts)
    return bool(promise) and not _named(sentence, facts)


def _named(sentence: str, facts: Facts) -> list[dict]:
    dishes = [*facts.in_cart, *facts.on_screen]
    return [dish for dish in dishes if dish["name"].lower() in sentence.lower()]


def _broken_promise(sentence: str, facts: Facts) -> str | None:
    """ "It has no nuts", when the menu lists nuts, or when there is no dish to speak of."""
    promise = _promise(sentence, facts)
    if promise is None:
        return None
    absent, kind = promise
    for shown in _named(sentence, facts) or facts.in_cart or facts.on_screen:
        name, dish = shown["name"], SimpleNamespace(**shown)
        if inside := sorted(absent & diet.dish_allergens(dish)):
            return f"{name} contains {diet.in_words(inside)}."
        if (unlisted := sorted(absent - set(diet.ALLERGENS))) and not dish.jain_friendly:
            return f"The menu doesn't say if {name} has {listed(unlisted, 'or')}."
        if not diet.fits_diet(kind, dish):
            return f"The menu doesn't mark {name} as {diet.DIET_NAMES[kind]}."
    if facts.in_cart or facts.on_screen:
        return None
    return "There is no dish yet, so don't say what it is or contains."


def amounts(text: str) -> set[int]:
    found = [before or after for before, after in _AMOUNT.findall(text)]
    return {int(amount.replace(",", "")) for amount in found}


def _minutes(text: str) -> set[int]:
    return {int(number) for found in _MINUTES.findall(text) for number in found if number}


class ModelText:
    """Passes a model's text on, sentence by sentence, while it is still being written.

    A sentence with a price, a rating or a time that no tool gave is dropped, and so is one about
    something that the menus don't tell. Claims, names that no tool gave and questions wait until
    the tool calls of the same message have run.
    """

    def __init__(
        self,
        say: Callable[[str], None],
        has_read: str,
        menu: Menus,
        cannot_check: Iterable[str] = (),
        wait: bool = False,
        said: str = "",
        in_english: bool = False,
    ):
        self._say = say
        self._said = said.lower()  # for the same message, so that it isn't said twice
        self._in_english = in_english
        self._menu = menu
        self._words_read = set(tokens(has_read))
        self._wait = wait  # show nothing yet, as it may all be a guess
        self._last_character = ""
        self._prices = {n * a for a in amounts(has_read) for n in range(1, 11)}
        self._ratings = set(_RATING.findall(has_read))
        self._minutes = {m + rounded for m in _minutes(has_read) for rounded in range(-3, 4)}
        self._cannot_check = tuple(cannot_check)
        self._unfinished = ""
        self._held: list[str] = []
        self.shown = False  # at least one sentence
        self.asked = False  # with a question that is shown
        self.asked_in_vain = False  # with one that was cut off
        self.put_off = False  # with "I'll find something". Nobody gets to read that
        self.in_hindi = False  # to someone who writes English. Nobody gets to read that either

    def add(self, piece: str) -> None:
        self._unfinished += re.sub(r"[*`#]+", "", piece)
        *complete, self._unfinished = _SENTENCE_ENDS.split(self._unfinished)
        for sentence in complete:
            self._take(sentence)

    def _take(self, sentence: str) -> None:
        sentence = without_ids(sentence)
        if _LATER.search(sentence) and not _IF_YOU.search(sentence):
            self.put_off = True
            return
        if (
            not sentence.strip()
            or _FOR_MACHINES.search(sentence)
            or _UNSTATED.search(sentence)  # "it is halal"
            or amounts(sentence) - self._prices
            or _minutes(sentence) - self._minutes
            or set(_RATING.findall(sentence)) - self._ratings
            or any(word in sentence.lower() for word in self._cannot_check)
        ):
            return
        sentence = self._without_a_known_no(sentence)
        if not sentence:
            self.shown = True  # in code's words
            return
        acts = (claims_an_order, claims_a_cancellation, claims_a_change)
        has_acted = any(claims(sentence) for claims in acts)
        if self._in_english and not has_acted and hindi_words(sentence) > 1:
            self.in_hindi = True
            return
        is_claim = (
            has_acted
            or promised_absent(sentence)
            or self._made_up(sentence)
            or promised_diet(sentence) != "nonveg"
        )
        if self._wait or self._held or is_claim or _is_question(sentence):
            self._held.append(sentence)
        else:
            self._show(sentence)

    def _without_a_known_no(self, sentence: str) -> str:
        """ "We have no biryani here, but the Butter Chicken is great", right after code has said
        that there is no biryani, becomes "The Butter Chicken is great"."""
        no, but, rest = sentence.partition(" but ")
        if self._repeats_a_no(sentence):
            return ""
        if but and self._repeats_a_no(no):
            return sentence[: -len(sentence.lstrip())] + rest[:1].upper() + rest[1:]
        return sentence

    def _repeats_a_no(self, sentence: str) -> bool:
        """ "The Egg Dosa contains egg, so I can't get you that", right after code has said so."""
        if not self._said or _is_question(sentence) or not _A_NO.search(sentence):
            return False
        text = re.sub("['’]", "", sentence.lower())
        if any(name in text and name not in self._said for name in self._menu.names):
            return False  # "The Plain Dosa has no egg"
        words = [w for w in tokens(text) if not (is_everyday(w) or w in ("no", "not", "without"))]
        return bool(words) and set(tokens(self._said)).issuperset(words)

    def _made_up(self, sentence: str) -> str | None:
        """ "Tofu Butter Masala": no menu mentions tofu, and nor does anything it has read."""
        for found in _NAME.finditer(sentence):
            name, starts = found[0].lower(), not re.search(r"\w", sentence[: found.start()])
            if starts and name.partition(" ")[2] in self._menu.names:
                continue  # "Relish Kadai Paneer"
            unknown = read_wishes(name, self._menu.vocabulary).unknown
            if name not in self._menu.names and set(tokens(" ".join(unknown))) - self._words_read:
                return found[0]
        return None

    def _show(self, sentence: str) -> None:
        if self._last_character.strip() and sentence.lstrip() == sentence:
            sentence = " " + sentence  # the space went with a sentence that was dropped
        self._last_character, self.shown = sentence[-1], True
        self._say(sentence)

    def finish(self, facts: Facts, *, questions: bool) -> str | None:
        """Lets the held sentences go, up to the first one that is false. Returns what is wrong
        with that one. With `questions` off, the text also stops at the first question.
        """

        def wrong_with(sentence: str) -> str | None:
            if claims_an_order(sentence) and facts.order_status in (None, "CANCELLED"):
                return "Nothing is ordered. Only the user's yes to a preview places an order."
            if claims_a_cancellation(sentence) and facts.order_status != "CANCELLED":
                return "Nothing is cancelled. Only cancel_order does that."
            if claims_a_change(sentence) and not (
                facts.cart_changed
                or any(line["name"].lower() in sentence.lower() for line in facts.in_cart)
            ):
                return "The cart did not change. If they asked for a change, use add_to_cart."
            if name := self._made_up(sentence):
                return f"No menu has {name}. Name only what a tool gave you."
            return _broken_promise(sentence, facts)

        self._take(self._unfinished)
        held = [s for s in self._held if not _promises_too_early(s, facts)]
        self._held, self._unfinished = [], ""
        wrong = next(filter(None, map(wrong_with, held)), None)
        for sentence in held:
            if wrong_with(sentence):
                break
            if _is_question(sentence):
                if wrong or not questions:  # after something false, the model answers once more
                    self.asked_in_vain = True
                    break
                self.asked = True
            self._show(sentence)
        return wrong


def _is_question(sentence: str) -> bool:
    return sentence.rstrip("\"' )").endswith(("?", "？"))
