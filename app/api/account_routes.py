"""Sign up, log in, profile and tokens."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app import db
from app.api.deps import Bearer, CurrentUser, RateLimit
from app.core import accounts, guests
from app.models import User

router = APIRouter(prefix="/api", tags=["accounts"])
few_logins = RateLimit(20)
few_signups = RateLimit(20)
few_eval_tokens = RateLimit(300)  # many tests at once are fine, a script that never stops is not


class Token(BaseModel):
    token: str


class Session(Token):
    user: accounts.Profile


class Guest(BaseModel):
    like: str = Field(description="The key of one of the people in /api/meta")


async def _token_for(session, user: User, label: str) -> str:
    return await accounts.issue_token(session, user, label, accounts.token_days(label))


@router.post("/auth/signup", status_code=201, dependencies=[Depends(few_signups)])
async def sign_up(form: accounts.SignUp) -> Session:
    async with db.transaction() as session:
        user = await accounts.sign_up(session, form)
        token = await _token_for(session, user, "web")
        return Session(token=token, user=accounts.profile_view(user))


@router.post("/auth/login", dependencies=[Depends(few_logins)])
async def log_in(form: accounts.Login) -> Session:
    async with db.transaction() as session:
        user = await accounts.log_in(session, form)
        await guests.restore(session, user)
        token = await _token_for(session, user, "web")
        return Session(token=token, user=accounts.profile_view(user))


@router.post("/auth/guest", status_code=201, dependencies=[Depends(few_signups)])
async def try_it(guest: Guest) -> Session:
    """One click instead of a form: a new account with a ready-made profile."""
    async with db.transaction() as session:
        user = await guests.create_guest(session, guest.like)
        token = await _token_for(session, user, "web")
        return Session(token=token, user=accounts.profile_view(user))


@router.post("/auth/logout", status_code=204)
async def log_out(bearer: Bearer, _: CurrentUser) -> None:
    async with db.transaction() as session:
        await accounts.revoke_token(session, bearer.credentials)


@router.post("/tokens", status_code=201)
async def create_mcp_token(user: CurrentUser) -> Token:
    """A separate long-lived token to paste into Cursor, Claude or another MCP client."""
    async with db.transaction() as session:
        return Token(token=await _token_for(session, user, "mcp"))


@router.get("/me")
async def get_profile(user: CurrentUser) -> accounts.Profile:
    return accounts.profile_view(user)


@router.patch("/me")
async def update_profile(form: accounts.ProfileUpdate, user: CurrentUser) -> accounts.Profile:
    async with db.transaction() as session:
        stored = await session.get_one(User, user.id)
        return accounts.profile_view(await accounts.update_profile(session, stored, form))


@router.post("/eval/token", dependencies=[Depends(few_eval_tokens)], tags=["eval"])
async def eval_token(form: accounts.EvalProfile | None = None) -> Token:
    """For automated tests: makes a fresh user with this profile and returns their token.

    It needs no login, so it can only ever create a new, empty account.
    """
    async with db.transaction() as session:
        user = await accounts.create_eval_user(session, form or accounts.EvalProfile())
        return Token(token=await _token_for(session, user, "eval"))
