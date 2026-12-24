"""What Genie keeps between two messages. It is stored in the database, because the free web host
can restart at any moment, also between a preview and a yes."""

from datetime import datetime, timedelta
from typing import Literal, NamedTuple

from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import cart, clock, together
from app.models import Chat, ChatMessage, User

LONGEST_CHAT = 60  # messages shown after a reload
A_WHILE_AGO = timedelta(hours=3)  # an order this old is no longer what they talk about
_TOPICS = {"cart", "preview", "dishes", "meals", "question", "together"}  # and an order


class Waiting(BaseModel):
    """What the next message answers. Any other message makes Genie forget it."""

    # A yes places this order, adds these dishes, takes them out, lifts the price limit, cancels
    # an order (and puts its dishes back into the cart, if they are given), shares the cart, or
    # takes the last order again.
    kind: Literal[
        *("order", "add", "take_out", "over_limit", "cancel", "share", "again"),
        "quantity",  # "Two of what?"
        "allergen",  # "Do you want soy, or should I leave it out?"
        "allergy",  # "What are you allergic to?"
        "choice",  # "Which one?", with these options
        "card",  # "Which one shall I add?", about the cards on the screen
        "meal",  # "Which one shall I take?", about the meals on the screen
        "people",  # "How many of you eat?"
    ]
    confirmation_id: str = ""
    dishes: dict[str, int] = {}  # dish id -> portions
    new_cart: bool = False
    order_id: str = ""
    quantity: int = 0
    meal: int = 0  # the number of the one that a yes takes
    foods: list[str] = []  # these allergens, or for "Two of what?" these dishes
    options: list[str] = []
    words: str = ""  # what they asked for, to do it after the yes

    @property
    def is_open(self) -> bool:
        """A question that a plain yes does not answer."""
        return self.kind in ("quantity", "allergy", "choice", "card", "meal", "people")


class Plan(BaseModel):
    """A meal for several people, see meals.py."""

    is_on: bool = True  # they still talk about it, and not about a single dish
    people: int | None = None
    diets: dict[str, int] = {}  # how many of them keep to which
    diet: str = "nonveg"  # what all the others eat, as in "a Jain dinner for four"
    food: str = ""  # "south indian"
    avoid: list[str] = []
    max_total: int | None = None
    max_each: int | None = None
    cheaper: int | None = None  # for each, after "something cheaper"
    limits: dict[str, int | float | str] = {}  # what else to tell a search

    meals: list[dict] = []  # on the screen, see `Meal` in core/views.py
    seen: list[str] = []  # the restaurants of all meals shown so far, for "something else"
    taken: dict[str, int] = {}  # the one that is in the cart


class Undo(BaseModel):
    """Genie's last change to the cart: dish id -> portions, before and after it."""

    before: dict[str, int]
    after: dict[str, int]


class Memory(BaseModel):
    # Said in the chat, on top of the profile. The names match core/diet.py, so the same rule
    # checks both.
    diet: str = "nonveg"
    # "I'm vegetarian, my friends eat everything" is a rule for one plate, until they order for
    # themselves again.
    own_diet: str = "nonveg"
    allergens: list[str] = []
    dislikes: list[str] = []  # "I don't like paneer". Asking for paneer by name lifts it.
    limit: int | None = None  # "under 300"
    max_spice: int | None = None  # after "make it less spicy", for the rest of this request

    waiting: Waiting | None = None
    asked: bool = False  # the last reply was an open question, so the next one has to act
    on_screen: list[dict] = []  # dish cards, in the order the user sees them
    seen: list[str] = []  # ids of all dishes shown for this request, for "something else"
    suggested: dict[str, int] = {}  # the cart, while it holds only Genie's own idea
    last_request: str = ""  # "under 200 please" only makes sense after "masala dosa"
    plan: Plan | None = None
    undo: Undo | None = None

    @property
    def in_view(self) -> list[dict]:
        """The dishes on the newest cards, each on its own or as part of a meal."""
        place = ("restaurant_id", "restaurant_name")
        return self.on_screen or [
            dish | {name: meal[name] for name in place}
            for meal in (self.plan.meals if self.plan else [])
            for dish in meal["dishes"]
        ]

    def rules(self) -> str:
        """The rules said in the chat, in words that search_restaurants understands."""
        diet = {"veg": "vegetarian", "nonveg": ""}.get(self.diet, self.diet)
        avoid = [f"no {a.replace('_', ' ')}" for a in [*self.allergens, *self.dislikes]]
        return ", ".join(filter(None, [diet, *avoid]))


class ChatLine(BaseModel):
    role: Literal["user", "genie"]
    text: str
    events: list[dict] = []


def order_in_question(history: list[ChatLine]) -> dict | None:
    """The order that "when will it come?" and "make it two" are about: the one that Genie has
    just placed or shown. A "you're welcome" in between changes nothing."""
    for line in reversed(history):
        kinds = {event["type"]: event for event in line.events}
        if order := kinds.get("order"):
            age = clock.now() - datetime.fromisoformat(order["placed_at"])
            return order if age < A_WHILE_AGO else None
        if _TOPICS & kinds.keys():
            return None
    return None


class Situation(NamedTuple):
    """Everything Genie knows when a message comes in."""

    user: User
    memory: Memory
    history: list[ChatLine]
    cart: dict
    usual: list[str]  # the dishes they order most
    for_friends: dict[str, int]  # portions in the cart that friends have chosen, by dish id


async def cart_now(session: AsyncSession, user: User) -> tuple[dict, dict[str, int]]:
    """The cart, and the portions in it that friends have chosen."""
    view = await cart.cart_view(session, user)
    return view.model_dump(mode="json"), await together.for_friends(session, user)


async def load(session: AsyncSession, user: User) -> tuple[Memory, list[ChatLine]]:
    chat = await session.get(Chat, user.id)
    newest_first = await session.scalars(
        select(ChatMessage)
        .where(ChatMessage.user_id == user.id)
        .order_by(ChatMessage.id.desc())
        .limit(LONGEST_CHAT)
    )
    lines = [ChatLine.model_validate(m, from_attributes=True) for m in newest_first]
    return Memory.model_validate(chat.memory if chat else {}), lines[::-1]


async def save(
    session: AsyncSession, user: User, line: ChatLine, memory: Memory | None = None
) -> None:
    session.add(ChatMessage(user_id=user.id, created_at=clock.now(), **line.model_dump()))
    if memory:
        await session.merge(Chat(user_id=user.id, memory=memory.model_dump()))


async def forget(session: AsyncSession, user: User) -> None:
    """Starts a new conversation. The cart stays."""
    await session.execute(delete(ChatMessage).where(ChatMessage.user_id == user.id))
    await session.execute(delete(Chat).where(Chat.user_id == user.id))
