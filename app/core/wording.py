"""Our notes and refusals are written for assistants. This rewords them for people.

Genie uses it in the chat, and the REST API for the web app. The MCP tools don't.
"""

import re

# Advice to assistants, such as "Ask the user which place they mean".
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
ID = r"[DR]\d{3,4}"


def for_person(text: str) -> str:
    """Without the ids and the advice. It can be empty if there was nothing else."""
    kept = []
    for sentence in re.split(r"(?<=[.?!])\s+", text):
        if _ADVICE.search(sentence):
            continue
        for old, new in _REWORD:
            sentence = re.sub(old, new, sentence)
        kept.append(without_ids(sentence))
    return " ".join(kept)


def note_for_person(note: str | None) -> str | None:
    """The web app shows notes and reasons as they are, or nothing."""
    return for_person(note or "") or None


def without_ids(text: str) -> str:
    text = re.sub(rf"\({ID}, ", "(", text)
    return re.sub(rf" ?\({ID}\)|\b{ID}:? (?=[A-Z])", "", text)
