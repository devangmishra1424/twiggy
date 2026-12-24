"""Plans a meal for several people in the chat: "a dinner for 6 under 2000, one of us is Jain".

Genie shows a few whole meals, each from one kitchen. They take one, or say what should be
different. All of that has a clear meaning, so code does it, with the planner that the web app uses
too. The dishes still come from the search tool, and go into the cart like any others.
"""

import re
from collections import Counter

from app.core import diet, menus
from app.core import plan as planner
from app.core.plan import MOST_PEOPLE
from app.core.views import Meals, SearchResult, rupees
from app.core.wishes import Wishes, describe, tokens
from app.genie import listen, phrases, speak
from app.genie.group import names_a_dish
from app.genie.memory import Plan, Waiting
from app.genie.phrases import Command
from app.genie.swap import OLD_AND_NEW, compares
from app.genie.turn import Turn, portions_in

_AT_ONCE = 3  # meals on the screen
_IF_NOBODY_SAYS = 4  # people
_COUNTED = {1: "a meal", 2: "two meals", 3: "three meals"}
_EAT = {"jain": "Jain", "veg": "vegetarian", "eggetarian": "eggetarian", "nonveg": "non-veg"}
_LIMITS = ("max_eta_minutes", "min_rating", "min_spice_level", "max_spice_level", "sort_by")

# "The cheapest one", "which one comes first?"
_BY = {
    "total": r"cheapest|least expensive|(?:lowest|best) price|sabse sast[aei]",
    "eta_minutes": r"fastest|quickest|soonest|(?:comes?|arrives?|here) first|sabse jaldi",
    "rating": r"(?:best|highest|top) rat(?:ed|ing)",
}
_THE_BEST = re.compile(r"\bbest\b|\bwhich(?: one)? would you\b")
_ASKS = re.compile(r"\?|^\W*(?:which|what|whats|is|are|does|how)\b")


# --- Their answer to the meals on the screen ---


async def choose(turn: Turn, command: Command | None) -> bool:
    """Takes one of the meals, or shows others. False if they say something else."""
    plan = turn.memory.plan
    if not (turn.planning and plan.meals):
        return False
    said, asked_now = turn.said.lower(), turn.waits_for("meal")
    match command and not (command.words or command.lines) and command.kind:
        case "pick" if command.number > len(plan.meals):
            turn.which_meal(f"I only showed {len(plan.meals)}.")
        case "pick":
            await _take(turn, plan.meals[command.number - 1 if command.number > 0 else -1])
        case "others":
            await show(turn, others=True)
        case "more" if asked_now and command.number < 2:
            await show(turn, others=True)
        case "best" if asked_now:
            _offer(turn, plan.meals[0])
        case "quantity" if command.number:
            plan.people = command.number
            await show(turn)
        case "swap" if not OLD_AND_NEW.search(said):
            _compare(turn, compares(said))
            await show(turn)
        case None if asked_now and listen.says_yes(said):
            if turn.waiting.meal:
                await _take(turn, plan.meals[turn.waiting.meal - 1])
            else:
                turn.which_meal()
        case None if asked_now and listen.says_no(said):
            options = ["Something else", "Something cheaper", "Less spicy"]
            turn.ask("Okay. What should be different?", options, Waiting(kind="meal"))
        case None if meal := _named(turn, said, asked_now):
            if _ASKS.search(said):  # "Which one is the cheapest?" is not yet a wish to have it
                _offer(turn, meal)
            else:
                await _take(turn, meal)
        case _:
            return False
    return True


def _offer(turn: Turn, meal: dict) -> None:
    turn.ask(
        f"The meal from {meal['restaurant_name']}, for {rupees(meal['total'])}. It takes about "
        f"{meal['eta_minutes']} minutes. Shall I take it?",
        ["Yes, take it", "Something else"],
        Waiting(kind="meal", meal=1 + turn.memory.plan.meals.index(meal)),
    )


def _named(turn: Turn, said: str, asked_now: bool) -> dict | None:
    """The meal that "the one from Curry Palace", "the cheapest" or "you choose" means."""
    meals = turn.memory.plan.meals
    if turn.group.people or turn.group.diets or describe(turn.wishes) and turn.wanted_place.label:
        return None  # "the one from Curry Palace, but for 5" is a change
    for fact, words in _BY.items():
        if re.search(rf"\b(?:{words})\b", said):
            return (max if fact == "rating" else min)(meals, key=lambda meal: meal[fact])
    places = {place.id for place in turn.wanted_place.places}
    if len(there := [meal for meal in meals if meal["restaurant_id"] in places]) == 1:
        return there[0]
    if not asked_now:
        return None
    if _THE_BEST.search(said) or listen.YOU_CHOOSE.search(said):
        return meals[0]
    words = phrases.words_of_choice(said) - {"meal"}
    fitting = [
        meal
        for meal in meals
        if any(
            words <= set(tokens(name))
            for name in (meal["cuisine"], *(dish["name"] for dish in meal["dishes"]))
        )
    ]
    return fitting[0] if words and len(fitting) == 1 else None


def _compare(turn: Turn, how: set[str]) -> None:
    """ "Something cheaper" than what is in the cart, or than all that is on the screen."""
    plan = turn.memory.plan
    in_cart = [meal for meal in plan.meals if portions_in(meal) == plan.taken == _in_cart(turn)]
    meals = in_cart or plan.meals
    if "cheaper" in how:  # for each, as the number of people can change later
        plan.cheaper = max(1, (min(meal["total"] for meal in meals) - 1) // plan.people)
    if "less spicy" in how:
        most = max(dish["spice_level"] for meal in meals for dish in meal["dishes"])
        plan.limits |= {"max_spice_level": max(0, min(2, most - 1))}
        plan.limits.pop("min_spice_level", None)
    elif "spicier" in how:
        plan.limits |= {"min_spice_level": 3}
        plan.limits.pop("max_spice_level", None)


async def _take(turn: Turn, meal: dict) -> None:
    """Puts it into the cart, in the place of another meal from the same plan."""
    dishes, there = portions_in(meal), _in_cart(turn)
    may_go = turn.only_an_idea or there == turn.memory.plan.taken
    elsewhere = bool(there) and turn.cart["restaurant_id"] != meal["restaurant_id"]
    if elsewhere and not may_go:
        turn.ask_to_switch(f"the meal from {meal['restaurant_name']}", dishes)
        return
    turn.their_choice = True
    if may_go and not elsewhere:
        await turn.take_out(there.keys() - dishes.keys())
        dishes = dict(dishes.items() - there.items())  # what is there already can stay
    await turn.add_all(dishes, "set" if may_go else "add", new_cart=elsewhere)
    await turn.finish(show_order=True)


def _in_cart(turn: Turn) -> dict[str, int]:
    return {line["dish_id"]: line["quantity"] for line in turn.cart["items"]}


# --- What they want ---


def note(turn: Turn) -> bool:
    """Keeps what they say about the meal. False if this message is about something else."""
    group, wishes, m = turn.group, turn.wishes, turn.memory
    if group is None or not (group.asks or _is_a_change(turn)):
        return False
    old = m.plan or Plan()
    if group.asks:  # Who eats what still counts, but not the limits of the last plan.
        plan = Plan(people=old.people, diets=old.diets, diet=old.diet, taken=old.taken)
    else:
        plan = old.model_copy(update={"meals": [], "seen": [], "is_on": True}, deep=True)
    m.plan = plan

    plan.people = group.people or plan.people
    if group.adds:
        plan.diets = dict(Counter(plan.diets) + Counter(group.diets))
    elif group.diets and group.people == sum(group.diets.values()):
        plan.diets = group.diets
    elif group.diets:
        plan.diets = plan.diets | group.diets
    elif wishes.diet:
        plan.diets = {k: n for k, n in plan.diets.items() if _is_as_strict(k, wishes.diet)}
    plan.diet = wishes.diet or plan.diet
    place = turn.wanted_place.label if turn.wanted_place.places else ""
    plan.food = ", ".join(filter(None, [place, *wishes.dishes])) or plan.food
    plan.avoid = list(dict.fromkeys([*plan.avoid, *wishes.avoid_words]))
    if wishes.max_price:
        plan.max_total, plan.cheaper = turn.new_limit, None
        plan.max_each = None if turn.new_limit else wishes.max_price
    if wishes.min_spice_level or wishes.max_spice_level is not None:
        plan.limits = {k: v for k, v in plan.limits.items() if "spice" not in k}
    said = {name: getattr(wishes, name) for name in _LIMITS}
    plan.limits |= {name: limit for name, limit in said.items() if limit is not None}

    # A rule that the user named for themselves does not count for friends who eat more.
    own = diet.stricter(group.own or "nonveg", diet.stricter(m.diet, m.own_diet))
    if not all(_is_as_strict(kind, own) for kind in plan.diets):
        m.diet, m.own_diet = "nonveg", own
    if not all(_is_as_strict(kind, turn.user.diet) for kind in group.diets):
        turn.say(speak.profile_says([f"eat {diet.DIET_NAMES[turn.user.diet]} food"]))
    return True


def _is_a_change(turn: Turn) -> bool:
    """ "Under 1200", "we are 5", "no dairy" or "something chinese", while they plan a meal."""
    group, wishes, said = turn.group, turn.wishes, turn.said.lower()
    more = wishes.dishes and listen.ALSO.search(said)  # "also a dessert"
    if names_a_dish(wishes) or more or listen.asks_about_it(said):
        return False
    answers = turn.waits_for("people", "allergen")
    unlisted = wishes.cannot_check or wishes.unstated  # "no mushrooms", which nobody can check
    about_them = group.people or group.diets or turn.wanted_place.places
    return bool(answers or about_them or unlisted or describe(wishes))


def _is_as_strict(kind: str, other: str) -> bool:
    return diet.strictness(kind) >= diet.strictness(other)


# --- The meals ---


async def show(turn: Turn, others: bool = False) -> None:
    """Up to three meals to choose from. `others` than those that they have seen."""
    plan = turn.memory.plan
    if not plan.people and turn.may_ask:
        options = ["Two of us", "Four of us", "Six of us"]
        turn.ask("How many of you eat?", options, Waiting(kind="people"))
        return
    if not plan.people:
        plan.people = _IF_NOBODY_SAYS
        turn.say(f"Then I plan for {plan.people}.")
    if plan.people > MOST_PEOPLE:
        plan.people = MOST_PEOPLE
        turn.say(f"I can plan for up to {MOST_PEOPLE} people at once, so this is for that many.")
    if turn.wishes.unknown:
        turn.say(f"No menu mentions {speak.quoted(turn.wishes.unknown, 'or')}.")

    is_in_cart = bool(plan.taken) and _in_cart(turn) == plan.taken
    if is_in_cart and not others and await _in_the_same_kitchen(turn):
        return
    found = await _find(turn, plan.food)
    if plan.food and not found.meals:
        turn.say(f"No open kitchen has {_as_on_the_menu(plan.food)} for all of you.")
        plan.food = ""
        found = await _find(turn, "")
    if not found.meals:
        turn.ask(f"{found.note} What should be different?", [], Waiting(kind="people"))
        return

    new = [meal for meal in found.meals if not (others and meal.restaurant_id in plan.seen)]
    if not new:
        turn.say("You have seen all that fits. Here are the first ones again.")
        new, plan.seen = found.meals, []
    meals = [meal.model_dump(mode="json", exclude={"others"}) for meal in new[:_AT_ONCE]]
    plan.seen += [meal["restaurant_id"] for meal in meals]
    eaters = _eaters(turn)
    turn.show_meals(meals, people=plan.people, eaters=eaters, note=found.note)
    if found.note:
        text = found.note
        if _is_for_less(plan):
            text = text.replace(f" for {rupees(min(_limits(plan)))}", " for less")
    elif len(meals) == 1:
        place = meals[0]["restaurant_name"]
        text = f"Here is a meal for {_who(turn, eaters)} from {place}."
    else:
        text = f"Here are {_COUNTED[len(meals)]} for {_who(turn, eaters)}, each from one kitchen."
    is_hot = any(dish["spice_level"] > 1 for meal in meals for dish in meal["dishes"])
    options = ["Something else"] if len(new) > len(meals) else []
    if found.note and _is_for_less(plan):
        plan.cheaper = None  # there is nothing cheaper
    else:
        options.append("Something cheaper")
    turn.which_meal(text, options + ["Less spicy"] * is_hot)


async def _in_the_same_kitchen(turn: Turn) -> bool:
    """ "Make it for 5", once they have chosen a meal: the same kitchen, if it can do that."""
    plan, place = turn.memory.plan, turn.cart["restaurant_name"]
    found = await _find(turn, f"{place}, {plan.food}" if plan.food else place)
    if not found.meals or found.note:
        return False
    meal = found.meals[0].model_dump(mode="json", exclude={"others"})
    plan.meals, plan.seen = [meal], [meal["restaurant_id"]]
    turn.say(f"This is for {_who(turn, _eaters(turn))}.")
    await _take(turn, meal)
    return True


async def _find(turn: Turn, food: str) -> Meals:
    async def search(**wanted) -> SearchResult:
        # The planner tells who needs what, so nothing from this message is added for everyone.
        found = await turn.look_up("search_restaurants", wanted, Wishes())
        return SearchResult.model_validate(found)

    plan = turn.memory.plan
    return await planner.plan(
        search,
        _eaters(turn),
        food=food,
        rules=", ".join(f"no {word}" for word in plan.avoid),
        max_total=min(_limits(plan), default=None),
        **plan.limits,
    )


def _limits(plan: Plan) -> list[int]:
    """What the whole meal may cost, in every way that they have said so."""
    each = [price * plan.people for price in (plan.max_each, plan.cheaper) if price]
    return [plan.max_total, *each] if plan.max_total else each


def _is_for_less(plan: Plan) -> bool:
    """ "Something cheaper" was the last word, so the limit is a number they never named."""
    return bool(plan.cheaper) and plan.cheaper * plan.people == min(_limits(plan))


def _eaters(turn: Turn) -> dict[str, int]:
    """How many eat what. If they are fewer than before, who eats the least is still there."""
    plan, m = turn.memory.plan, turn.memory
    everyone = diet.stricter(turn.user.diet, m.diet)
    eaters: Counter[str] = Counter()
    left = plan.people
    for kind in sorted(plan.diets, key=diet.strictness, reverse=True):
        number = min(left, plan.diets[kind])
        eaters[diet.stricter(kind, everyone)] += number
        left -= number
    eaters[diet.stricter(everyone, diet.stricter(plan.diet, m.own_diet))] += left
    return {kind: number for kind, number in eaters.items() if number}


def _as_on_the_menu(food: str) -> str:
    """ "south indian, dosa" is "South Indian or dosa" in a sentence."""
    names = {place.cuisine.lower(): place.cuisine for place in menus.current().restaurants}
    return speak.listed((names.get(name, name) for name in food.split(", ")), "or")


def _who(turn: Turn, eaters: dict[str, int]) -> str:
    """ "6 people (1 Jain, 5 non-veg) within ₹2,000", so they see how it was understood."""
    plan = turn.memory.plan
    who = "one person" if plan.people == 1 else f"{plan.people} people"
    if len(eaters) > 1:
        who += f" ({', '.join(f'{number} {_EAT[kind]}' for kind, number in eaters.items())})"
    elif turn.user.diet not in eaters:
        who += f" (all {_EAT[next(iter(eaters))]})"
    if _is_for_less(plan):
        who += " for less"
    elif plan.max_total:
        who += f" within {rupees(plan.max_total)}"
    elif plan.max_each:
        who += f" at up to {rupees(plan.max_each)} each"
    if minutes := plan.limits.get("max_eta_minutes"):
        who += f" in {minutes} minutes"
    if (spice := plan.limits.get("max_spice_level")) is not None:
        who += f" with spice {spice} of 5 at most"
    return who
