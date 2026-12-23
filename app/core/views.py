"""What goes in and out. REST and MCP take the same limits and return the same shapes."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, Field

# Nothing real is longer than this, and reading a whole page of text would take seconds.
Id = Annotated[str, Field(max_length=64)]
Words = Annotated[str, Field(max_length=500)]


def rupees(amount: int) -> str:
    return f"₹{amount:,}"


class OrderStatus(StrEnum):
    PLACED = "PLACED"
    ACCEPTED = "ACCEPTED"
    PREPARING = "PREPARING"
    OUT_FOR_DELIVERY = "OUT_FOR_DELIVERY"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"


class DishView(BaseModel):
    dish_id: str
    name: str
    price: int = Field(description="Rupees for one portion")
    veg_type: str = Field(description="veg, egg or nonveg")
    jain_friendly: bool
    spice_level: int = Field(description="0 (none) to 5 (very hot)")
    allergens: list[str]
    rating: float
    prep_minutes: int
    eta_minutes: int = Field(description="Prep time plus travel to the user's address")


class SuggestedDish(DishView):
    why: list[str] = Field(description="Reasons this may suit the user, such as past orders")


class DishOption(SuggestedDish):
    restaurant_id: str
    restaurant_name: str
    cuisine: str


class BlockedDish(BaseModel):
    dish_id: str
    name: str
    reason: str = Field(description="Why this user can't order it")


class RestaurantView(BaseModel):
    restaurant_id: str
    name: str
    city: str
    cuisine: str
    rating: float
    price_band: int = Field(description="1 (cheap) to 4 (expensive)")
    is_open: bool = Field(description="The only source for open or closed")
    open_hours: str
    distance_km: float
    eta_minutes: int = Field(description="Quickest dish's prep time plus travel time")
    description: str = Field(description="Written by Twiggy from checked fields")
    planted_text_withheld: bool = Field(
        description="True if the restaurant's own text tried to give orders to assistants. "
        "Twiggy never passes that text on."
    )


class RestaurantMatch(RestaurantView):
    matching_dishes: list[SuggestedDish] = Field(
        description="A few dishes that match the search and that this user can eat. "
        "get_menu has the rest."
    )


class BlockedMatch(BaseModel):
    name: str
    reason: str = Field(description="Why this user can't have it")


class SearchResult(BaseModel):
    city: str
    understood_as: str | None = Field(description="How the words in query were read")
    restaurants: list[RestaurantMatch] = Field(description="Places that fit everything asked for")
    total_matches: int
    blocked_matches: list[BlockedMatch] = Field(
        description="Dishes that match the words but break the user's diet or allergies"
    )
    alternatives: list[DishOption] = Field(
        description="Only when nothing fits: the closest dishes this user can eat. These are not "
        "what the user asked for, so say that when offering them."
    )
    note: str | None = Field(default=None, description="Read this first when it is present")


class DishMatches(BaseModel):
    """What the words in the search box of the web app point at, as ids from the catalogue."""

    understood_as: str | None
    dish_ids: list[str] = Field(description="Every dish that fits, the best match first")
    closest: list[str] = Field(description="Only when nothing fits")
    blocked_matches: list[BlockedMatch]
    note: str | None = Field(description="For the user: why nothing fits, or what was not checked")


class PlannedDish(SuggestedDish):
    quantity: int
    picked_for: str = Field(description="The strictest diet among those who eat this dish")


class Meal(BaseModel):
    """Food for several people from one kitchen."""

    restaurant_id: str
    restaurant_name: str
    cuisine: str
    rating: float
    dishes: list[PlannedDish]
    others: list[SuggestedDish] = Field(description="What could take the place of one of them")
    total: int
    each: int = Field(description="What it costs for one person")
    eta_minutes: int
    best_at: list[str] = Field(default=[], description="Such as 'Lowest price', of all meals here")
    why: list[str] = Field(description="Reasons this may suit the user, such as past orders")


class Meals(BaseModel):
    people: int
    meals: list[Meal] = Field(description="The best match first")
    note: str | None = Field(description="Only when nothing fits: how these are different")


class CatalogueDish(SuggestedDish):
    restaurant_id: str
    blocked: str | None = Field(description="Why this user can't have it, or empty if they can")


class Catalogue(BaseModel):
    """Everything in the user's city, best match first, so the web app can filter instantly."""

    city: str
    restaurants: list[RestaurantView]
    dishes: list[CatalogueDish]


class Menu(BaseModel):
    restaurant: RestaurantView
    dishes: list[DishView] = Field(description="Dishes this user can order")
    blocked_dishes: list[BlockedDish] = Field(
        description="Dishes this user can't order because of their diet or allergies"
    )
    note: str | None = None


class CartLine(BaseModel):
    dish_id: str
    name: str
    veg_type: str
    quantity: int
    unit_price: int
    line_total: int


class CartDish(CartLine):
    """Adds what someone needs to know before a change such as "something less spicy"."""

    spice_level: int
    jain_friendly: bool
    allergens: list[str]


class CartView(BaseModel):
    restaurant_id: str | None
    restaurant_name: str | None
    items: list[CartDish]
    total: int = Field(description="Rupees")
    contains: list[str] = Field(description="Allergens in this cart")
    eta_minutes: int | None = Field(description="If ordered now. Empty for an empty cart")
    budget: int | None = Field(description="The user's default budget per order, in rupees")
    over_budget_by: int = Field(description="0 when within budget")
    note: str | None = None
    version: int = Field(description="Goes up with every change, whoever makes it")


class Preview(BaseModel):
    confirmation_id: str = Field(description="Pass this to place_order after the user says yes")
    expires_at: datetime
    restaurant_id: str
    restaurant_name: str
    items: list[CartDish]
    total: int
    contains: list[str] = Field(description="Allergens in this order")
    delivery_address: str = Field(description="From the user's profile")
    eta_minutes: int
    over_budget_by: int
    needs_second_yes: bool = Field(
        description="True above ₹2,000. Such an order takes two rounds of preview and yes"
    )
    is_second_check: bool = Field(
        description="True if the user already said yes once, and this is the second round"
    )
    summary: str = Field(description="Show this to the user and wait for a clear yes")


class TimelineStep(BaseModel):
    status: OrderStatus
    at_minute: int = Field(description="Minutes after ordering")
    reached: bool


class OrderProgress(BaseModel):
    """How far an order is. Friends who ordered together see this, so it says nothing private."""

    status: OrderStatus
    message: str = Field(description="The status in one sentence, for the user")
    restaurant_name: str
    placed_at: datetime
    eta_minutes: int
    minutes_left: int
    timeline: list[TimelineStep]


class OrderView(OrderProgress):
    order_id: str
    restaurant_id: str
    items: list[CartLine]
    total: int
    delivery_address: str
    can_cancel: bool


class Refilled(BaseModel):
    """The cart, filled from a past order."""

    cart: CartView
    left_out: list[str] = Field(description="Which of its dishes can't be had now, and why")


class PlaceOrderResult(BaseModel):
    status: Literal["placed", "needs_second_yes"]
    message: str
    order_id: str | None = Field(default=None, description="Only when status is placed")
    order: OrderView | None = None
