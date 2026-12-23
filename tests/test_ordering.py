"""The cart, the confirmation step and orders, tested below REST and MCP."""

import asyncio

import pytest

from app.config import get_settings
from app.core import accounts, cart, checkout, orders
from app.core.errors import RuleError
from app.models import Dish, User


async def refused(code, awaitable):
    with pytest.raises(RuleError) as error:
        await awaitable
    assert error.value.code == code
    return error.value.message


async def test_blocked_dishes_never_reach_the_cart(new_user, run):
    user = await new_user(diet="veg", allergens=["peanut"])
    await refused("ALLERGEN_BLOCKED", run(cart.change_cart, user, "D9003"))
    await refused("DIET_BLOCKED", run(cart.change_cart, user, "D9005"))
    await refused("DIET_BLOCKED", run(cart.change_cart, user, "D9009"))  # veg label, has egg
    # The "set quantity" route is guarded too.
    await refused("ALLERGEN_BLOCKED", run(cart.change_cart, user, "D9003", 2, mode="set"))
    assert (await run(cart.cart_view, user)).items == []


async def test_closed_unknown_and_far_away_are_refused(new_user, run):
    user = await new_user()
    await refused("RESTAURANT_CLOSED", run(cart.change_cart, user, "D9031"))
    await refused("UNKNOWN_DISH", run(cart.change_cart, user, "D0000"))
    await refused("OUT_OF_AREA", run(cart.change_cart, user, "D9051"))


async def test_make_it_two_swap_and_remove(new_user, run):
    user = await new_user()
    await run(cart.change_cart, user, "D9006")
    two = await run(cart.change_cart, user, "D9006", 2, mode="set")
    assert [(i.dish_id, i.quantity) for i in two.items] == [("D9006", 2)]
    assert two.total == 360

    await run(cart.change_cart, user, "D9006", 0, mode="set")
    swapped = await run(cart.change_cart, user, "d9007")  # ids work in lower case
    assert [i.dish_id for i in swapped.items] == ["D9007"]


async def test_quantity_limits(new_user, run):
    user = await new_user()
    await refused("BAD_QUANTITY", run(cart.change_cart, user, "D9001", 0))
    await refused("TOO_MANY", run(cart.change_cart, user, "D9001", 51))
    await run(cart.change_cart, user, "D9001", 50)
    await refused("TOO_MANY", run(cart.change_cart, user, "D9001", 1))


async def test_a_cart_line_says_what_is_in_the_dish(new_user, run):
    """Someone who asks for "less spicy" or "without egg" means a dish in the cart."""
    user = await new_user()
    view = await run(cart.change_cart, user, "D9005")
    line = view.items[0]
    assert (line.spice_level, line.jain_friendly, line.allergens) == (4, False, ["egg"])


async def test_one_restaurant_per_cart(new_user, run):
    user = await new_user()
    await run(cart.change_cart, user, "D9001")
    message = await refused("DIFFERENT_RESTAURANT", run(cart.change_cart, user, "D9021"))
    assert "start_new_cart" in message
    fresh = await run(cart.change_cart, user, "D9021", start_new_cart=True)
    assert fresh.restaurant_id == "R902"
    assert [i.dish_id for i in fresh.items] == ["D9021"]


async def test_parallel_adds_are_all_counted(new_user, run):
    user = await new_user()
    await asyncio.gather(*(run(cart.change_cart, user, "D9001") for _ in range(8)))
    assert (await run(cart.cart_view, user)).items[0].quantity == 8


async def test_an_order_needs_a_preview_first(new_user, run):
    user = await new_user()
    await run(cart.change_cart, user, "D9001")
    await refused("INVALID_CONFIRMATION", run(checkout.place, user, "yes"))
    await refused("INVALID_CONFIRMATION", run(checkout.place, user, "cnf_0123456789abcdef"))

    shown = await run(checkout.preview, user)
    result = await run(checkout.place, user, shown.confirmation_id)
    assert result.status == "placed"
    assert result.order.total == shown.total == 100
    assert result.order.eta_minutes == shown.eta_minutes
    assert (await run(cart.cart_view, user)).items == []


async def test_an_empty_cart_has_no_preview(new_user, run):
    await refused("EMPTY_CART", run(checkout.preview, await new_user()))


async def test_a_confirmation_works_once(new_user, run):
    user = await new_user()
    await run(cart.change_cart, user, "D9001")
    shown = await run(checkout.preview, user)
    results = await asyncio.gather(
        *(run(checkout.place, user, shown.confirmation_id) for _ in range(6)),
        return_exceptions=True,
    )
    assert [getattr(r, "status", r.code if isinstance(r, RuleError) else r) for r in results].count(
        "placed"
    ) == 1
    assert len(await run(orders.list_orders, user)) == 1


async def test_a_confirmation_expires(new_user, run, move_clock):
    user = await new_user()
    await run(cart.change_cart, user, "D9001")
    shown = await run(checkout.preview, user)
    move_clock(seconds=get_settings().confirmation_ttl_seconds)
    await refused("CONFIRMATION_EXPIRED", run(checkout.place, user, shown.confirmation_id))


async def test_a_confirmation_only_fits_the_cart_it_was_shown_for(new_user, run):
    user = await new_user()
    await run(cart.change_cart, user, "D9001")
    shown = await run(checkout.preview, user)
    await run(cart.change_cart, user, "D9001", 1)
    await refused("ORDER_CHANGED", run(checkout.place, user, shown.confirmation_id))
    # Changing it back does not revive the old id.
    await run(cart.change_cart, user, "D9001", 1, mode="set")
    await refused("ORDER_CHANGED", run(checkout.place, user, shown.confirmation_id))


async def test_a_confirmation_belongs_to_one_user(new_user, run):
    alice, bob = await new_user(), await new_user()
    for user in (alice, bob):
        await run(cart.change_cart, user, "D9001")
    shown = await run(checkout.preview, alice)
    await refused("INVALID_CONFIRMATION", run(checkout.place, bob, shown.confirmation_id))


async def test_a_profile_change_after_the_preview_is_rechecked(new_user, run):
    user = await new_user()
    await run(cart.change_cart, user, "D9003")
    shown = await run(checkout.preview, user)

    async def become_allergic(session):
        stored = await session.get(User, user.id)
        return await accounts.update_profile(
            session, stored, accounts.ProfileUpdate(allergens=["peanut"])
        )

    allergic = await run(become_allergic)
    assert "peanut" in (await run(cart.cart_view, allergic)).note
    await refused("ALLERGEN_BLOCKED", run(checkout.place, allergic, shown.confirmation_id))

    async def move_house(session):
        stored = await session.get(User, user.id)
        return await accounts.update_profile(
            session, stored, accounts.ProfileUpdate(address="12 New Road", allergens=[])
        )

    moved = await run(move_house)
    await refused("ORDER_CHANGED", run(checkout.place, moved, shown.confirmation_id))


async def test_a_price_change_after_the_preview_is_noticed(new_user, run):
    user = await new_user()
    await run(cart.change_cart, user, "D9022")
    shown = await run(checkout.preview, user)

    async def set_price(session, price):
        (await session.get(Dish, "D9022")).price = price

    await run(set_price, 150)
    try:
        await refused("ORDER_CHANGED", run(checkout.place, user, shown.confirmation_id))
        assert (await run(checkout.preview, user)).total == 150
    finally:
        await run(set_price, 110)


async def test_over_budget_takes_one_yes_but_the_preview_says_so(new_user, run):
    user = await new_user(budget=500)
    await run(cart.change_cart, user, "D9008")  # 700
    shown = await run(checkout.preview, user)
    assert shown.over_budget_by == 200 and not shown.needs_second_yes
    assert "That is ₹200 over the usual ₹500 budget." in shown.summary
    assert (await run(checkout.place, user, shown.confirmation_id)).status == "placed"


@pytest.mark.parametrize(
    ("budget", "remark"),
    [
        (None, "above ₹2,000"),
        (5000, "above ₹2,000"),
        (500, "above ₹2,000 and ₹1,600 over the usual ₹500 budget"),
    ],
)
async def test_large_orders_need_a_second_yes(new_user, run, budget, remark):
    user = await new_user(budget=budget)
    await run(cart.change_cart, user, "D9008", 3)
    first = await run(checkout.preview, user)
    assert first.needs_second_yes and f"That is {remark}." in first.summary
    assert not first.is_second_check and "Shall I" in first.summary

    asked = await run(checkout.place, user, first.confirmation_id)
    assert (asked.status, asked.order, asked.order_id) == ("needs_second_yes", None, None)
    assert await run(orders.list_orders, user) == []
    # The first id is spent. Only an id from a new preview works.
    message = await refused("CONFIRMATION_USED", run(checkout.place, user, first.confirmation_id))
    assert "preview_order again" in message

    second = await run(checkout.preview, user)
    assert second.is_second_check and "Are you sure" in second.summary
    assert (await run(checkout.place, user, second.confirmation_id)).status == "placed"


async def test_the_first_yes_can_not_be_skipped_or_reused(new_user, run, move_clock):
    user = await new_user()

    async def preview_and_place():
        shown = await run(checkout.preview, user)
        return (await run(checkout.place, user, shown.confirmation_id)).status

    await run(cart.change_cart, user, "D9008", 3)
    # Previews alone don't count, however many there are.
    for _ in range(3):
        last = await run(checkout.preview, user)
    assert not last.is_second_check
    assert await preview_and_place() == "needs_second_yes"
    # A different order starts again, even at the same total.
    await run(cart.change_cart, user, "D9008", 4, mode="set")
    await run(cart.change_cart, user, "D9008", 3, mode="set")
    assert await preview_and_place() == "needs_second_yes"
    # So does one from a while ago.
    move_clock(seconds=get_settings().confirmation_ttl_seconds)
    assert await preview_and_place() == "needs_second_yes"
    assert await preview_and_place() == "placed"
    # And so does the next large order.
    await run(cart.change_cart, user, "D9008", 3)
    assert await preview_and_place() == "needs_second_yes"


async def test_the_preview_names_the_allergens(new_user, run):
    """The last chance to notice an allergy that is not in the profile."""
    user = await new_user()
    await run(cart.change_cart, user, "D9003")
    shown = await run(checkout.preview, user)
    assert "peanut" in shown.contains and "peanut" in shown.summary
    assert (await run(cart.cart_view, user)).contains == shown.contains


async def test_exactly_2000_does_not_ask_twice(new_user, run):
    user = await new_user()
    await run(cart.change_cart, user, "D9008", 2)
    await run(cart.change_cart, user, "D9001", 6)
    shown = await run(checkout.preview, user)
    assert shown.total == 2000
    assert (await run(checkout.place, user, shown.confirmation_id)).status == "placed"


async def order_upma(user, run):
    await run(cart.change_cart, user, "D9001")
    shown = await run(checkout.preview, user)
    return (await run(checkout.place, user, shown.confirmation_id)).order


async def test_the_order_moves_through_every_status(new_user, run, move_clock):
    user = await new_user()
    order = await order_upma(user, run)
    speed = get_settings().order_sim_speed
    seen = [order.status]
    for _ in range(order.eta_minutes + 1):
        move_clock(seconds=60 / speed)
        status = (await run(orders.track, user, order.order_id)).status
        if status != seen[-1]:
            seen.append(status)
    assert seen == ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]


async def test_cancel_until_it_leaves_the_kitchen(new_user, run, move_clock):
    user = await new_user()
    order = await order_upma(user, run)
    cancelled = await run(orders.cancel, user, order.order_id)
    assert cancelled.status == "CANCELLED"
    move_clock(hours=5)
    assert (await run(orders.track, user, order.order_id)).status == "CANCELLED"
    assert (await run(orders.cancel, user, order.order_id)).status == "CANCELLED"

    late = await order_upma(user, run)
    move_clock(minutes=late.eta_minutes / get_settings().order_sim_speed - 0.1)
    assert (await run(orders.track, user)).status == "OUT_FOR_DELIVERY"
    await refused("TOO_LATE_TO_CANCEL", run(orders.cancel, user, late.order_id))


async def test_orders_are_private(new_user, run):
    alice, bob = await new_user(), await new_user()
    order = await order_upma(alice, run)
    await refused("UNKNOWN_ORDER", run(orders.track, bob, order.order_id))
    await refused("UNKNOWN_ORDER", run(orders.cancel, bob, order.order_id))
    await refused("NO_ORDERS", run(orders.track, bob))
