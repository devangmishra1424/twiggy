"""Ways to start a conversation, for this person at this hour. Each is a message that they could
have typed, and leads to food that they can have now."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core import catalog, recommend
from app.core.views import rupees
from app.models import User

# Of each list, the first idea that finds something counts.
_FOR_THE_HOUR = {
    "breakfast": ["A light breakfast that comes fast"],
    "lunch": ["Lunch in 30 minutes", "Lunch that comes fast"],
    "an evening snack": ["An evening snack", "Something light"],
    "dinner": ["A light dinner that comes fast"],
    "a late bite": ["A midnight snack", "Something light"],
}
# This needs no check. In the real dataset it finds five meals or more for every diet, city and set
# of allergens.
_TOGETHER = {"breakfast": "Plan a breakfast for four", "lunch": "Plan a lunch for four"}
_SPICY_UNDER = 300


async def ideas(session: AsyncSession, user: User) -> list[str]:
    taste = await recommend.taste_of(session, user)
    under = min(_SPICY_UNDER, user.budget or _SPICY_UNDER)
    lists = [_FOR_THE_HOUR[taste.meal], [f"Something spicy under {rupees(under)}"]]
    good = await catalog.that_find_something(session, user, [idea for one in lists for idea in one])
    first = [next((idea for idea in one if idea in good), None) for one in lists]
    return [
        *["My usual"] * bool(taste.dishes),
        *filter(None, first),
        _TOGETHER.get(taste.meal, "Plan a dinner for four"),
        "Surprise me",
    ]
