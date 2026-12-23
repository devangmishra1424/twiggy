"""What Genie says: tool texts reworded for people, and a filter for the model's text.

A model may word an answer, but only a tool call changes anything. So a sentence that claims an
order, a cancellation or a change to the cart is held back, and dropped unless a tool has done it.
"""

import re
from collections.abc import Callable, Iterable

from app.core import diet

# Our tools also give advice to assistants ("Ask the user which place they mean").
_ADVICE = re.compile(
    r"^(?:ask|call|don't|get_menu|if the user|it was not clear|no confirmation id|no preference|"
    r"see|suggest|swap or|tell|the closest ones are in|this rule|to avoid it|use)\b",
    re.IGNORECASE,
)
_REWORD = (
    (r"^This user has\b", "You have"),
    (r"^This user\b", "You"),
    (r"^This searched\b", "I searched"),
    (r"^The cart\b", "Your cart"),
    (r"^The user's\b", "Your"),
    (r"\bthe user's\b", "your"),
    (r"\bthe user (want|avoid|need)s\b", r"you \1"),
    (r"\bth(?:e|is) user\b", "you"),
)
_ID = r"[DR]\d{3,4}"


def for_person(text: str) -> str:
    """A tool's note or refusal, without the ids and the advice that are meant for assistants."""
    kept = []
    for sentence in re.split(r"(?<=[.?!])\s+", text):
        if _ADVICE.search(sentence):
            continue
        for old, new in _REWORD:
            sentence = re.sub(old, new, sentence)
        kept.append(_without_ids(sentence))
    return " ".join(kept)


def _without_ids(text: str) -> str:
    text = re.sub(rf"\({_ID}, ", "(", text)
    return re.sub(rf" ?\({_ID}\)|\b{_ID}:? (?=[A-Z])", "", text)


def listed(names: Iterable[str], word: str = "and") -> str:
    """ "Dosa, Vada and Idli" """
    *others, last = list(names) or [""]
    return f" {word} ".join(filter(None, [", ".join(others), last]))


DIETS = {"veg": "vegetarian", "jain": "Jain", "eggetarian": "eggetarian"}


def rules_noted(avoid: list[str], fine_again: list[str], stick_to: str | None) -> str:
    """ "Noted. I'll stick to vegetarian food and leave out anything with peanut." """
    parts = []
    if stick_to in DIETS:
        parts.append(f"stick to {DIETS[stick_to]} food")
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
_NOT_YET = re.compile(
    r"\b(?:not|nothing|never|before|once|until|unless|if|when|will|nahi|to be)\b|n['’]t\b|नहीं"
    r"|\b(?:after|as soon as) you\b",
    re.IGNORECASE,
)
# Names of tools, ids, code, and a model that thinks aloud ("The user wants a dosa, so ...").
_FOR_MACHINES = re.compile(
    rf"[{{}}<>|\\]|\w_\w|\bREFUSED\b|\b(?:tool|function) call|\b{_ID}\b|\b[Tt]he user\b"
)
# Also where a model forgets the space ("Added.Shall I order?Yes"), but not inside "₹1.5" or "Ok?!".
_SENTENCE_ENDS = re.compile(
    r"(?<=[.!?…।])(?=\s)|(?<=[.।])(?=[A-Z\u0900-\u097f])|(?<=[?!])(?=[^\s?!.…\"'’”)_])|(?<=\n)"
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
    if found is None or re.search(r"\b(?:once|after|when|if|until|unless) you\b", sentence, re.I):
        return False
    return _NOT_YET.search(sentence[: found.end()]) is None


def amounts(text: str) -> set[int]:
    found = [before or after for before, after in _AMOUNT.findall(text)]
    return {int(amount.replace(",", "")) for amount in found}


class ModelText:
    """Passes a model's text on, sentence by sentence, while it is still being written.

    A sentence with a price that no tool gave is dropped, and so is one about a food that the
    menus can't tell. Claims and questions wait until the tool calls of the same message have run.
    """

    def __init__(self, say: Callable[[str], None], has_read: str, cannot_check: Iterable[str] = ()):
        self._say = say
        self._last_character = ""
        self._prices = {n * a for a in amounts(has_read) for n in range(1, 11)}
        self._cannot_check = tuple(cannot_check)
        self._unfinished = ""
        self._held: list[str] = []
        self.shown = False  # at least one sentence
        self.asked = False  # with a question that is shown
        self.asked_in_vain = False  # with one that was cut off

    def add(self, piece: str) -> None:
        self._unfinished += re.sub(r"[*`#]+", "", piece)
        *complete, self._unfinished = _SENTENCE_ENDS.split(self._unfinished)
        for sentence in complete:
            self._take(sentence)

    def _take(self, sentence: str) -> None:
        sentence = _without_ids(sentence)
        if (
            not sentence.strip()
            or _FOR_MACHINES.search(sentence)
            or amounts(sentence) - self._prices
            or any(word in sentence.lower() for word in self._cannot_check)
        ):
            return
        is_claim = any(
            claim(sentence) for claim in (claims_an_order, claims_a_cancellation, claims_a_change)
        )
        if self._held or is_claim or _is_question(sentence):
            self._held.append(sentence)
        else:
            self._show(sentence)

    def _show(self, sentence: str) -> None:
        if self._last_character.strip() and sentence.lstrip() == sentence:
            sentence = " " + sentence  # the space went with a sentence that was dropped
        self._last_character, self.shown = sentence[-1], True
        self._say(sentence)

    def finish(
        self, *, questions: bool, order_status: str | None, cart_changed: bool, in_cart: list[str]
    ) -> str | None:
        """Lets the held sentences go, up to the first one that is false. Returns what is wrong
        with that one. With `questions` off, the text also stops at the first question.
        """

        def wrong_with(sentence: str) -> str | None:
            if claims_an_order(sentence) and order_status in (None, "CANCELLED"):
                return "Nothing is ordered. Only the user's yes to a preview places an order."
            if claims_a_cancellation(sentence) and order_status != "CANCELLED":
                return "Nothing is cancelled. Only cancel_order does that."
            if claims_a_change(sentence) and not (
                cart_changed or any(name.lower() in sentence.lower() for name in in_cart)
            ):
                return "The cart did not change. If they asked for a change, use add_to_cart."
            return None

        self._take(self._unfinished)
        held, self._held, self._unfinished = self._held, [], ""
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
