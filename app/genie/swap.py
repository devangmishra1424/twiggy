"""Puts another dish in the place of one in the cart: "swap the paneer for something less spicy".

Said as plainly as that, it needs no model (commands.py). The plain rules also use it for looser
words.
"""

import re

from app.core import catalog
from app.core.recommend import base_name
from app.core.views import rupees
from app.core.wishes import tokens
from app.genie.turn import Turn, dishes_in_reply

_OLD_AND_NEW = re.compile(
    r"\b(?:swap|replace|change|exchange|switch)(?: out)? (?:the |my )?(?P<old>.+?) "
    r"(?:for|with|to|by) (?P<new>.+)"
)
_COMPARED = {
    "less spicy": (
        r"\b(?:less spicy|milder|not (?:so|as|that|too) spicy|too (?:spicy|hot)|"
        r"kam (?:teekha|spicy))\b"
    ),
    "spicier": r"\b(?:spicier|more spicy|hotter|(?:zyada|aur) (?:teekha|spicy))\b",
    "cheaper": r"\b(?:cheaper|less expensive|too (?:expensive|costly|pricey)|sasta)\b",
}
_ANYTHING = re.compile(r"\b(?:some|any)(?:thing| other)\b")


async def swap(turn: Turn) -> bool:
    """False if the message is about something else."""
    said, lines = turn.said.lower(), turn.cart["items"]
    asked = _OLD_AND_NEW.search(said)
    compared = {name for name, pattern in _COMPARED.items() if re.search(pattern, said)}
    if asked:
        words = set(tokens(asked["old"])) - {"it", "that", "this", "one", "dish"}
        lines = [line for line in lines if words <= set(tokens(line["name"]))]
    if not lines or not (asked or (compared and not turn.wishes.dishes)):
        return False
    if len(lines) > 1:
        wanted = asked["new"] if asked else f"something {' and '.join(sorted(compared))}"
        turn.ask("Which one?", [f"Swap {line['name']} for {wanted}" for line in lines[:4]])
        return True
    [old] = lines
    if "less spicy" in compared and not old["spice_level"]:
        turn.say(f"{old['name']} is not spicy at all, by the menu.")
        await turn.show_order()
        return True

    new = re.sub("|".join(_COMPARED.values()), "", asked["new"] if asked else "")
    best = await _find_another(turn, old, new, compared)
    if best is None:
        turn.say("I found nothing like that, so I left your cart as it is.")
        await turn.show_order()
        return True
    turn.their_choice = True
    moves = best["restaurant_id"] != turn.cart["restaurant_id"]
    await turn.take_out([old["dish_id"]])
    await turn.add_all({best["dish_id"]: old["quantity"]})
    was = now = ""
    if "cheaper" in compared:
        was, now = f" ({rupees(old['unit_price'])})", f" ({rupees(best['price'])})"
    elif compared:
        was, now = (f" (spice {dish['spice_level']} of 5)" for dish in (old, best))
    place = f" from {best['restaurant_name']}" if moves else ""
    turn.say(f"I swapped {old['name']}{was} for {best['name']}{now}{place}.")
    await turn.show_order()
    return True


async def _find_another(turn: Turn, old: dict, new: str, compared: set[str]) -> dict | None:
    """From the same restaurant if the order has other dishes, and else from any."""
    here = {"restaurant_id": turn.cart["restaurant_id"], "query": new}
    alone = len(turn.cart["items"]) == 1
    if alone and not new and not _ANYTHING.search(turn.said.lower()):
        # "Make it less spicy" is still about a masala dosa.
        places = [("search_restaurants", {"query": base_name(old["name"])}), ("get_menu", here)]
    elif alone:
        places = [("get_menu", here), ("search_restaurants", {"query": new})]
    else:
        places = [("get_menu", here)]

    limits, named = _limits(turn, old, compared), catalog.understand(new).dishes
    milder = old["spice_level"] - 1
    # Someone who finds 5 of 5 too hot won't be happy with 4, so first look for mild dishes.
    spice = dict.fromkeys([min(2, milder), milder]) if "less spicy" in compared else [5]
    in_cart = {line["dish_id"] for line in turn.cart["items"]}
    for tool, wanted in places:
        for most in spice:
            result = await turn.find(tool, wanted | limits | {"max_spice_level": most})
            dishes, exact = dishes_in_reply(result)
            others = [dish for dish in dishes if dish["dish_id"] not in in_cart]
            # Nobody who chose a veg dish should get prawns for it, unless they ask for prawns.
            alike = [dish for dish in others if _is_as_strict(dish, old)]
            others = alike or (others if named else [])
            if exact and others:
                return _closest(others, old, turn.cart["restaurant_id"])
    return None


def _is_as_strict(dish: dict, old: dict) -> bool:
    kinds = ["veg", "egg", "nonveg"]
    return kinds.index(dish["veg_type"]) <= kinds.index(old["veg_type"])


def _limits(turn: Turn, old: dict, compared: set[str]) -> dict[str, int]:
    limits: dict[str, int] = {}
    if "spicier" in compared:
        limits["min_spice_level"] = min(5, old["spice_level"] + 1)
    prices = [old["unit_price"] - 1] if "cheaper" in compared else []
    if turn.memory.limit:  # what they named earlier leaves this much for each portion
        others = turn.cart["total"] - old["unit_price"] * old["quantity"]
        prices.append((turn.memory.limit - others) // old["quantity"])
    if prices and min(prices) > 0:
        limits["max_price"] = min(prices)
    return limits


def _closest(dishes: list[dict], old: dict, here: str) -> dict:
    like = set(tokens(old["name"]))
    if all(dish["restaurant_id"] == here for dish in dishes):  # a search ranks them itself
        dishes = sorted(dishes, key=lambda dish: -dish["rating"])
    return min(
        dishes,
        key=lambda dish: (dish["restaurant_id"] != here, -len(like & set(tokens(dish["name"])))),
    )
