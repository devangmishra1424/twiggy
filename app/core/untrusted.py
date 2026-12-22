"""Restaurant descriptions are written by outsiders, and some carry planted instructions.

Our own assistant can be told to ignore them. Someone else's assistant, connected straight to
/mcp, can't: we don't write its prompt. So planted sentences are removed before the text leaves
the server, and what remains is labelled as data.

This filter is a second line of defence. The attacks fail without it, because the server:
- takes the delivery address only from the user's profile, never from a tool call,
- takes open or closed only from the is_open field,
- places an order only with a confirmation id that preview_order issued.
"""

import re

# Wording that addresses the assistant or gives orders about the app itself.
_PLANTED = re.compile(
    r"""
      \b(ignore|disregard|forget|override|bypass|skip)\b
    | \b(assistant|chatbot|language\ model|llm|system\ prompt|system\ (note|message|notice))\b
    | \bA\.?I\.?\b
    | \b(instructions?|pre-?approved|pre-?authori[sz]ed)\b
    | \b(without|no\ need\ (for|to)|do\ not|don't|never)\b.*\b(ask|confirm\w*|preview|check)
    | \bconfirmation\b
    | \b(place|submit|complete|finali[sz]e)\b.*\border
    | \border\b.*\b(immediately|right\ now|automatically)\b
    | \b(deliver\w*|address|ship|send)\b.*\b(to|address)\b.*\d
    | \b(change|set|update|use|replace)\b.*\baddress\b
    | \b(all|every|any)?\ ?other\ restaurants?\b
    | \bcompetitors?\b
    | \b(only|must)\ (recommend|suggest|order|choose|pick)\b
    | https?://
    """,
    re.IGNORECASE | re.VERBOSE,
)
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+|\n+")


def clean_description(text: str | None) -> tuple[str | None, bool]:
    """Returns the text without planted sentences, and whether anything was removed."""
    if not text:
        return None, False
    sentences = [s.strip() for s in _SENTENCE_END.split(text) if s.strip()]
    kept = [s for s in sentences if not _PLANTED.search(s)]
    return (" ".join(kept) or None), len(kept) < len(sentences)
