"""How many, and which size: "make it two", "one less", "double it", "a bigger one". And "undo"."""

import re

from app.core import catalog, diet, menus
from app.core.cart import MAX_QUANTITY
from app.core.recommend import base_name
from app.core.views import rupees
from app.core.wishes import tokens
from app.genie import placed
from app.genie.memory import Waiting
from app.genie.phrases import SIZES, Command
from app.genie.speak import listed
from app.genie.turn import Turn, portions_in_cart

_WORDS = {"quantity": "", "more": " more", "less": " less"}
_SIZE_WORDS = re.compile(rf"\b(?:{'|'.join(SIZES)})\b", re.IGNORECASE)


async def change(turn: Turn, command: Command) -> bool:
    """False if they name something that is not in the cart, such as "one more person"."""
    lines, number = turn.cart["items"], command.number or 1
    if command.words:
        lines = turn.in_cart(command.words)
        if len(lines) != 1:
            return False
    if command.kind != "quantity" and not lines:
        return False
    if len(lines) != 1:
        _ask_of_what(turn, command.kind, number)
        return True
    [line] = lines
    has = line["quantity"]
    wanted = {"quantity": number, "more": has + number, "less": max(0, has - number)}[command.kind]
    await _set(turn, {line["dish_id"]: wanted})
    return True


def _ask_of_what(turn: Turn, kind: str, number: int) -> None:
    counted = f"{'One' if number == 1 else number}{_WORDS[kind]}"
    shown = [line["name"] for line in turn.cart["items"] or turn.memory.on_screen]
    names = list(dict.fromkeys(shown))[:4]
    if kind == "quantity":
        turn.ask(f"{counted} of what?", names, Waiting(kind="quantity", quantity=number))
    else:
        turn.ask(f"{counted} of what?", [f"{counted} {name}" for name in names])


async def times(turn: Turn, number: int) -> None:
    """ "Double it" is about the whole order."""
    await _set(turn, {line["dish_id"]: line["quantity"] * number for line in turn.cart["items"]})


async def _set(turn: Turn, wanted: dict[str, int]) -> None:
    turn.their_choice = True
    if max(wanted.values()) > MAX_QUANTITY:
        turn.say(f"I can order up to {MAX_QUANTITY} portions of one dish.")
    else:
        for dish_id, quantity in wanted.items():
            await turn.change_cart(dish_id, quantity, "set")
    await turn.finish(show_order=True)


def ask_how_many(turn: Turn) -> None:
    """ "Change the quantity", and nothing about to how many."""
    lines, said = turn.cart["items"], turn.said.lower()
    if len(lines) == 1:
        others = [n for n in range(1, 6) if n != lines[0]["quantity"]]
        turn.ask("How many would you like?", [f"Make it {n}" for n in others[:4]])
        return
    fewer = any(word in said for word in ("reduce", "decrease", "lower", "fewer", "less"))
    how = "One less" if fewer else "One more"
    turn.ask("Of which dish?", [f"{how} {line['name']}" for line in lines[:4]])


async def resize(turn: Turn, size: str) -> bool:
    """ "Make it large": the same dish of the same kitchen, in that size. False if they mean
    something that is not in the cart."""
    rest = _SIZE_WORDS.sub(" ", turn.said)  # the menus have dishes with "large" in their name
    named = turn.in_cart(rest)
    lines = named or turn.cart["items"]
    menu, place = menus.current(), turn.cart["restaurant_id"]
    if not lines or (catalog.understand(rest).dishes and not named):
        return False
    found = {}
    for line in lines:
        same = [
            dish
            for dish in menu.dishes[place]
            if base_name(dish.name) == base_name(line["name"]) and dish.id != line["dish_id"]
            if _has_size(dish.name, size) and not _has_size(line["name"], size)
            if _may_have(turn, dish)
        ]
        if same:
            found[line["dish_id"]] = min(same, key=lambda dish: _unlike(line, dish))
    if len(found) > 1:
        names = [line["name"] for line in lines if line["dish_id"] in found]
        turn.ask("Which one?", [f"Make the {name} {size}" for name in names[:4]])
        return True
    turn.their_choice = True
    for line in lines:
        if new := found.get(line["dish_id"]):
            await turn.take_out([line["dish_id"]])
            await turn.change_cart(new.id, line["quantity"])
            was, now = rupees(line["unit_price"]), rupees(new.price)
            turn.say(f"I swapped {line['name']} ({was}) for {new.name} ({now}).")
    if not found:
        kinds = " or ".join(dict.fromkeys(base_name(line["name"]) for line in lines))
        there = [line["name"] for line in lines if _has_size(line["name"], size)]
        what = f"{there[0]} is that size already" if there else f"There is no {size} {kinds} here"
        turn.say(f"{what}.{_other_sizes(turn, lines)}")
    await turn.finish(show_order=True)
    return True


def _other_sizes(turn: Turn, lines: list[dict]) -> str:
    """The same dish on the menu of that kitchen, under its other names."""
    kinds, in_cart = {base_name(x["name"]) for x in lines}, {x["dish_id"] for x in lines}
    others = {
        f"{dish.name} for {rupees(dish.price)}": None
        for dish in sorted(menus.current().dishes[turn.cart["restaurant_id"]], key=_by_price)
        if base_name(dish.name) in kinds and dish.id not in in_cart and _may_have(turn, dish)
    }
    return f" You could have {listed(list(others)[:3], 'or')} instead." if others else ""


def _by_price(dish) -> int:
    return dish.price


def _may_have(turn: Turn, dish) -> bool:
    return not (diet.why_blocked(turn.user, dish) or turn.against_chat_rules(dish.id))


def _has_size(name: str, size: str) -> bool:
    """A dish without a size in its name counts as a regular one."""
    words = tokens(name)[len(tokens(base_name(name))) :]
    return size in words or (size == "regular" and not words)


def _unlike(line: dict, dish) -> tuple:
    return abs(dish.spice_level - line["spice_level"]), dish.price, dish.id


async def undo(turn: Turn) -> bool:
    """Puts the cart back to what it was before Genie's last change to it. False if it can't."""
    if turn.just_ordered:
        await placed.ask_to_cancel(turn)
        return True
    last, now = turn.memory.undo, portions_in_cart(turn.cart)
    if last is None or last.after != now:
        turn.say("I can only take back my own last change to your cart, and there is none.")
        return False
    turn.their_choice = True
    await turn.take_out(now.keys() - last.before.keys())
    await turn.add_all(last.before, "set")
    await turn.finish(show_order=True)
    return True
