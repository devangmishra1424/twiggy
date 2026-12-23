"""Finds out whether a food that no menu mentions is another word for one of our allergens.

"No verkadalai" means no peanuts. A model may know that where our word list does not. The answer can
only add a rule, so a wrong one costs some choice and never someone's health.
"""

import re

from app.core import diet
from app.genie import models
from app.genie.turn import Turn

_QUESTION = f"""\
People in India tell a food app what they can't eat, in any language. For each word below, name \
the allergens that it always contains, out of these: {", ".join(diet.ALLERGENS)}. Answer with one \
line for each word, such as "paneer: dairy", "sesame: none" or "quickly: not food", and nothing \
else."""
_LONGEST_WAIT = 6  # seconds. After that they hear that the menus don't say it.

_answers: dict[str, list[str] | None] = {}  # None for a word that is no food


async def recognise(turn: Turn) -> None:
    """Moves words from "can't check" to the allergens they stand for, and drops what is no food."""
    wishes = turn.wishes
    if new := [word for word in wishes.cannot_check if word not in _answers]:
        await _ask_about(new, turn)
    for word in list(wishes.cannot_check):
        tags = _answers.get(word, [])
        if tags != []:
            wishes.cannot_check.remove(word)
            wishes.avoid_allergens = sorted({*wishes.avoid_allergens, *(tags or [])})


async def _ask_about(words: list[str], turn: Turn) -> None:
    question = [
        {"role": "system", "content": _QUESTION},
        {"role": "user", "content": "\n".join(words)},
    ]
    try:
        reply = await models.current().ask(
            lambda model: question, [], lambda: lambda text: None, _LONGEST_WAIT
        )
    except models.NoModel:
        return
    turn.replies.append(reply)
    if len(_answers) > 1000:
        _answers.clear()
    for word in words:
        line = re.search(rf"^\W*{re.escape(word)}\W*:(.+)", reply.text.lower(), re.MULTILINE)
        if line:
            named = re.sub(r"[ -]", "_", line[1])
            tags = [tag for tag in diet.ALLERGENS if tag in named]
            _answers[word] = None if "not_food" in named and not tags else tags
