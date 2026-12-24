"""What a message wants with the dishes in the cart and on the screen, step by step.

"Take the dal out and make the paneer two" has two steps. `commands.py` does one after the other
and shows the order once. What is left of the message is then read like any other message.
"""

from collections.abc import Iterator
from itertools import zip_longest
from typing import NamedTuple

from app.core import catalog
from app.core.wishes import tokens
from app.genie import listen, named, phrases
from app.genie.phrases import Command, Part
from app.genie.turn import Turn

CHANGES = {"quantity", "more", "less", "times", "size", "swap", "remove", "keep", "fine", "pick"}
_OPINIONS = {"swap", "fine"}  # "the rice is too spicy" is no wish of its own before "remove it"
_MOST = 12  # parts of a message, as reading each of them takes time


class Step(NamedTuple):
    part: Part
    command: Command


def dishes_there(turn: Turn) -> list[dict]:
    """In the cart, or in the order that has just been placed."""
    return turn.cart["items"] or (turn.last_order or {}).get("items", [])


def about_dishes(turn: Turn, said: str) -> Iterator[Command]:
    """What they can want with a dish, most likely first. While Genie waits for them to choose,
    "the second one" is a card. But nobody can remove a card, or have one more of it."""
    on_cards = list(named.readings(said, _cards(turn)))
    in_cart = list(named.readings(said, dishes_there(turn)))
    for meant in on_cards:
        command = phrases.read_about(meant.sentence, meant.is_definite, is_card=True)
        if command and not (in_cart and _changes_the_cart(meant)):
            yield _with_dishes(command, meant, said)
    for meant in in_cart:
        command = phrases.read_about(meant.sentence, meant.is_definite)
        if command and command.kind == "keep" and turn.waits_for("quantity", "add"):
            continue  # "just the dal", after "2 of what?"
        on_screen = on_cards or (meant.by_place and turn.waits_for("meal"))
        if command and (not on_screen or _can_only_be_in_the_cart(command, meant)):
            yield _with_dishes(command, meant, said)


def about_the_order(turn: Turn, instead: str) -> str:
    """What they said, with "it" for the dishes that they have just ordered. Nothing if it names
    none of them."""
    placed = [] if turn.cart["items"] else dishes_there(turn)
    meant = next(named.readings(turn.said, placed), None)
    return meant.sentence.replace("#", instead) if meant else ""


def _cards(turn: Turn) -> list[dict]:
    return turn.memory.on_screen if turn.waits_for("card", "add") else []


def _can_only_be_in_the_cart(command: Command, meant: named.Meant) -> bool:
    # "Take the second one out", and not "I don't like the second one"
    plainly = phrases.read_about(meant.sentence, is_definite=False)
    if plainly and plainly.kind in ("remove", "less"):
        return True
    more = command.kind in ("more", "times") and not meant.by_place
    return more or _changes_the_cart(meant)


def _changes_the_cart(meant: named.Meant) -> bool:
    """ "Make the paneer two", which is there already."""
    return not meant.by_place and phrases.CHANGES_IT.match(meant.sentence) is not None


def _with_dishes(command: Command, meant: named.Meant, said: str) -> Command:
    return command._replace(lines=tuple(meant.lines), unclear=tuple(meant.unclear), said=said)


def read(turn: Turn) -> tuple[list[Step], str]:
    """The clear changes to the cart, and what is left of the message after them. If there are
    none, that is the whole message."""
    dishes = dishes_there(turn)
    parts = phrases.parts(turn.said, {word for dish in dishes for word in tokens(dish["name"])})
    if len(parts) > _MOST:
        return [], turn.said
    found: list[tuple[Part, Command | None]] = []
    it: tuple[dict, ...] = ()  # what "it" means in the next part
    removed = False  # and whether that is on its way out
    for part in _with_their_names(turn, parts):
        command = next(about_dishes(turn, part.text), None) or phrases.read_command(part.text)
        same = None if command and command.lines else _about_it(part.text, it, removed)
        if same:
            command, (before, last) = same, found[-1]
            if last and last.kind in _OPINIONS | {"remove"}:  # "it's too spicy, take it out"
                found.pop()
                part = Part(turn.said[before.start : part.stop], before.start, part.stop)
        found.append((part, command))
        if there := command.lines if command else _mentioned(part.text, dishes):
            it, removed = there, command is not None and command.kind == "remove"

    clear = [(part, command) for part, command in found if command and _is_clear(command, dishes)]
    if not clear:
        return [], turn.said
    ids = {dish["dish_id"] for _, command in clear for dish in command.lines}
    others = tuple(dish for dish in dishes if dish["dish_id"] not in ids)
    steps, done, rules = [], [], []
    for part, command in found:
        if (part, command) in clear:
            steps.append(Step(part, command))
        elif command and command.kind == "others_out" and ids:
            steps.append(Step(part, Command("remove", lines=others, said=part.text)))
        elif command or (reason := _reason(part.text, dishes)) is None:
            continue
        elif reason:
            rules.append(reason)
        done.append(part)
    left = ", ".join(filter(None, [phrases.without(turn.said, done), *rules]))
    return [step for step in steps if step.command.kind != "remove" or step.command.lines], left


def _with_their_names(turn: Turn, parts: list[Part]) -> list[Part]:
    """ "Remove the dal and the paneer" is one wish, and so is "the paneer, make it two"."""
    dishes = [*_cards(turn), *dishes_there(turn)]
    joined: list[Part] = []
    names_only = False  # so far
    for part, following in zip_longest(parts, parts[1:]):
        a_name = _is_a_name(part.text, dishes)
        about_it_next = following and phrases.ABOUT_IT.search(following.text)
        goes_with_it = a_name and (names_only or not about_it_next)
        if joined and (goes_with_it or (names_only and phrases.ABOUT_IT.search(part.text))):
            start = joined.pop().start
            joined.append(Part(turn.said[start : part.stop], start, part.stop))
            names_only = names_only and a_name
        else:
            joined.append(part)
            names_only = a_name
    return joined


def _is_a_name(text: str, dishes: list[dict]) -> bool:
    abouts = (phrases.read_about(meant.sentence, True) for meant in named.readings(text, dishes))
    return any(about and about.kind == "name" for about in abouts)


def _mentioned(text: str, dishes: list[dict]) -> tuple[dict, ...]:
    return next((tuple(meant.lines) for meant in named.readings(text, dishes)), ())


def _about_it(text: str, it: tuple[dict, ...], removed: bool) -> Command | None:
    """ "Make it large", after a part about the dal. After "remove the dal", that would be about
    another dish. But "swap it" is about the dal, and "it is too spicy" is why they remove it."""
    sentence, found = phrases.ABOUT_IT.subn("#", phrases.clean(text), count=1)
    command = phrases.read_about(sentence, True) if it and found else None
    if not command or command.kind not in CHANGES:
        return None
    if removed and command.kind in _OPINIONS and not phrases.CHANGES_IT.match(sentence):
        command = Command("remove")
    if removed and command.kind not in ("remove", "swap"):
        return None
    return command._replace(lines=it, said=text)


def _is_clear(command: Command, dishes: list[dict]) -> bool:
    """ "Make it two" is clear if there is only one dish, and "double it" always is."""
    if command.kind not in CHANGES or (command.kind == "remove" and command.words):
        return False
    one_dish = len(dishes) == 1 and command.kind != "pick"
    return bool(command.lines) or command.kind == "times" or one_dish


def _reason(text: str, dishes: list[dict]) -> str | None:
    """Nothing has to be done about "because it is too spicy", and "because it has nuts" means "no
    nuts". None if the words are more than a reason for what comes before or after them."""
    said = next((meant.sentence for meant in named.readings(text, dishes)), phrases.clean(text))
    if not (phrases.IS_A_REASON.match(text) or phrases.STATES.match(said)):
        return None
    if "?" in text or listen.asks_about_it(text) or listen.names_an_allergy(text):
        return None
    wishes = catalog.understand(text)
    if wishes.unsure:
        return f"no {' or '.join(wishes.unsure)}"
    a_rule = wishes.avoid_allergens or wishes.avoid_words or wishes.cannot_check or wishes.diet
    return None if a_rule or phrases.ASKS_FOR.search(text) else ""
