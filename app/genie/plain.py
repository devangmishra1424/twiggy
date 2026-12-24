"""Genie without a model: read the request, pick a dish, show the order.

This takes over when there are no keys or every free model is out of quota, so the live site keeps
working. It is also the yardstick in the evals: a model has to do better to be worth its cost.
"""

import re

from app.core import diet, menus
from app.core.cart import MAX_QUANTITY
from app.core.wishes import MEAT, food_words, tokens
from app.genie import commands, contents, listen, placed, speak
from app.genie.memory import Waiting
from app.genie.phrases import Command
from app.genie.swap import not_in_the_cart, swap
from app.genie.turn import Turn, Wanted

_SOMETHING_ELSE = re.compile(
    r"\b(?:something|anything|somewhere|kuch) (?:else|different|aur)\b"
    r"|\bdifferent (?:one|place|dish|restaurant)\b"
    r"|\b(?:other|another|more) (?:options?|dish(?:es)?|restaurants?|places?|kitchen)\b"
)


async def answer(turn: Turn) -> None:
    said, wishes = turn.said.lower(), turn.wishes
    if listen.asks_about_it(said) and await contents.tell_all(turn):
        return
    # "Order a dosa, I don't want onion in it" is not about an order they have.
    asks_for_food = wishes.dishes or wishes.avoid_allergens or wishes.cannot_check
    if listen.MAY_CANCEL.search(said) and (
        "cancel" in said or ("order" in said and not asks_for_food)
    ):
        if turn.waits_for("order"):
            commands.no(turn, Waiting(kind="order"))
        else:
            await placed.ask_to_cancel(turn)
        return
    if await swap(turn):
        return
    if missing := not_in_the_cart(turn):
        turn.say(f"I don't see {missing} in your cart.")
        await turn.show_order()
        return
    if _SOMETHING_ELSE.search(said):
        await commands.show_others(turn)
    elif turn.just_ordered and (turn.names_nothing or listen.asks_about_it(said)):
        await commands.run(turn, Command("track"))  # "how long will it take?"
    elif turn.names_nothing and turn.waits_for("meal") and turn.memory.plan.meals:
        turn.which_meal()
    elif turn.names_nothing and turn.cart["items"]:
        await turn.show_order()
    elif turn.names_nothing and turn.memory.on_screen and not listen.JUST_LOOKING.search(said):
        names = dict.fromkeys(d["name"] for d in turn.memory.on_screen)
        turn.ask("Which one shall I add?", list(names)[:4], Waiting(kind="card"))
    else:
        await _look_for_it(turn)


async def _look_for_it(turn: Turn) -> None:
    said, want = turn.said.lower(), turn.wanted()
    refines = not (turn.wishes.dishes or turn.wishes.unknown or turn.wishes.usual)
    if want.too_many:
        turn.say(f"I can order up to {MAX_QUANTITY} portions of one dish.")

    if turn.cart["items"] and turn.wishes.dishes and listen.ALSO.search(said):
        # "Also a raita" should come from where the rest of the order is from, if it has one.
        here = {"restaurant_id": turn.cart["restaurant_id"], "query": turn.said}
        menu = await turn.find("get_menu", here | want.limits)
        if dishes := sorted(menu["dishes"], key=lambda d: (-d["rating"], d["dish_id"])):
            await _add(turn, menu["restaurant"], dishes, want)
            return

    result = await turn.find("search_restaurants", {"query": want.text} | want.limits)
    if refines and turn.only_an_idea:  # "under 200 please" is about what Genie had proposed
        await turn.take_out([line["dish_id"] for line in turn.cart["items"]])
    if not result["restaurants"]:
        _offer_the_closest(turn, result, want)
    elif listen.only_looks(said):
        turn.let_them_choose()
    elif refines and turn.cart["items"]:
        turn.let_them_choose()
    else:
        place = result["restaurants"][0]
        await _add(turn, place, place["matching_dishes"], want)


# --- Adding ---


async def _add(turn: Turn, place: dict, dishes: list[dict], want: Wanted) -> None:
    wishes, chosen, missing = want.wishes, {}, []
    for wanted, count in want.counts.items():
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
            missing.append(wanted)
    if not chosen:  # no dish was named, or its words are spread over the name and the cuisine
        chosen, missing = {dishes[0]["dish_id"]: want.portions_of(dishes[0]["name"])}, []

    if wishes.either:
        chosen, missing = dict([next(iter(chosen.items()))]), []

    by_id = {dish["dish_id"]: dish for dish in dishes}
    if not listen.ALSO.search(turn.said.lower()):  # "two dosas" after "a dosa" makes two in all
        there = {line["dish_id"] for line in turn.cart["items"]}
        await turn.take_out(there & chosen.keys())
    if not await turn.add_all(chosen):
        return
    turn.say_why([by_id[dish_id] for dish_id in chosen], place["name"])
    if missing:
        turn.say(f"They have no {speak.listed(missing)} that fits.")
    await turn.show_order()


def _offer_the_closest(turn: Turn, result: dict, want: Wanted) -> None:
    turn.say_why_nothing_fits(result, want)
    in_cart = {line["dish_id"] for line in turn.cart["items"]}
    offers = [d for d in result["alternatives"] if d["dish_id"] not in in_cart]
    if turn.new_limit:  # a limit they named is firm, so what is within it comes first
        offers.sort(key=lambda d: d["price"] * want.portions_of(d["name"]) > turn.new_limit)
    if offers:
        here = [d for d in offers if d["restaurant_id"] == turn.cart["restaurant_id"]]
        best = (here or offers)[0]
        turn.offer(best, "The closest I can offer is {}. Shall I add it?")
    else:
        turn.ask("What else would you like?", [])
