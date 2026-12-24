"""What to have next: "What do you feel like?", and all that people say about the cards that Genie
shows then, such as "the second one", "something else" or "the first one is too spicy"."""

import re
from collections.abc import Iterable, Sequence

from app import db
from app.core import catalog, diet, menus
from app.core.match import named_places
from app.core.wishes import Wishes
from app.genie import listen, phrases
from app.genie.memory import Waiting
from app.genie.swap import compares
from app.genie.turn import Turn, dishes_in_reply

_HELLO = re.compile(
    r"^\W*(?:hi+|hello|hey+|namaste|namaskar\w*|vanakkam|salaam|"
    r"good (?:morning|afternoon|evening))\b"
)
_SEEN_ALL = "You have seen everything that fits."
_IN_WORDS = {"Desserts": "desserts", "Biryani": "biryanis", "Healthy": "healthy dishes"}


async def ask_what(turn: Turn) -> None:
    if _HELLO.search(turn.said.lower()):
        turn.say("Hi! I find food that suits you, fill your cart and order once you say yes.")
    async with db.transaction() as session:
        cuisines = await catalog.cuisines_for(session, turn.user, turn.against_chat_rules)
    people = turn.wishes.people or 1  # "dinner for four"
    usual = ["My usual"] if turn.usual and people == 1 else []
    turn.ask(
        "What do you feel like?",
        [
            *usual,
            *cuisines[: 3 - len(usual)],
            "Surprise me" if people == 1 else "A mix for everyone",
        ],
        Waiting(kind="quantity", quantity=people) if people > 1 else None,
    )


async def pick(turn: Turn, chosen: Iterable[dict], number: int = 0) -> None:
    """ "The second one", or "two of the cheapest"."""
    lines, wanted = turn.cart["items"], turn.wanted()
    first, *more = chosen
    old = [line for line in lines if line["dish_id"] in _replaced_by_a_pick(turn)]
    if old and not turn.only_an_idea:
        await turn.exchange(old[0], first["dish_id"], number or turn.wishes.people or 0)
        turn.say(f"I took {old[0]['name']} out.")
    else:
        if turn.only_an_idea:  # they choose for themselves
            await turn.take_out(line["dish_id"] for line in lines)
        more = [first, *more]
    await turn.add_all({x["dish_id"]: number or wanted.portions_of(x["name"]) for x in more})
    turn.their_choice = True
    await turn.finish(show_order=True)


async def choose_for_them(turn: Turn) -> None:
    """ "Which one shall I add?" "You choose." """
    best = turn.memory.on_screen[0]
    turn.say_why([best], best["restaurant_name"])
    await pick(turn, [best])
    turn.their_choice = False


def are_meant(turn: Turn) -> bool:
    """ "Something cheaper" is about the cards, and "make it cheaper" about the cart."""
    about_the_cart = phrases.CHANGES_IT.match(phrases.clean(turn.said))
    return turn.waits_for("card") and bool(turn.memory.on_screen) and not about_the_cart


async def narrow_down(turn: Turn, named: Sequence[dict] = ()) -> None:
    """ "Not the first one", "the second one is too spicy" or "something cheaper"."""
    shown, compared = turn.memory.on_screen, compares(turn.said.lower())
    than, limits = named or shown, limits_of(turn)
    if "cheaper" in compared:
        limits["max_price"] = min(card["price"] for card in than) - 1
    if "less spicy" in compared:
        limits["max_spice_level"] = min(card["spice_level"] for card in than) - 1
    elif "spicier" in compared:
        limits["min_spice_level"] = max(card["spice_level"] for card in than) + 1
    spice = range(limits.get("min_spice_level", 0), limits.get("max_spice_level", 5) + 1)

    def fits(card: dict) -> bool:
        cheap_enough = card["price"] <= limits.get("max_price", card["price"])
        return card not in named and cheap_enough and card["spice_level"] in spice

    left, these = [card for card in shown if fits(card)], "Then these are left."
    if not (left or compared):
        await show_others(turn)
        return
    if "less spicy" in compared and spice:
        turn.memory.max_spice = spice[-1]
    different = " and ".join(sorted(compared))
    if not left and spice and limits.get("max_price", 1) > 0:
        wanted = {"query": turn.memory.last_request, "limit": 20, **limits}
        found = await turn.look_up("search_restaurants", wanted, Wishes(), skip=turn.memory.seen)
        left = [card for card in dishes_in_reply(found)[0] if fits(card)]
        these = f"These are {different}."
    if left:
        turn.show_cards(left)
    instead = turn.waiting.dishes if turn.waits_for("card") else {}
    turn.let_them_choose(instead, these=these if left else f"I found nothing {different}.")


def _replaced_by_a_pick(turn: Turn) -> dict[str, int]:
    """The dish that they want something else for. "The second one as well" replaces nothing."""
    if not turn.waits_for("card") or listen.ALSO.search(turn.said.lower()):
        return {}
    return turn.waiting.dishes


async def show_others(turn: Turn) -> None:
    """ "Something else": the same request, without the dishes they have seen already."""
    seen, request = list(turn.memory.seen), turn.memory.last_request
    lines, instead = turn.cart["items"], _replaced_by_a_pick(turn)
    if turn.waits_for("order") and len(lines) == 1:  # "Shall I place it?" "Something else"
        instead = {lines[0]["dish_id"]: 0}
    these = "Here is what fits best."
    place = named_places(request, menus.current().restaurants)
    here = [r.id for r in place.places if r.city == turn.user.city and r.is_open]
    if here:
        menu = {"restaurant_id": here[0], "query": place.rest}
        found = (await turn.find("get_menu", menu, skip=seen))["dishes"]
    else:
        again = {"query": request, "limit": 20, **limits_of(turn)}
        found = (await turn.find("search_restaurants", again, skip=seen))["restaurants"]
        # They saw every kadai paneer. If nothing has to stay in the cart, any restaurant will do.
        any_place = turn.only_an_idea or instead or not lines
        if not found and any_place and (kitchen := _kitchen_in_view(turn)):
            kind = catalog.understand(request).diet or "nonveg"
            only = "" if kind == "nonveg" else f", only {diet.DIET_NAMES[kind].lower()}"
            again["query"] = f"{kitchen}{only}"
            found = (await turn.find("search_restaurants", again, skip=seen))["restaurants"]
            these = f"{_SEEN_ALL} Here are other {_IN_WORDS.get(kitchen, kitchen + ' dishes')}."
    if found:
        if turn.only_an_idea:
            instead = None
            await turn.take_out(line["dish_id"] for line in lines)
        turn.let_them_choose(instead, these)
        return
    turn.say(_SEEN_ALL)
    await (turn.show_order() if turn.cart["items"] else ask_what(turn))


def _kitchen_in_view(turn: Turn) -> str | None:
    """The cuisine of what is in the cart or on the screen."""
    for dish in [turn.cart, *turn.memory.on_screen]:
        if dish["restaurant_id"]:
            return menus.current().restaurant(dish["restaurant_id"]).cuisine
    return None


def limits_of(turn: Turn) -> dict:
    """What a dish may cost and so on. "For 3 under 900" leaves 300 for each."""
    wishes, limit = catalog.understand(turn.memory.last_request), turn.memory.limit
    limits = {
        "max_price": limit // turn.wanted().in_all if limit else wishes.max_price,
        "max_eta_minutes": wishes.max_eta_minutes,
        "min_rating": wishes.min_rating,
        "min_spice_level": wishes.min_spice_level,
        "max_spice_level": turn.most_spice,
    }
    return {name: said for name, said in limits.items() if said is not None}
