"""Ordering together: someone shares their cart, and friends add to it. See core/together.py.

Friends have a token of their own. It only works here, and an account's token doesn't.
"""

from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app import db
from app.api import streams
from app.api.account_routes import Token
from app.api.deps import Bearer, CurrentUser, RateLimit
from app.core import cart, together, wording
from app.core.errors import RuleError
from app.core.together import (
    FriendMenu,
    FriendUpdate,
    FriendView,
    Invitation,
    Joining,
    Person,
    Place,
    Together,
)
from app.core.views import CartView, Id

router = APIRouter(prefix="/api", tags=["together"])
few_joins = RateLimit(60)


class ShareCart(BaseModel):
    restaurant_id: Id | None = Field(default=None, description="Only if the cart is empty")


class Choice(BaseModel):
    dish_id: Id
    quantity: int = Field(ge=0, le=cart.MAX_QUANTITY, description="For this friend, in all")


class CartNow(BaseModel):
    cart: CartView
    together: Together | None = Field(description="Only while the cart is shared")


# --- For the owner of the cart ---


@router.post("/together")
async def share_cart(body: ShareCart, user: CurrentUser) -> Together:
    """Makes a link for friends, or opens the one there is for another hour."""
    async with db.transaction() as session:
        return await together.share(session, user, body.restaurant_id)


@router.delete("/together")
async def stop_sharing(user: CurrentUser) -> Together | None:
    async with db.transaction() as session:
        return await together.stop_sharing(session, user)


@router.delete("/together/friends/{name}")
async def remove_friend(name: Id, user: CurrentUser) -> Together | None:
    """Together with what they have chosen. The names of those who order together all differ."""
    async with db.transaction() as session:
        return await together.remove(session, user, name)


@router.get("/cart/live")
async def follow_cart(user: CurrentUser) -> StreamingResponse:
    """Server-sent events: the cart now, and again whenever anyone changes it."""

    async def look() -> CartNow:
        async with db.reading() as session:
            now = await cart.cart_view(session, user)
            now.note = wording.note_for_person(now.note)
            return CartNow(cart=now, together=await together.of_cart(session, user))

    def until_the_link_closes(now: CartNow) -> float:
        return together.seconds_open(now.together.open_until) if now.together else 24 * 3600

    return await streams.follow(user.id, look, until_the_link_closes)


@router.get("/orders/{order_id}/people")
async def who_gets_what(order_id: Id, user: CurrentUser) -> list[Person]:
    """Of an order from a shared cart. Empty for any other order."""
    async with db.reading() as session:
        return await together.who_gets_what(session, user, order_id)


# --- For friends ---


@router.get("/together/{code}")
async def read_invitation(code: Id) -> Invitation:
    async with db.reading() as session:
        return await together.invitation(session, code)


@router.post("/together/{code}", status_code=201, dependencies=[Depends(few_joins)])
async def join(code: Id, form: Joining) -> Token:
    """The token is for the calls under /api/friend."""
    async with db.transaction() as session:
        return Token(token=await together.join(session, code, form))


async def _friend_token(bearer: Bearer) -> str:
    if bearer is None:
        raise RuleError("NOT_JOINED", "Open the link that you got, and join first.", 401)
    return bearer.credentials


FriendToken = Annotated[str, Depends(_friend_token)]


@router.get("/friend")
async def look(token: FriendToken) -> FriendView:
    async with db.reading() as session:
        return await together.friend_view(session, token)


@router.get("/friend/live")
async def follow(token: FriendToken) -> StreamingResponse:
    """Server-sent events: what everyone has chosen, and later how far the order is."""
    async with db.reading() as session:
        host = await together.host_of(session, token)
    # However many pages friends open, the owner of the cart still gets one.
    return await streams.follow(
        host, lambda: look(token), together.seconds_to_next_look, keep_free=10
    )


@router.get("/friend/places")
async def read_places(token: FriendToken) -> list[Place]:
    """Where the order could come from, while nobody has picked."""
    async with db.reading() as session:
        return await together.places(session, token)


@router.get("/friend/menu")
async def read_menu(token: FriendToken, restaurant_id: Id | None = None) -> FriendMenu:
    async with db.reading() as session:
        return await together.menu(session, token, restaurant_id)


@router.post("/friend/cart")
async def choose(choice: Choice, token: FriendToken) -> FriendView:
    async with db.transaction() as session:
        return await together.choose(session, token, choice.dish_id, choice.quantity)


@router.patch("/friend")
async def change_friend(form: FriendUpdate, token: FriendToken) -> FriendView:
    async with db.transaction() as session:
        return await together.change_friend(session, token, form)


@router.delete("/friend", status_code=204)
async def leave(token: FriendToken) -> None:
    async with db.transaction() as session:
        await together.leave(session, token)
