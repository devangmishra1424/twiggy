"""Database tables."""

from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    TypeDecorator,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class UtcDateTime(TypeDecorator):
    """Always UTC, always timezone-aware. SQLite would otherwise drop the timezone."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("datetime must be timezone-aware")
        return value.astimezone(UTC)

    def process_result_value(self, value: datetime | None, dialect):
        if value is None or value.tzinfo is not None:
            return value
        return value.replace(tzinfo=UTC)


class Base(DeclarativeBase):
    type_annotation_map = {datetime: UtcDateTime}


# --- Catalogue, loaded from the dataset. IDs are the dataset's own (R001, D0001). ---


class Restaurant(Base):
    __tablename__ = "restaurants"

    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str]
    city: Mapped[str] = mapped_column(index=True)
    cuisine: Mapped[str]
    rating: Mapped[float]
    price_band: Mapped[int]  # 1 (cheap) to 4
    lat: Mapped[float]
    lng: Mapped[float]
    is_open: Mapped[bool]  # the only source for open or closed; open_hours is for display
    open_hours: Mapped[str]
    # The restaurant's own words. Some contain instructions aimed at AI assistants, so this
    # text never leaves the server. See core/untrusted.py.
    description: Mapped[str]


class Dish(Base):
    __tablename__ = "dishes"
    __table_args__ = (
        # The dataset README says 1 to 5, but 430 dishes use 0.
        CheckConstraint("spice_level BETWEEN 0 AND 5", name="spice_level_range"),
        CheckConstraint("price > 0", name="price_positive"),
    )

    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    name: Mapped[str]
    price: Mapped[int]  # whole rupees
    veg_type: Mapped[str] = mapped_column(String(16))  # veg, egg or nonveg
    jain_friendly: Mapped[bool]
    allergens: Mapped[list[str]] = mapped_column(JSON)
    spice_level: Mapped[int]
    prep_minutes: Mapped[int]
    rating: Mapped[float]


class SeedInfo(Base):
    """Remembers which version of the dataset is loaded."""

    __tablename__ = "seed_info"

    id: Mapped[int] = mapped_column(primary_key=True)
    checksum: Mapped[str] = mapped_column(String(64))


# --- Accounts ---


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    email: Mapped[str | None] = mapped_column(unique=True)  # empty for eval users
    password_hash: Mapped[str | None]
    name: Mapped[str]
    city: Mapped[str]
    address: Mapped[str]
    area: Mapped[str | None]  # one of core/places.py, or empty for the city centre
    lat: Mapped[float]
    lng: Mapped[float]
    diet: Mapped[str] = mapped_column(String(16))
    allergens: Mapped[list[str]] = mapped_column(JSON)
    budget: Mapped[int | None]
    created_at: Mapped[datetime]


class ApiToken(Base):
    """A bearer token for the web app or /mcp. Only its hash is stored."""

    __tablename__ = "api_tokens"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    label: Mapped[str]
    created_at: Mapped[datetime]
    expires_at: Mapped[datetime]


# --- Cart and orders. Every row belongs to one user. ---


class Cart(Base):
    __tablename__ = "carts"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    restaurant_id: Mapped[str | None] = mapped_column(ForeignKey("restaurants.id"))
    # Goes up on every change. A confirmation only works for the version it was issued for.
    version: Mapped[int] = mapped_column(default=0)


class CartItem(Base):
    __tablename__ = "cart_items"
    __table_args__ = (CheckConstraint("quantity > 0", name="quantity_positive"),)

    user_id: Mapped[str] = mapped_column(ForeignKey("carts.user_id"), primary_key=True)
    dish_id: Mapped[str] = mapped_column(ForeignKey("dishes.id"), primary_key=True)
    quantity: Mapped[int]
    dish: Mapped[Dish] = relationship(lazy="joined")


class Confirmation(Base):
    """Proof that the server showed this exact order. place_order spends it."""

    __tablename__ = "confirmations"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    cart_version: Mapped[int]
    total: Mapped[int]
    address: Mapped[str]
    # 1 for a first yes, 2 for the second one that large orders need.
    step: Mapped[int] = mapped_column(default=1)
    created_at: Mapped[datetime]
    expires_at: Mapped[datetime]
    used_at: Mapped[datetime | None]


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        # The database itself refuses a second order for the same confirmation.
        UniqueConstraint("confirmation_id", name="one_order_per_confirmation"),
    )

    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"))
    confirmation_id: Mapped[str] = mapped_column(ForeignKey("confirmations.id"))
    total: Mapped[int]
    address: Mapped[str]
    prep_minutes: Mapped[int]
    travel_minutes: Mapped[int]
    placed_at: Mapped[datetime]
    # Cancelling is the only status we store. The rest is worked out from placed_at.
    cancelled_at: Mapped[datetime | None]
    restaurant: Mapped[Restaurant] = relationship(lazy="joined")
    items: Mapped[list["OrderItem"]] = relationship(lazy="selectin", order_by="OrderItem.dish_id")


class OrderItem(Base):
    """Name and price are copied, so old orders stay correct if the menu changes."""

    __tablename__ = "order_items"

    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"), primary_key=True)
    dish_id: Mapped[str] = mapped_column(ForeignKey("dishes.id"), primary_key=True)
    name: Mapped[str]
    veg_type: Mapped[str] = mapped_column(String(16))
    unit_price: Mapped[int]
    quantity: Mapped[int]


# --- Ordering together. Friends come in through a link and need no account. ---


class SharedCart(Base):
    """A link with which friends add food to someone's cart. See core/together.py."""

    __tablename__ = "shared_carts"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)  # the end of the link
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    # Whose menu friends see for as long as the cart is empty. None: the link was made with
    # nothing to go by, and the first dish anyone adds picks the restaurant.
    restaurant_id: Mapped[str | None] = mapped_column(ForeignKey("restaurants.id"))
    open_until: Mapped[datetime]
    order_id: Mapped[str | None] = mapped_column(ForeignKey("orders.id"), index=True)
    # Goes up with every change to the link or to who has joined. The cart has a number of its own.
    version: Mapped[int] = mapped_column(default=0)
    friends: Mapped[list["Friend"]] = relationship(
        lazy="selectin", order_by="Friend.id", cascade="all, delete-orphan"
    )


class Friend(Base):
    __tablename__ = "friends"

    id: Mapped[int] = mapped_column(primary_key=True)
    shared_id: Mapped[int] = mapped_column(ForeignKey("shared_carts.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str]
    diet: Mapped[str] = mapped_column(String(16))
    allergens: Mapped[list[str]] = mapped_column(JSON)
    is_done: Mapped[bool] = mapped_column(default=False)  # has chosen everything they want
    wishes: Mapped[list["FriendDish"]] = relationship(
        lazy="selectin", order_by="FriendDish.dish_id", cascade="all, delete-orphan"
    )


class FriendDish(Base):
    """What a friend asked for. The cart alone says what there is."""

    __tablename__ = "friend_dishes"
    __table_args__ = (CheckConstraint("quantity > 0", name="friend_quantity_positive"),)

    friend_id: Mapped[int] = mapped_column(ForeignKey("friends.id"), primary_key=True)
    dish_id: Mapped[str] = mapped_column(ForeignKey("dishes.id"), primary_key=True)
    quantity: Mapped[int]


# --- Genie's conversation, one per user. ---


class Chat(Base):
    """What Genie remembers between two messages. See genie/memory.py."""

    __tablename__ = "chats"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    memory: Mapped[dict] = mapped_column(JSON)


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    role: Mapped[str] = mapped_column(String(16))  # user or genie
    text: Mapped[str]
    # The tool calls and cards that came with the text, so a reload shows them again.
    events: Mapped[list[dict]] = mapped_column(JSON)
    created_at: Mapped[datetime]
