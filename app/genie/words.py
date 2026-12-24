"""What code asks a model about words that it can't read itself.

Is an unlisted food another word for one of our allergens? "No verkadalai" means no peanuts. The
answer can only add a rule, so a wrong one costs some choice and never someone's health.

And what does a message in Tamil say? Only wishes and rules are read from the translation. A yes, a
command or "peanuts are fine again" has to be in the user's own words, as a model could make it up.
"""

import re

from app.core import catalog, diet
from app.genie import models
from app.genie.turn import Turn

_QUESTION = f"""\
People in India tell a food app what they can't eat, in any language. For each word below, name \
the allergens that it always contains, out of these: {", ".join(diet.ALLERGENS)}. Answer with one \
line for each word, such as "paneer: dairy", "sesame: none" or "quickly: not food", and nothing \
else."""
_TRANSLATE = """\
Translate this message to a food delivery app into plain English. Keep every dish, number, diet \
and allergy. Answer with the translation and nothing else."""
_LONGEST_WAIT = 6  # seconds

_answers: dict[str, list[str] | None] = {}  # None for a word that is no food


async def recognise(turn: Turn) -> None:
    """Moves words from "can't check" to the allergens they stand for. Drops what is no food."""
    wishes = turn.wishes
    if new := [word for word in wishes.cannot_check if word not in _answers]:
        await _ask_about(new, turn)
    for word in list(wishes.cannot_check):
        tags = _answers.get(word, [])
        if tags != []:
            wishes.cannot_check.remove(word)
            wishes.avoid_allergens = sorted({*wishes.avoid_allergens, *(tags or [])})


async def translate(turn: Turn) -> bool:
    """False if no model did it, so that Genie has to ask them for other words."""
    english = await _answer(turn, _TRANSLATE, turn.message)
    if not english.strip():
        return False
    turn.read(english.strip()[:500])
    # What code could read itself counts in any case.
    known = catalog.understand(turn.said).avoid_allergens
    turn.wishes.avoid_allergens = sorted({*turn.wishes.avoid_allergens, *known})
    return True


async def _answer(turn: Turn, task: str, words: str) -> str:
    question = [{"role": "system", "content": task}, {"role": "user", "content": words}]
    chain = models.current()
    try:
        reply = await chain.ask(
            lambda model: question, [], lambda: lambda text: None, _LONGEST_WAIT
        )
    except models.NoModel:
        turn.no_model = not chain.awake()
        return ""
    turn.replies.append(reply)
    return reply.text


async def _ask_about(words: list[str], turn: Turn) -> None:
    answer = (await _answer(turn, _QUESTION, "\n".join(words))).lower()
    if len(_answers) > 1000:
        _answers.clear()
    for word in words:
        line = re.search(rf"^\W*{re.escape(word)}\W*:(.+)", answer, re.MULTILINE)
        if line:
            named = re.sub(r"[ -]", "_", line[1])
            tags = [tag for tag in diet.ALLERGENS if tag in named]
            _answers[word] = None if "not_food" in named and not tags else tags
