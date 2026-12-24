"""Says why a search found nothing.

Assistants start inventing things when a tool returns an empty list. So each empty result comes
with a reason they can pass on: blocked by an allergy, too expensive, not sold in this city.
"""

from app.core import diet
from app.core.match import Named, Option, matches, overlap, similar_places
from app.core.recommend import base_name
from app.core.views import BlockedMatch, rupees
from app.core.wishes import Wishes
from app.models import Restaurant, User


def why_empty(
    user: User,
    named: Named,
    w: Wishes,
    city_places: list[Restaurant],
    here: list[Option],
    found: list[Option],
    safe: list[Option],
) -> str:
    """`here` is every dish on sale now, `found` those that match the words, `safe` those of
    them that this user can have and asked for. None of `safe` is within the limits."""
    if named.label and (note := _why_not_that_place(user.city, named, w, city_places, found)):
        return note
    if safe:
        why = beyond_the_limits(w, safe)
        return f"Dishes like this exist, but {why}. The closest ones are in alternatives."
    if found:
        return _why_blocked(found, w)
    if w.usual and not any(o.ordered_before for o in here):
        return "This user has not ordered anything in this city yet, so there is no usual."
    missing = [dish for dish in w.dishes if not any(matches(o, dish) for o in here)] or w.dishes
    missing = [*missing, *w.unknown]
    words = " ".join(missing).split()
    if avoided := {t for x in words for t in diet.allergens_named(x)} & set(user.allergens):
        return (
            f"The user's allergy list has {diet.in_words(sorted(avoided))} on it, so no dish with "
            "that can be ordered. See alternatives for safe dishes."
        )
    cuisines = sorted({r.cuisine for r in city_places})
    return (
        f"Nothing in {user.city} matches {_quoted(missing)}. Don't present the "
        f"alternatives as if they did. Cuisines here: {', '.join(cuisines)}."
    )


def what_was_not_checked(user: User, w: Wishes) -> list[str]:
    """Words we could not act on. Leaving them out in silence would look like a promise."""
    notes = []
    unsure = [x for x in w.unsure if not set(diet.allergens_named(x)) <= set(user.allergens)]
    if unsure:
        notes.append(
            f"It was not clear if the user wants or avoids {_quoted(unsure)}, so dishes here can "
            f"contain it. To avoid it, search again with 'no {unsure[0]}'."
        )
    unknown = [word for word in w.unknown if word not in w.unsure]
    if unknown and w.dishes:
        notes.append(
            f"No menu mentions {_quoted(unknown)}, so that word did not affect these results. "
            "Tell the user if it matters."
        )
    if w.tastes:
        notes.append(
            f"The menus don't say which dishes are {_quoted(w.tastes)}, so that word did not "
            "affect these results. Go by the names of the dishes."
        )
    if w.unstated:
        notes.append(
            f"The menus don't say anything about {_quoted(w.unstated)}, so this could not be "
            "checked. Tell the user."
        )
    if w.only_sure_if_jain:
        notes.append(
            f"Only Jain food is sure to have no {_quoted(w.only_sure_if_jain)}, so nothing else "
            "matches."
        )
    if w.cannot_check:
        notes.append(
            f"The menus don't say which dishes contain {_quoted(w.cannot_check)}, so this "
            "could not be checked. Tell the user."
        )
    return notes


def _quoted(words: list[str]) -> str:
    return " or ".join(f"'{w}'" for w in words)


def blocked_matches(found: list[Option]) -> list[BlockedMatch]:
    seen = {base_name(o.dish.name): o.block.reason for o in found if o.block}
    return [BlockedMatch(name=name, reason=reason) for name, reason in seen.items()]


def _why_not_that_place(
    city: str, named: Named, w: Wishes, city_places: list[Restaurant], found: list[Option]
) -> str | None:
    nearby = [r for r in named.places if r.city == city]
    if not nearby:
        note = f"There is no {named.label} in {city}."
        if similar := similar_places(named.label, city_places):
            names = ", ".join(f"{r.name} ({r.id}, {r.cuisine})" for r in similar)
            note += f" The closest names here: {names}."
        return f"{note} Ask the user which place they mean."
    if not any(r.is_open for r in nearby):
        return f"{nearby[0].name} is closed and can't take orders right now."
    if not found and (w.dishes or w.unknown):
        food = " or ".join(w.dishes or w.unknown)
        return f"{named.label} has no {food}. get_menu shows what it does have."
    return None


def beyond_the_limits(w: Wishes, safe: list[Option]) -> str:
    """Why none of these dishes is within the limits."""
    cheapest = min(o.dish.price for o in safe)
    fastest = min(o.eta_minutes for o in safe)
    rating = max(o.restaurant.rating for o in safe)
    mildest = min(o.dish.spice_level for o in safe)
    spiciest = max(o.dish.spice_level for o in safe)
    missed = []
    if w.max_price is not None and cheapest > w.max_price:
        missed.append(f"the cheapest costs {rupees(cheapest)}")
    if w.max_eta_minutes is not None and fastest > w.max_eta_minutes:
        missed.append(f"the fastest takes {fastest} minutes")
    if w.min_rating is not None and rating < w.min_rating:
        missed.append(f"the best rating is {rating:g}")
    if w.min_spice_level is not None and spiciest < w.min_spice_level:
        missed.append(f"the spiciest is level {spiciest} of 5")
    if w.max_spice_level is not None and mildest > w.max_spice_level:
        missed.append(f"the mildest is level {mildest} of 5")
    return " and ".join(missed) or "no single dish meets all the limits"


def _why_blocked(found: list[Option], w: Wishes) -> str:
    if blocked := {match.name: match.reason for match in blocked_matches(found)}:
        why = _by_reason(blocked)
        return f"This user can't have what matches: {why}. See alternatives for safe dishes."
    why = _by_reason({base_name(o.dish.name): _why_not_wanted(o, w) for o in found})
    if all(_avoided(o, w) for o in found):  # "paneer, I'm allergic to dairy"
        return f"This user can't have what matches: {why}. See alternatives for safe dishes."
    return f"What matches is not what the user wants: {why}. See alternatives."


def _by_reason(reasons: dict[str, str]) -> str:
    """ "Egg Biryani, Egg Fried Rice (contains egg); Kung Pao Chicken (contains peanut)" """
    names: dict[str, list[str]] = {}
    for name, reason in reasons.items():
        names.setdefault(reason, []).append(name)
    return "; ".join(
        f"{', '.join(dishes[:3])}{f' and {len(dishes) - 3} more' if dishes[3:] else ''} ({reason})"
        for reason, dishes in names.items()
    )


def _avoided(o: Option, w: Wishes) -> list[str]:
    return sorted(diet.dish_allergens(o.dish) & set(w.avoid_allergens))


def _why_not_wanted(o: Option, w: Wishes) -> str:
    if avoided := _avoided(o, w):
        return f"contains {diet.in_words(avoided)}"
    if words := [word for word in w.avoid_words if overlap(o, [word])]:
        return f"has {diet.in_words(words)}"
    not_this = {"nonveg": "vegetarian", "veg": "not vegetarian", "jain": "not Jain"}
    return not_this.get(w.diet, "has meat or seafood")
