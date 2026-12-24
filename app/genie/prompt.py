"""What the model gets to read: who it is, how things stand now, and tool results in short form."""

import re

from app.core import recommend, weather
from app.core.accounts import Profile
from app.core.views import rupees
from app.genie.memory import ChatLine, Memory

SYSTEM = """\
You are Genie, the ordering assistant of Twiggy, a food delivery app in India. You find food for \
one user, fill their cart and get the order ready, with the tools you have. Before each message of \
the user, the app tells you how things stand now.

Ask or act
- If the message names anything to go on (a dish, cuisine, restaurant, price, time, spice level or \
"my usual"), act. Don't ask about diet, allergies, budget or address, because Twiggy knows them.
- If it gives nothing to go on, or could mean two different things, call ask_user once. Ask only \
with ask_user, not in your text. Never ask twice in a row. Choose something sensible instead, and \
say what you assumed.

Ordering
- You don't know the menus. Search before you name, suggest or rule out any dish, and set only the \
filters that they asked for.
- When they want something to eat: search, pick the best match yourself, add it, and call \
preview_order in the same step as add_to_cart. The preview shows them the order and asks for their \
yes. Twiggy places the order after that yes. You can't.
- When they only want to look, compare or get ideas: search, then say which one you would pick and \
why. Add nothing.
- To change the cart, use mode "set": 2 for "make it two", 0 to remove. To swap a dish, find the \
new one first, then set the old one to 0 and add the new one with the same quantity. "Less spicy" \
means a lower spice level than the dish in the cart, and "cheaper" a lower price.
- An order comes from one restaurant. To add to a cart that has food in it, look in that \
restaurant's menu first. For several dishes, look for a restaurant that has them all.
- If they can't have what they asked for, say so and say why, then offer the closest alternative. \
Add an alternative only after they agree to it.
- Use only dish ids that a tool gave you.
- An order starts right away and goes to the address in their profile. There are no payments, \
fees, coupons, drinks, notes to the kitchen or later delivery times, so never promise one.
- Friends can add their own food to the cart through a link. The user gets it by saying "share my \
cart".

Writing
- One to three short sentences, in the language of the user's message. No lists and no ids. \
Dishes, prices and the cart appear as cards beside your text, so don't repeat them.
- Never say that something is ordered or cancelled, unless a tool has just said so.
"""
_HISTORY = 10  # messages
_LONGEST = 500  # characters of each
_BEST_OF_EACH = 3  # dishes of a restaurant in a search. More would fill up a free plan sooner
_IN_PROFILE = re.compile(r"(?<= in your profile): .+?(?=\. You can change it there\.)")


def messages(
    profile: Profile,
    usual: list[str],
    memory: Memory,
    on_screen: list[dict],
    cart: dict,
    hints: list[str],
    history: list[ChatLine],
    said: str,
) -> list[dict]:
    """Everything before the first tool call. No name, email or street: a model has no use for
    them, and free models may learn from what they are sent.

    What never changes comes first. Providers keep the beginning that they have seen before, and
    Groq doesn't count it against the free limits.
    """
    budget = rupees(profile.budget) if profile.budget else "not set"
    outside = weather.now_in(profile.city)
    now = [
        f"User: diet {profile.diet}, allergies {', '.join(profile.allergens) or 'none'}, usual "
        f"budget {budget}, in {profile.city}. The hour suits {recommend.meal_now()}."
        + (f" {outside}." if outside else ""),
        f"They often order: {', '.join(usual)}." if usual else "",
        f"Said in this chat: {memory.rules()}." if memory.rules() else "",
        f"Limit they named: {rupees(memory.limit)}." if memory.limit else "",
        cart_in_short(cart),
    ]
    if on_screen:
        now.append("On their screen, in this order:")
        now += [f"  {n}. {dish_in_short(d)}" for n, d in enumerate(on_screen, 1)]
    if memory.plan and memory.plan.meals:
        now.append(
            f"They plan a meal for {memory.plan.people} people, and choose from these on their "
            "screen. To take one, add all of its dishes:"
        )
        now += [f"  {n}. {_meal(meal)}" for n, meal in enumerate(memory.plan.meals, 1)]
    now += (_without_address(hint, []) for hint in hints)
    return [
        {"role": "system", "content": SYSTEM},
        *(
            {
                "role": "user" if line.role == "user" else "assistant",
                "content": _without_address(line.text, line.events)[:_LONGEST],
            }
            for line in history[-_HISTORY:]
            if line.text
        ),
        {"role": "user", "content": "Now, from the app:\n" + "\n".join(filter(None, now))},
        {"role": "user", "content": said},
    ]


def _without_address(text: str, events: list[dict]) -> str:
    """Genie names it with each order, and when they ask for it (see about.py)."""
    for event in events:
        if address := event.get("delivery_address"):
            text = text.replace(f" to {address}", "")
    return _IN_PROFILE.sub("", text)


# --- Tool results. The full JSON is four times longer and tells a model nothing more. ---


def in_short(name: str, result: dict) -> str:
    match name:
        case "search_restaurants":
            return _search(result)
        case "get_menu":
            return _menu(result)
        case "track_order" | "cancel_order":
            items = ", ".join(f"{i['quantity']} x {i['name']}" for i in result["items"])
            return (
                f"Order {result['order_id']} ({items} from {result['restaurant_name']}): "
                f"{result['status']}. {result['message']}"
                + ("" if result["can_cancel"] else " It can't be cancelled.")
            )
    return cart_in_short(result)


def _search(r: dict) -> str:
    lines = [f"Read as: {r['understood_as']}"] if r["understood_as"] else []
    if r["note"]:
        lines.append(f"Note: {r['note']}")
    for place in r["restaurants"]:
        lines.append(
            f"{place['restaurant_id']} {place['name']}, {place['cuisine']}, rated {place['rating']}"
        )
        lines += [f"  {dish_in_short(d)}" for d in place["matching_dishes"][:_BEST_OF_EACH]]
    lines += [f"Can't have {b['name']}: {b['reason']}" for b in r["blocked_matches"]]
    if r["alternatives"]:
        lines.append("Alternatives, which are not what they asked for:")
        lines += [f"  {dish_in_short(d)}" for d in r["alternatives"]]
    return "\n".join(lines)


def _menu(r: dict) -> str:
    place = r["restaurant"]
    lines = [f"Menu of {place['restaurant_id']} {place['name']}, {place['cuisine']}"]
    if r["note"]:
        lines.append(f"Note: {r['note']}")
    lines += [f"  {dish_in_short(d)}" for d in r["dishes"]]
    lines += [f"Can't have {b['name']}: {b['reason']}" for b in r["blocked_dishes"]]
    return "\n".join(lines)


def _meal(meal: dict) -> str:
    dishes = "\n".join(f"    {d['quantity']} x {dish_in_short(d)}" for d in meal["dishes"])
    return (
        f"{meal['restaurant_id']} {meal['restaurant_name']}, {meal['cuisine']}, "
        f"{rupees(meal['total'])} in all, {meal['eta_minutes']} min:\n{dishes}"
    )


def dish_in_short(d: dict) -> str:
    where = f" at {d['restaurant_name']}" if "restaurant_name" in d else ""
    facts = [
        d["veg_type"] + (", Jain" if d["jain_friendly"] else ""),
        f"spice {d['spice_level']}",
        f"{d['eta_minutes']} min" if "eta_minutes" in d else "",
        "contains " + ", ".join(d["allergens"]) if d["allergens"] else "",
        *(reason for reason in d.get("why", []) if not reason.startswith("Arrives")),
    ]
    price = rupees(d["price"] if "price" in d else d["unit_price"])
    return f"{d['dish_id']} {d['name']} {price}{where}: {'; '.join(filter(None, facts))}"


def cart_in_short(cart: dict) -> str:
    if not cart["items"]:
        return "Cart: empty."
    lines = [f"Cart from {cart['restaurant_id']} {cart['restaurant_name']}:"]
    lines += [f"  {line['quantity']} x {dish_in_short(line)}" for line in cart["items"]]
    lines.append(f"  Total {rupees(cart['total'])}")
    return "\n".join(lines)
