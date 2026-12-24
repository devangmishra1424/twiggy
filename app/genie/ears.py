"""Turns a recording into words, for browsers that can't do it themselves.

Most browsers have speech recognition of their own, and then nothing gets here. For the others the
page records what is said, and Whisper on Groq writes it down. We keep neither.

These words go the same way as typed ones, and a "yes" places an order. So what may be a mere noise
counts as silence, and what Whisper is not sure of comes back marked, for the person to check.
"""

import logging
import re
from typing import Literal, NamedTuple

import httpx2

from app.config import get_settings
from app.core.errors import RuleError

logger = logging.getLogger(__name__)

Language = Literal["en", "hi"]
FORMATS = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "mp4", "audio/wav": "wav"}
MOST_BYTES = 512 * 1024  # The page stops after 20 seconds, which rarely takes half of this.
_SERVICE = "https://api.groq.com/openai/v1/audio/transcriptions"
# The careful one first. Each has free requests of its own, so the other one is a spare.
_MODELS = ("whisper-large-v3", "whisper-large-v3-turbo")
# Whisper spells names as it has just read them.
_SPELLING = {
    "en": "Paneer butter masala, chole bhature, masala dosa, idli, vada pav, hakka noodles, "
    "gulab jamun. No peanuts. Under ₹300. Mujhe kuch teekha chahiye.",
    "hi": "मुझे पनीर बटर मसाला चाहिए। छोले भटूरे, मसाला डोसा, बिरयानी। मूंगफली नहीं। 300 के अंदर।",
}
# It learned from films with subtitles, and hears their last lines in a noise.
_PHANTOMS = re.compile(r"subtitles? by|amara\.org|for watching|subscribe|सब्सक्राइब|देखने के लिए", re.I)
_IS_NOISE = 0.6  # from this chance on that nobody spoke. Speech has 0.1, and a silent room 0.9.
_IS_A_GUESS = -0.8  # below this average chance of its words, as a logarithm. Speech has -0.3.
_BROKEN = (httpx2.HTTPError, ValueError, TypeError, LookupError, AttributeError)


class Heard(NamedTuple):
    text: str  # empty if nobody spoke
    is_sure: bool


def can_hear() -> bool:
    return bool(get_settings().groq_api_key)


async def words_in(recording: bytes, kind: str, language: Language) -> Heard:
    if not can_hear():
        raise RuleError("CANT_HEAR", "This server can't turn speech into words.", 503)
    headers = {"Authorization": f"Bearer {get_settings().groq_api_key}"}
    async with httpx2.AsyncClient(timeout=httpx2.Timeout(4, read=10), headers=headers) as http:
        for model in _MODELS:
            how = {
                "model": model,
                "language": language,
                "prompt": _SPELLING[language],
                "temperature": "0",
                "response_format": "verbose_json",
            }
            file = (f"speech.{FORMATS[kind]}", recording, kind)
            try:
                reply = await http.post(_SERVICE, files={"file": file}, data=how)
                if reply.status_code == 400:  # an empty or broken recording
                    logger.info("%s can't read a recording: %s", model, reply.text[:300])
                    return Heard("", True)
                reply.raise_for_status()
                return _read(reply.json()["segments"], language)
            except _BROKEN as problem:
                logger.warning("%s did not listen: %r", model, problem)
    raise RuleError("CANT_HEAR", "I can't turn speech into words right now. Please type it.", 503)


def _read(parts: list[dict], language: Language) -> Heard:
    spoken = [part for part in parts if part["no_speech_prob"] < _IS_NOISE]
    text = " ".join(part["text"].strip() for part in spoken).strip()
    # What a noise is made of helps to set the two limits. The words are nobody's business.
    for part in parts:
        logger.info("Heard: %(no_speech_prob).2f that it is noise, words %(avg_logprob).2f", part)
    if _PHANTOMS.search(text) or _is_an_echo(text, language):
        return Heard("", True)
    return Heard(text, all(part["avg_logprob"] > _IS_A_GUESS for part in spoken))


def _is_an_echo(text: str, language: Language) -> bool:
    """Out of a noise, Whisper sometimes makes the words that it was given for the spelling."""
    said, given = (" ".join(re.findall(r"\w+", t.lower())) for t in (text, _SPELLING[language]))
    return len(said.split()) > 4 and said in given
