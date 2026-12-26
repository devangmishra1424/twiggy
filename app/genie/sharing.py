"""A link with which friends add to the cart from their own phones, see core/together.py.

Only the card shows the link and the names. A model reads later what Genie has said, and a name is
text from a stranger.
"""

from app import db
from app.core import together, wording
from app.core.errors import RuleError
from app.core.together import Together
from app.genie.memory import Waiting
from app.genie.turn import Turn


async def share(turn: Turn) -> bool:
    """False if the cart's restaurant can't take an order any more."""
    try:
        async with db.transaction() as session:
            table = await together.share(session, turn.user)
    except RuleError as refusal:
        turn.say(wording.for_person(refusal.message) or refusal.message)
        return False
    turn.memory.suggested = {}  # friends come to this restaurant, so it's no longer just an idea
    turn.show_together(table)
    if len(table.people) > 1:
        turn.say(f"Your link works for another hour. {_who_is_done(table)}")
    elif table.restaurant_id is None:
        turn.say(
            "Here is the link. For the next hour, everyone who opens it can add food. No "
            "restaurant is picked yet: the first dish picks it, yours or a friend's. Only you can "
            "order."
        )
    else:
        turn.say(
            "Here is the link to your cart. For the next hour, everyone who opens it can add food "
            "from this restaurant, and only you can order. Tell me when everyone is done."
        )
    return True


async def who_wants_what(turn: Turn) -> None:
    async with db.reading() as session:
        table = await together.of_cart(session, turn.user)
    if table is None:
        turn.ask(
            "Nobody else adds to your cart so far. Shall I make a link for your friends?",
            ["Yes, share my cart", "No, just me"],
            Waiting(kind="share"),
        )
        return
    turn.say(_who_is_done(table))
    if turn.cart["items"] and _all_done(table):
        await turn.show_order()  # which says for whom each dish is
    else:
        turn.show_together(table)


async def stop(turn: Turn) -> None:
    async with db.transaction() as session:
        was_open = (table := await together.of_cart(session, turn.user)) and table.is_open
        left = await together.stop_sharing(session, turn.user)
    if not was_open:
        turn.say("There is no open link to your cart.")
        return
    stays = " What your friends have chosen stays in your cart." if left else ""
    turn.say(f"The link is closed, so nobody else can add anything.{stays}")


def _all_done(table: Together) -> bool:
    return len(table.people) > 1 and all(friend.is_done for friend in table.people[1:])


def _who_is_done(table: Together) -> str:
    friends = len(table.people) - 1
    done = sum(friend.is_done for friend in table.people[1:])
    if not friends:
        return "Nobody has joined yet."
    if friends == 1:
        return "Your friend is done." if done else "Your friend is still choosing."
    if done == friends:
        return f"All {friends} friends are done."
    if not done:
        return f"{friends} friends are choosing."
    return f"{friends} friends have joined, and {done} of them {'is' if done == 1 else 'are'} done."
