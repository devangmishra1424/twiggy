"""What Genie keeps between two messages. It is stored in the database, because the free web host
can restart at any moment, also between a preview and a yes."""

from typing import Literal, NamedTuple

from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import clock
from app.models import Chat, ChatMessage, User

LONGEST_CHAT = 60  # messages shown after a reload


class Waiting(BaseModel):
    """What the next message answers. Any other message makes Genie forget it."""

    # A yes places this order, adds these dishes, takes them out, lifts the price limit, or
    # cancels an order.
    kind: Literal[
        *("order", "add", "take_out", "over_limit", "cancel"),
        "quantity",  # "Two of what?"
        "allergen",  # "Do you want soy, or should I leave it out?"
        "choice",  # "Which one?", with these options
        "card",  # "Which one shall I add?", about the cards on the screen
    ]
    confirmation_id: str = ""
    dishes: dict[str, int] = {}  # dish id -> portions
    new_cart: bool = False
    order_id: str = ""
    quantity: int = 0
    foods: list[str] = []
    options: list[str] = []

    @property
    def is_open(self) -> bool:
        """A question that a plain yes does not answer."""
        return self.kind in ("quantity", "choice", "card")


class Memory(BaseModel):
    # Said in the chat, on top of the profile. The names match core/diet.py, so the same rule
    # checks both.
    diet: str = "nonveg"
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

    def rules(self) -> str:
        """The rules said in the chat, in words that search_restaurants understands."""
        diet = {"veg": "vegetarian", "nonveg": ""}.get(self.diet, self.diet)
        avoid = [f"no {a.replace('_', ' ')}" for a in [*self.allergens, *self.dislikes]]
        return ", ".join(filter(None, [diet, *avoid]))


class ChatLine(BaseModel):
    role: Literal["user", "genie"]
    text: str
    events: list[dict] = []


class Situation(NamedTuple):
    """Everything Genie knows when a message comes in."""

    user: User
    memory: Memory
    history: list[ChatLine]
    cart: dict
    usual: list[str]  # the dishes they order most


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
