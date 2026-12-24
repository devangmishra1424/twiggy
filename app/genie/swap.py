"""Puts another dish in the place of one in the cart: "swap the paneer for something less spicy".

Said as plainly as that, it needs no model (commands.py). The plain rules also use it for looser
words.
"""

import re
from collections.abc import Sequence

from app.core import catalog, menus
from app.core.recommend import base_name
from app.core.views import rupees
from app.core.wishes import tokens
from app.genie import speak
from app.genie.turn import Turn, dishes_in_reply

OLD_AND_NEW = re.compile(
    r"\b(?:swap|replace|change|exchange|switch)(?: out)? (?:the |my )?(?P<old>.+?) "
    r"(?:for|with|to|by) (?P<new>.+)"
)
_COMPARED = {
    "less spicy": (
        r"\b(?:less spicy|milder|not (?:so|as|that|too) spicy|too (?:spicy|hot)|"
        r"kam (?:teekh[aei]|tikha|spicy|mirchi?))\b"
    ),
    "spicier": r"\b(?:spicier|more spicy|hotter|(?:zyada|aur) (?:teekh[aei]|tikha|spicy))\b",
    "cheaper": (
        r"\b(?:cheaper|less expensive|too (?:expensive|costly|pricey)|sast[aei]|"
        r"(?:bahut|zyada|kaafi) m[ae]h[ae]?ng[aei])\b"
    ),
}
_ANYTHING = re.compile(r"\b(?:some|any)(?:thing| other)\b")


def compares(said: str) -> set[str]:
    """What should be different: "cheaper", "less spicy" or "spicier"."""
    return {name for name, pattern in _COMPARED.items() if re.search(pattern, said)}


async def swap(turn: Turn, named: Sequence[dict] = ()) -> bool:
    """False if the message is about something else. `named` are the dishes that make room, if it
    says which."""
    said, lines = turn.said.lower(), turn.cart["items"]
    asked, compared = OLD_AND_NEW.search(said), compares(said)
    if not named and not asked:  # "something cheaper" is not about the plate of a friend
        own = [
            line for line in lines if line["quantity"] > turn.for_friends.get(line["dish_id"], 0)
        ]
        lines = own or lines
    elif not named and set(tokens(asked["old"])) - {"it", "that", "this", "one", "dish"}:
        lines = turn.in_cart(asked["old"])
    lines = list(named) or lines
    if not lines or not (named or asked or (compared and not turn.wishes.dishes)):
        return False
    if "less spicy" in compared:
        spicy = [line for line in lines if line["spice_level"] > 1]
        spicy = spicy or [line for line in lines if line["spice_level"]]
        if not spicy:
            names = [line["name"] for line in lines]
            are = "are" if len(names) > 1 else "is"
            turn.say(f"{speak.listed(names)} {are} not spicy at all, by the menu.")
            await turn.show_order()
            return True
        lines = spicy  # in an order of a curry and plain rice, "less spicy" is about the curry
    if len(lines) > 1:
        wanted = asked["new"] if asked else f"something {' and '.join(sorted(compared))}"
        turn.ask("Which one?", [f"Swap {line['name']} for {wanted}" for line in lines[:4]])
        return True
    [old] = lines
    new = re.sub("|".join(_COMPARED.values()), "", asked["new"] if asked else "")
    best = await _find_another(turn, old, new, compared)
    if best is None:
        different = " and ".join(sorted(compared)) or "like that"
        turn.say(f"I found nothing {different}, so {old['name']} stays in your cart.")
        await turn.show_order()
        return True
    turn.their_choice = True
    moves = best["restaurant_id"] != turn.cart["restaurant_id"]
    await turn.exchange(old, best["dish_id"])
    was = now = ""
    if "cheaper" in compared:
        was, now = f" ({rupees(old['unit_price'])})", f" ({rupees(best['price'])})"
    elif compared:
        was, now = (f" (spice {dish['spice_level']} of 5)" for dish in (old, best))
    if "less spicy" in compared:
        turn.memory.max_spice = best["spice_level"]
    elif "spicier" in compared:
        turn.memory.max_spice = None
    place = f" from {best['restaurant_name']}" if moves else ""
    turn.say(f"I swapped {old['name']}{was} for {best['name']}{now}{place}.")
    await turn.show_order()
    return True


def not_in_the_cart(turn: Turn) -> str | None:
    """The paneer in "swap the paneer for something else", if the cart has other food."""
    asked = OLD_AND_NEW.search(turn.said.lower())
    old = catalog.understand(asked["old"]) if asked and turn.cart["items"] else None
    is_there = asked and turn.in_cart(asked["old"])
    return asked["old"] if old and old.dishes and not old.unknown and not is_there else None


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
    spice = _how_spicy(turn, old["spice_level"], compared, named=bool(named))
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
                return _closest(others, old, turn)
    return None


def _how_spicy(turn: Turn, level: int, compared: set[str], named: bool) -> list[int]:
    """The most of it, from 0 to 5. If the first finds nothing, the next one counts."""
    if "less spicy" in compared:  # who finds 5 of 5 too hot won't be happy with 4
        return sorted({min(2, level - 1), level - 1})
    if "spicier" in compared or named or turn.most_spice is None:
        return [5]
    return [turn.most_spice]  # "less spicy", and then "something cheaper": they want both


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


def _closest(dishes: list[dict], old: dict, turn: Turn) -> dict:
    here = turn.cart["restaurant_id"]
    cuisine = menus.current().restaurant(here).cuisine
    kind, name = set(tokens(base_name(old["name"]))), set(tokens(old["name"]))
    others = turn.cart["total"] - old["unit_price"] * old["quantity"]
    budget = turn.user.budget or float("inf")
    if all(dish["restaurant_id"] == here for dish in dishes):  # a search ranks them itself
        dishes = sorted(dishes, key=lambda dish: -dish["rating"])

    def how_far(dish: dict) -> tuple:
        """Only what they asked for should change, and the rest as little as possible."""
        words = set(tokens(dish["name"]))
        return (
            others + dish["price"] * old["quantity"] > budget,
            dish["restaurant_id"] != here,
            menus.current().restaurant(dish["restaurant_id"]).cuisine != cuisine,
            -len(kind & words),
            max(0, dish["price"] - old["unit_price"]) // 50,  # a few rupees more don't matter
            -len(name & words),  # the same size, if there is one
        )

    return min(dishes, key=how_far)
