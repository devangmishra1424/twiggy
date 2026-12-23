"""Says why a search found nothing.

Assistants start inventing things when a tool returns an empty list. So each empty result comes
with a reason they can pass on: blocked by an allergy, too expensive, not sold in this city.
"""

from app.core.match import Named, Option, overlap
from app.core.recommend import base_name
from app.core.views import BlockedMatch, rupees
from app.core.wishes import Wishes
from app.models import Restaurant


def why_empty(
    city: str,
    named: Named,
    w: Wishes,
    city_places: list[Restaurant],
    here: list[Option],
    found: list[Option],
    safe: list[Option],
) -> str:
    """`here` is every dish on sale now, `found` those that match the words, `safe` those of
    them that this user can have and asked for. None of `safe` is within the limits."""
    if named.label and (note := _why_not_that_place(city, named, w, city_places, found)):
        return note
    if safe:
        missed = " and ".join(_missed_limits(w, safe)) or "no single dish meets all the limits"
        return f"Dishes like this exist, but {missed}. The closest ones are in alternatives."
    if found:
        return _why_blocked(found)
    if w.usual and not any(o.ordered_before for o in here):
        return "This user has not ordered anything in this city yet, so there is no usual."
    wanted = " ".join(w.dishes).split()
    missing = [x for x in wanted if not any(overlap(o, [x]) for o in here)] or wanted
    cuisines = sorted({r.cuisine for r in city_places})
    return (
        f"Nothing in {city} matches {' '.join(missing + w.unknown)!r}. Don't present the "
        f"alternatives as if they did. Cuisines here: {', '.join(cuisines)}."
    )


def what_was_not_checked(w: Wishes) -> list[str]:
    """Words we could not act on. Leaving them out in silence would look like a promise."""
    notes = []
    if w.unsure:
        notes.append(
            f"It was not clear if the user wants or avoids {_quoted(w.unsure)}, so dishes here can "
            f"contain it. To avoid it, search again with 'no {w.unsure[0]}'."
        )
    unknown = [word for word in w.unknown if word not in w.unsure]
    if unknown and w.dishes:
        notes.append(
            f"No menu mentions {_quoted(unknown)}, so that word did not affect these results. "
            "Tell the user if it matters."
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
        if similar := _similar_names(named.label, city_places):
            note += f" The closest names here: {', '.join(similar)}."
        return f"{note} Ask the user which place they mean."
    if not any(r.is_open for r in nearby):
        return f"{nearby[0].name} is closed and can't take orders right now."
    if not found and (w.dishes or w.unknown):
        food = " or ".join(w.dishes or w.unknown)
        return f"{named.label} has no {food}. get_menu shows what it does have."
    return None


def _similar_names(label: str, city_places: list[Restaurant]) -> list[str]:
    wanted = set(label.lower().split())
    shared = {r: len(wanted & set(r.name.lower().split())) for r in city_places}
    best = sorted((r for r in city_places if shared[r]), key=lambda r: (-shared[r], r.id))
    return [f"{r.name} ({r.id}, {r.cuisine})" for r in best[:3]]


def _missed_limits(w: Wishes, safe: list[Option]) -> list[str]:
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
    return missed


def _why_blocked(found: list[Option]) -> str:
    names: dict[str, list[str]] = {}
    for match in blocked_matches(found):
        names.setdefault(match.reason, []).append(match.name)
    if not names:
        return "What matches goes against something else the user asked for. See alternatives."
    why = "; ".join(f"{', '.join(dishes)} ({reason})" for reason, dishes in names.items())
    return f"This user can't have what matches: {why}. See alternatives for safe dishes."
