"""What someone could have now, by the weather, the hour and their own taste.

Each idea is a sentence that they could have typed themselves, and each leads to food that they can
order right now.
"""

from itertools import islice

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import catalog, moods, recommend, weather
from app.core.views import rupees
from app.models import User

# Of each list, the first idea that finds something counts.
_FOR_THE_WEATHER = {
    "rain": ["Hot and crispy for the rain", "Something hot for the rain"],
    "heat": ["Something cool for this heat"],
    "cold": ["Something warm for this cold"],
    None: ["Street food for this weather", "Biryani for this weather"],  # a mild day
}
_FOR_THE_HOUR = {
    "breakfast": ["A light breakfast"],
    "lunch": ["Lunch in 30 minutes", "A light lunch"],
    "an evening snack": ["An evening snack", "Something light"],
    "dinner": ["A light dinner"],
    "a late bite": ["A midnight snack", "Something light"],
}
_AT_ANY_TIME = ["Something sweet", "Something crispy", "Rice in 25 minutes", "Something filling"]
# This needs no check. In the real dataset it finds five meals or more for every diet, city and set
# of allergens.
_TOGETHER = {"breakfast": "Plan a breakfast for four", "lunch": "Plan a lunch for four"}
_SPICY_UNDER = 300
_SEARCHES = 4


class Outside(BaseModel):
    kind: moods.Weather | None  # null on a mild day
    says: str  # "It's raining in Pune, 21°"


class Ideas(BaseModel):
    weather: Outside | None  # null if nobody knows
    searches: list[str]  # for the search box
    messages: list[str]  # for Genie


async def ideas(session: AsyncSession, user: User) -> Ideas:
    finds_something = await catalog.finds_something(session, user)

    def good(ideas: list[str], most: int = 1) -> list[str]:
        return list(islice(filter(finds_something, ideas), most))

    taste = await recommend.taste_of(session, user)
    outside = weather.now_in(user.city)
    for_the_weather = good(_FOR_THE_WEATHER[outside.kind]) if outside else []
    for_the_hour = good(_FOR_THE_HOUR[taste.meal])
    under = min(_SPICY_UNDER, user.budget or _SPICY_UNDER)
    spicy = good([f"Spicy under {rupees(under)}"])
    now = [*for_the_weather, *for_the_hour, *spicy]
    return Ideas(
        weather=Outside(kind=outside.kind, says=str(outside)) if outside else None,
        searches=now + good(_AT_ANY_TIME, _SEARCHES - len(now)),
        messages=[
            *["My usual"] * bool(taste.dishes),
            *for_the_weather,
            *for_the_hour,
            *([] if for_the_weather else spicy),
            _TOGETHER.get(taste.meal, "Plan a dinner for four"),
            "Surprise me",
        ],
    )
