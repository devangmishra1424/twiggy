"""Genie without a model: read the request, pick a dish, show the order.

This takes over when there are no keys or every free model is out of quota, so the live site keeps
working. It is also the yardstick in the evals: a model has to do better to be worth its cost.
"""

import re

from app.core import catalog, diet, menus
from app.core.cart import MAX_QUANTITY
from app.core.match import named_places
from app.core.views import rupees
from app.core.wishes import MEAT, Wishes, food_words, tokens
from app.genie import commands, listen, speak
from app.genie.listen import Command
from app.genie.memory import Waiting
from app.genie.turn import Turn

_JUST_LOOKING = re.compile(
    r"\b(?:show|list|options?|what|which|suggest\w*|recommend|ideas?|browse|dikhao|batao|kya)\b"
)
_WANTS_IT = re.compile(r"\b(?:order|get|add|give|need|chahiye|mangwa\w*|manga\w*)\b")
_SOMETHING_ELSE = re.compile(
    r"\b(?:something|anything|somewhere|kuch) (?:else|different|aur)\b"
    r"|\bdifferent (?:one|place|dish|restaurant)\b"
    r"|\b(?:other|another|more) (?:options?|dish(?:es)?|restaurants?|places?|kitchen)\b"
)
_SWAP = re.compile(
    r"\b(?:swap|replace|change|exchange|switch)(?: out)? (?:the |my )?(?P<old>.+?) "
    r"(?:for|with|to|by) (?P<new>.+)"
)
_COMPARED = {
    "less spicy": r"\b(?:less spicy|milder|not (?:so|as|that|too) spicy|kam (?:teekha|spicy))\b",
    "spicier": r"\b(?:spicier|more spicy|hotter|(?:zyada|aur) (?:teekha|spicy))\b",
    "cheaper": r"\b(?:cheaper|less expensive|sasta)\b",
}


async def answer(turn: Turn, portions: int = 0) -> None:
    said, wishes = turn.said.lower(), turn.wishes
    if listen.asks_about_it(said) and await _told_about_it(turn):
        return
    # "Order a dosa, I don't want onion in it" is not about an order they have.
    asks_for_food = wishes.dishes or wishes.avoid_allergens or wishes.cannot_check
    if listen.MAY_CANCEL.search(said) and (
        "cancel" in said or ("order" in said and not asks_for_food)
    ):
        if turn.waits_for("order"):
            commands.no(turn, Waiting(kind="order"))
        else:
            await commands.ask_to_cancel(turn)
        return
    if await _swapped(turn):
        return
    if _SOMETHING_ELSE.search(said):
        await _show_others(turn)
    elif turn.just_ordered and (turn.names_nothing or listen.asks_about_it(said)):
        await commands.run(turn, Command("track"))  # "how long will it take?"
    elif turn.names_nothing and turn.cart["items"]:
        await turn.show_order()
    elif turn.names_nothing and turn.memory.on_screen and not _JUST_LOOKING.search(said):
        names = dict.fromkeys(d["name"] for d in turn.memory.on_screen)
        turn.ask("Which one shall I add?", list(names)[:4])
    else:
        await _look_for_it(turn, portions)


async def _look_for_it(turn: Turn, portions: int) -> None:
    said = turn.said.lower()
    request = turn.memory.last_request or turn.said
    wishes = catalog.understand(request)
    refines = not (turn.wishes.dishes or turn.wishes.unknown or turn.wishes.usual)
    portions = portions or wishes.people or 1
    counts = {dish: wishes.portions.get(dish, portions) for dish in wishes.dishes}
    if max([portions, *counts.values()]) > MAX_QUANTITY:
        turn.say(f"I can order up to {MAX_QUANTITY} portions of one dish.")
        portions = min(portions, MAX_QUANTITY)
        counts = {dish: min(n, MAX_QUANTITY) for dish, n in counts.items()}
    in_all = (max if wishes.either else sum)(counts.values() or [portions])
    limit = {"max_price": turn.new_limit // in_all} if turn.new_limit else {}

    if turn.cart["items"] and turn.wishes.dishes and listen.ALSO.search(said):
        # "Also a raita" should come from where the rest of the order is from, if it has one.
        here = {"restaurant_id": turn.cart["restaurant_id"], "query": turn.said}
        menu = await turn.find("get_menu", here | limit)
        if dishes := sorted(menu["dishes"], key=lambda d: (-d["rating"], d["dish_id"])):
            await _add(turn, menu["restaurant"], dishes, wishes, counts, portions)
            return

    result = await turn.find("search_restaurants", {"query": request} | limit)
    turned_down = []
    if refines and turn.only_an_idea:  # "under 200 please" is about what Genie had proposed
        turned_down = [line["dish_id"] for line in turn.cart["items"]]
        await turn.take_out(turned_down)
    if not result["restaurants"]:
        if in_all > 1 and limit:
            each = rupees(limit["max_price"])
            turn.say(f"For {in_all} portions within {rupees(turn.new_limit)}, one can cost {each}.")
        portions = in_all if len(counts) == 1 else portions
        _offer_the_closest(turn, result, portions, turned_down)
    elif _JUST_LOOKING.search(said) and not _WANTS_IT.search(said):
        _let_them_choose(turn)
    elif refines and turn.cart["items"]:
        _let_them_choose(turn)
    else:
        place = result["restaurants"][0]
        await _add(turn, place, place["matching_dishes"], wishes, counts, portions)


def _let_them_choose(turn: Turn) -> None:
    turn.ask("Here is what fits best. Which one shall I add?", [])


async def _show_others(turn: Turn) -> None:
    """ "Something else": the same request, without the dishes they have seen already."""
    seen, request = list(turn.memory.seen), turn.memory.last_request
    place = named_places(request, menus.current().restaurants)
    here = [r.id for r in place.places if r.city == turn.user.city and r.is_open]
    if here:
        menu = {"restaurant_id": here[0], "query": place.rest}
        found = (await turn.find("get_menu", menu, skip=seen))["dishes"]
    else:
        again = {"query": request, "limit": 20}
        found = (await turn.find("search_restaurants", again, skip=seen))["restaurants"]
    if found:
        if turn.only_an_idea:
            await turn.take_out(line["dish_id"] for line in turn.cart["items"])
        _let_them_choose(turn)
    elif turn.cart["items"]:
        turn.say("Nothing else fits.")
        await turn.show_order()
    else:
        turn.ask("Nothing else fits. What would you like instead?", ["Surprise me"])


async def _told_about_it(turn: Turn) -> bool:
    """ "Is it spicy?", about the dish that Genie has just offered, or else about the cart."""
    offer = turn.waiting if turn.waits_for("add") else None
    dishes = offer.dishes if offer else [line["dish_id"] for line in turn.cart["items"]]
    for dish_id in dishes:
        dish = menus.current().dish[dish_id]
        kind = {"veg": "vegetarian", "egg": "with egg", "nonveg": "not vegetarian"}[dish.veg_type]
        inside = diet.in_words(sorted(diet.dish_allergens(dish)))
        turn.say(
            f"{dish.name}: {rupees(dish.price)}, {kind}, spice {dish.spice_level} of 5, "
            f"{f'contains {inside}' if inside else 'no listed allergens'}."
        )
    if offer:
        turn.ask("Shall I add it?", ["Yes, add it", "No, something else"], offer)
    elif dishes:
        await turn.show_order()
    return bool(dishes)


# --- Adding ---


async def _add(
    turn: Turn,
    place: dict,
    dishes: list[dict],
    wishes: Wishes,
    counts: dict[str, int],
    portions: int,
) -> None:
    chosen: dict[str, int] = {}
    missing = []
    for wanted, count in counts.items():
        words = set(tokens(wanted))
        # In "a chicken biryani and a veg biryani", the veg is only about the second one.
        its_diet = wishes.diet if wishes.diet and not words & MEAT else "nonveg"
        fits = [
            d["dish_id"]
            for d in dishes
            if words <= food_words(d["name"], place["cuisine"])
            and d["dish_id"] not in chosen
            and diet.fits_diet(its_diet, menus.current().dish[d["dish_id"]])
        ]
        if fits:
            chosen[fits[0]] = count
        else:
            missing.append(wanted if its_diet == "nonveg" else f"{its_diet} {wanted}")
    if not chosen:  # no dish was named, or its words are spread over the name and the cuisine
        chosen, missing = {dishes[0]["dish_id"]: next(iter(counts.values()), portions)}, []

    if wishes.either:
        chosen, missing = dict([next(iter(chosen.items()))]), []

    names = {d["dish_id"]: d["name"] for d in dishes}
    picked = f"I picked {speak.listed(names[d] for d in chosen)} from {place['name']}"
    reasons = speak.listed(r[0].lower() + r[1:] for r in dishes[0].get("why", []))
    if not await turn.add_all(chosen):
        return
    turn.say(f"{picked}: {reasons}." if reasons else f"{picked}.")
    if missing:
        turn.say(f"They have no {speak.listed(missing)} that fits.")
    await turn.show_order()


def _offer_the_closest(turn: Turn, result: dict, portions: int, turned_down: list[str]) -> None:
    if note := speak.for_person(result["note"] or ""):
        turn.say(note)
    known = {*turned_down, *(line["dish_id"] for line in turn.cart["items"])}
    offers = [d for d in result["alternatives"] if d["dish_id"] not in known]
    if turn.new_limit:  # a limit they named is firm, so what is within it comes first
        offers.sort(key=lambda d: d["price"] * portions > turn.new_limit)
    if offers:
        here = [d for d in offers if d["restaurant_id"] == turn.cart["restaurant_id"]]
        best = (here or offers)[0]
        turn.ask(
            f"The closest I can offer is {best['name']} from {best['restaurant_name']} for "
            f"{rupees(best['price'])}. Shall I add it?",
            ["Yes, add it", "No, something else"],
            Waiting(kind="add", dishes={best["dish_id"]: portions}),
        )
    else:
        sorry = "" if note else "Nothing like that fits what you told me. "
        turn.ask(f"{sorry}What else would you like?", [])


# --- "Swap the paneer for something less spicy" ---


async def _swapped(turn: Turn) -> bool:
    said, lines = turn.said.lower(), turn.cart["items"]
    asked = _SWAP.search(said)
    compared = {name for name, pattern in _COMPARED.items() if re.search(pattern, said)}
    if asked:
        words = set(tokens(asked["old"])) - {"it", "that", "this", "one", "dish"}
        lines = [i for i in lines if words <= set(tokens(i["name"]))]
    if len(lines) != 1 or not (asked or (compared and not turn.wishes.dishes)):
        return False
    old = lines[0]

    limits: dict[str, int] = {}
    if "spicier" in compared:
        limits["min_spice_level"] = min(5, old["spice_level"] + 1)
    if "cheaper" in compared:
        limits["max_price"] = old["unit_price"] - 1
    new = re.sub("|".join(_COMPARED.values()), "", asked["new"] if asked else "")
    here = {"restaurant_id": turn.cart["restaurant_id"], "query": new}
    # Someone who finds 5 of 5 too hot won't be happy with 4, so first look for mild dishes.
    milder = old["spice_level"] - 1
    for most in (min(2, milder), milder) if "less spicy" in compared and milder >= 0 else (5,):
        menu = await turn.find("get_menu", here | limits | {"max_spice_level": most})
        if menu["dishes"]:
            break
    like = set(tokens(old["name"]))
    others = sorted(
        (d for d in menu["dishes"] if d["dish_id"] != old["dish_id"]),
        key=lambda d: (-len(like & set(tokens(d["name"]))), -d["rating"], d["dish_id"]),
    )
    if not others:
        place = turn.cart["restaurant_name"]
        turn.say(f"{place} has nothing like that, so I left your cart as it is.")
        await turn.show_order()
        return True
    best = others[0]
    turn.their_choice = True
    await turn.take_out([old["dish_id"]])
    await turn.add_all({best["dish_id"]: old["quantity"]})
    if compared == {"cheaper"}:
        was, now = rupees(old["unit_price"]), rupees(best["price"])
    else:
        was, now = (f"spice {dish['spice_level']} of 5" for dish in (old, best))
    turn.say(f"I swapped {old['name']} ({was}) for {best['name']} ({now}).")
    await turn.show_order()
    return True
