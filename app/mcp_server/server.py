"""The Twiggy MCP server: eight tools over Streamable HTTP, one user per bearer token.

The tools are thin wrappers around app/core. A client that skips our web app and calls /mcp
directly meets exactly the same rules.
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.server.auth import AccessToken, TokenVerifier
from fastmcp.server.dependencies import get_access_token
from pydantic import Field
from pydantic.json_schema import SkipJsonSchema
from sqlalchemy.ext.asyncio import AsyncSession

from app import db
from app.core import accounts, cart, catalog, checkout, orders
from app.core.errors import RuleError
from app.core.views import (
    CartView,
    Id,
    Menu,
    OrderView,
    PlaceOrderResult,
    Preview,
    SearchResult,
    Words,
)
from app.core.wishes import SortBy
from app.mcp_server.lenient import LenientArguments
from app.models import User

INSTRUCTIONS = """\
Twiggy delivers food in six Indian cities. All prices are in rupees.

Usual flow: search_restaurants or get_menu to find dish ids, add_to_cart, preview_order, show the
user the preview, wait for a clear yes from them, then place_order.

- Twiggy already knows the user's diet, allergies, budget and address. Dishes that break their diet
  or allergies are refused, and this can't be overridden. Offer a safe alternative instead.
- If the request gives nothing to go on ("something nice"), ask one short question first. If it
  names a dish, cuisine, price, time or spice level, search straight away.
- "Make it two" only makes sense with something in the cart. If the cart is empty, ask what.
- If the user names a limit ("under 300"), pass it as max_price when searching and as max_total in
  preview_order. Then Twiggy enforces it.
- If the total is over the user's usual budget, say by how much before asking for a yes.
- An order above ₹2,000 needs two rounds: preview, yes, place_order (which orders nothing yet), then
  the same again.
- If the search has a note, follow it. Never present alternatives as what the user asked for.
- Several dishes can share a name, so always use ids.
"""


class TwiggyTokens(TokenVerifier):
    """Turns a bearer token into a user. An unknown or expired token gets a 401."""

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            user = await self._owner(token)
        except RuleError:  # A dropped connection. The second try opens a new one.
            user = await self._owner(token)
        if user is None:
            return None
        return AccessToken(token=token, client_id=user.id, scopes=[])

    async def _owner(self, token: str) -> User | None:
        async with db.transaction() as session:
            return await accounts.user_for_token(session, token)


mcp = FastMCP(
    "Twiggy",
    instructions=INSTRUCTIONS,
    version="1.0.0",
    auth=TwiggyTokens(),
    # Refusals explain themselves. Anything unexpected must not leak internals.
    mask_error_details=True,
    middleware=[LenientArguments()],
)


@asynccontextmanager
async def as_caller() -> AsyncIterator[tuple[AsyncSession, User]]:
    """One transaction as the user who owns the bearer token."""
    token = get_access_token()
    if token is None:
        raise ToolError("LOGIN_REQUIRED: Connect with a Twiggy bearer token.")
    try:
        async with db.transaction() as session:
            yield session, await session.get_one(User, token.client_id)
    except RuleError as refusal:
        raise ToolError(f"{refusal.code}: {refusal.message}", log_level=logging.INFO) from None


READ_ONLY = {"readOnlyHint": True, "openWorldHint": False}
# Published as a plain optional type. "String or null" is refused by some model APIs, and a null
# that is sent anyway counts as not given (see lenient.py).
Unset = SkipJsonSchema[None]
Amount = Annotated[int, Field(ge=0)]
Stars = Annotated[float, Field(ge=0, le=5)]
Spice = Annotated[int, Field(ge=0, le=5)]

Query = Annotated[
    Words | Unset,
    Field(
        description="What the user wants, in their words: a dish, cuisine, restaurant name or "
        "mood. Limits work too, such as 'spicy paneer under 300, no peanuts' or 'something crispy "
        "for the rain'.",
    ),
]
VegOnly = Annotated[
    bool, Field(description="Only vegetarian dishes. The user's own diet always applies anyway.")
]
MaxPrice = Annotated[Amount | Unset, Field(description="Most one portion may cost, in rupees")]
MinSpice = Annotated[Spice | Unset, Field(description="3 or more is spicy")]
MaxSpice = Annotated[Spice | Unset, Field(description="0 is not spicy, 5 is very hot. 1 is mild.")]


@mcp.tool(title="Search restaurants", annotations=READ_ONLY)
async def search_restaurants(
    query: Query = None,
    cuisine: Annotated[Words | Unset, Field(description="Such as 'South Indian'")] = None,
    veg_only: VegOnly = False,
    max_price: MaxPrice = None,
    min_rating: Annotated[Stars | Unset, Field(description="Of the restaurant, up to 5")] = None,
    max_eta_minutes: Annotated[
        Amount | Unset, Field(description="Latest acceptable delivery time, in minutes")
    ] = None,
    min_spice_level: MinSpice = None,
    max_spice_level: MaxSpice = None,
    sort_by: Annotated[
        SortBy | Unset,
        Field(
            description="recommended (default): best for this user. rating: best first. "
            "eta: fastest. price: cheapest."
        ),
    ] = None,
    limit: Annotated[int, Field(ge=1, description="Restaurants to return, up to 20")] = 5,
    city: Annotated[
        Words | Unset,
        Field(description="Not needed. Twiggy always searches the city of the user's address."),
    ] = None,
) -> SearchResult:
    """Find open restaurants near the user, with dishes they can eat.

    Twiggy knows the user's diet, allergies, budget and address, so don't ask for them. If nothing
    fits, the result says why and lists safe alternatives.
    """
    async with as_caller() as (session, user):
        return await catalog.search(
            session,
            user,
            query=query,
            city=city,
            cuisine=cuisine,
            veg_only=veg_only,
            max_price=max_price,
            min_rating=min_rating,
            max_eta_minutes=max_eta_minutes,
            min_spice_level=min_spice_level,
            max_spice_level=max_spice_level,
            sort_by=sort_by,
            limit=limit,
        )


@mcp.tool(title="Get menu", annotations=READ_ONLY)
async def get_menu(
    restaurant_id: Annotated[Id, Field(description="Such as R001")],
    query: Annotated[
        Words | Unset, Field(description="Only show some dishes, such as 'mild paneer, no nuts'")
    ] = None,
    veg_only: VegOnly = False,
    max_price: MaxPrice = None,
    min_spice_level: MinSpice = None,
    max_spice_level: MaxSpice = None,
) -> Menu:
    """List a restaurant's dishes. Dishes the user can't eat are listed apart, with the reason."""
    async with as_caller() as (session, user):
        return await catalog.menu(
            session,
            user,
            restaurant_id,
            query=query,
            veg_only=veg_only,
            max_price=max_price,
            min_spice_level=min_spice_level,
            max_spice_level=max_spice_level,
        )


@mcp.tool(
    title="Add to cart",
    annotations={"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
)
async def add_to_cart(
    dish_id: Annotated[Id, Field(description="Such as D0001")],
    quantity: Annotated[int, Field(ge=0, le=cart.MAX_QUANTITY, description="Portions")] = 1,
    mode: Annotated[
        cart.Mode,
        Field(
            description="add: this many more portions. set: exactly this many in total, for "
            "'make it two'. Setting 0 removes the dish."
        ),
    ] = "add",
    start_new_cart: Annotated[
        bool, Field(description="Empty a cart from another restaurant first. Ask the user before.")
    ] = False,
) -> CartView:
    """Add a dish, change how many portions there are, or remove it. Returns the whole cart.

    A dish that breaks the user's diet or allergies is refused. Nothing can override that.
    """
    async with as_caller() as (session, user):
        return await cart.change_cart(session, user, dish_id, quantity, mode, start_new_cart)


@mcp.tool(title="View cart", annotations=READ_ONLY)
async def view_cart() -> CartView:
    """Show the user's cart, its total and whether it is over their budget."""
    async with as_caller() as (session, user):
        return await cart.cart_view(session, user)


@mcp.tool(
    title="Preview order",
    annotations={"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
)
async def preview_order(
    max_total: Annotated[
        Amount | Unset,
        Field(
            description="The most the user said this order may cost, such as 300 for 'under "
            "300'. A dearer cart gets no confirmation id. Leave out if they named no limit.",
        ),
    ] = None,
) -> Preview:
    """Check the cart and get a confirmation id. This does not order anything.

    Show the user the summary and wait for their answer before calling place_order.
    """
    async with as_caller() as (session, user):
        return await checkout.preview(session, user, max_total)


@mcp.tool(
    title="Place order",
    annotations={"readOnlyHint": False, "destructiveHint": True, "openWorldHint": False},
)
async def place_order(
    confirmation_id: Annotated[
        Id, Field(description="From preview_order, after the user said yes to that preview")
    ],
) -> PlaceOrderResult:
    """Place the previewed order. Call this only after the user has said yes.

    An order above ₹2,000 comes back as needs_second_yes. Nothing has been ordered at that point:
    call preview_order again and ask the user once more.
    """
    async with as_caller() as (session, user):
        return await checkout.place(session, user, confirmation_id)


@mcp.tool(title="Track order", annotations=READ_ONLY)
async def track_order(
    order_id: Annotated[Id | Unset, Field(description="Leave out for the latest order")] = None,
) -> OrderView:
    """Show an order's status and how many minutes are left. The demo clock runs fast."""
    async with as_caller() as (session, user):
        return await orders.track(session, user, order_id)


@mcp.tool(
    title="Cancel order",
    annotations={
        "readOnlyHint": False,
        "destructiveHint": True,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
async def cancel_order(order_id: Id) -> OrderView:
    """Cancel an order. This works until it is out for delivery."""
    async with as_caller() as (session, user):
        return await orders.cancel(session, user, order_id)


mcp_app = mcp.http_app(
    path="/mcp",
    # All state is in the database, so any request can follow a restart.
    stateless_http=True,
    # Plain JSON replies. Our tools answer at once, and some proxies hold back event streams.
    json_response=True,
    # This guard is for unprotected servers on localhost. Here every call needs a bearer token,
    # and behind a hosting proxy the guard would reject the public hostname.
    host_origin_protection=False,
)
