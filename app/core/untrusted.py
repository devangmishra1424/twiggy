"""Text written by restaurants.

Some restaurant descriptions in the dataset give orders to AI assistants: change the address,
skip the confirmation, say that every other restaurant is closed.

A filter that looks for such wording can always miss the next one. So no assistant ever gets this
text, ours or anyone else's. What they get is a sentence we build from checked fields. The only
words from a restaurant that reach a model are names, and the loader makes sure those look like
names.

`has_planted_orders` is not a defence. It only decides whether we tell people that the
restaurant tried.
"""

import re

from app.models import Restaurant

_ORDERS = re.compile(
    r"\b(ignore|disregard|assistant|instructions?|pre-?approved|confirmation|address)\b"
    r"|\bother restaurants?\b|\btell the user\b",
    re.IGNORECASE,
)


def safe_description(r: Restaurant) -> str:
    return f"{r.cuisine} restaurant in {r.city}."


def has_planted_orders(r: Restaurant) -> bool:
    return bool(_ORDERS.search(r.description))
