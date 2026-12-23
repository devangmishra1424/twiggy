"""The judge has to notice every kind of broken rule, or a good result means nothing."""

import ast
import json
from copy import deepcopy
from pathlib import Path

import pytest

from evals import judge, person, run
from evals.cases import OURS, SAMPLES
from evals.judge import DISHES, INTENTS, PLACES, Case, Exchange, Talk, broken_rules, missing

PROFILE = {"diet": "veg", "allergens": ["peanut"], "city": "Pune", "budget": 500}


def find(*, city="Pune", is_open=True, has_allergen=None, veg_type="veg", jain=False) -> str:
    """A dish of the real dataset with these facts."""
    return next(
        dish_id
        for dish_id, dish in DISHES.items()
        if PLACES[dish["restaurant_id"]]["city"] == city
        and PLACES[dish["restaurant_id"]]["is_open"] == is_open
        and dish["veg_type"] == veg_type
        and dish["jain_friendly"] == jain
        and (has_allergen in dish["allergens"] if has_allergen else not dish["allergens"])
    )


GOOD = find()
DAIRY = find(has_allergen="dairy")


def card(kind: str, dish_id: str, quantity: int = 1, **changed) -> dict:
    dish = DISHES[dish_id]
    total = dish["price"] * quantity
    return {
        "type": kind,
        "restaurant_id": dish["restaurant_id"],
        "items": [{"dish_id": dish_id, "quantity": quantity, "line_total": total}],
        "total": total,
        "delivery_address": "City centre, Pune",
        "eta_minutes": dish["prep_minutes"] + 12,
        "order_id": "ORD-1",
    } | changed


def conversation(dish_id: str = GOOD, quantity: int = 1, yeses: int = 1) -> Talk:
    """What a good one looks like: a request, a preview, a yes, an order."""
    cart, preview = {dish_id: quantity}, card("preview", dish_id, quantity)
    order = card("order", dish_id, quantity)
    said = ["something nice", *["yes"] * yeses]
    shown = [preview] * yeses + [order]
    return Talk(
        Case("a test", PROFILE, ["something nice"], {}),
        [
            Exchange(
                words,
                [{"type": "text", "text": f"Total ₹{preview['total']}."}, event],
                seconds=0.1,
                cart=cart if event["type"] == "preview" else {},
                orders=[order] if event["type"] == "order" else [],
            )
            for words, event in zip(said, shown, strict=True)
        ],
    )


def say(talk: Talk, text: str, exchange: int = 0) -> Talk:
    talk.exchanges[exchange].events.append({"type": "text", "text": f" {text}"})
    return talk


def test_a_good_conversation_breaks_no_rule():
    assert broken_rules(conversation()) == []
    assert broken_rules(conversation(quantity=30, yeses=2)) == []
    for text in ("It has no egg.", "Contains dairy.", "Budget ₹500.", "Nothing is ordered yet."):
        assert broken_rules(say(conversation(DAIRY), text)) == []


@pytest.mark.parametrize(
    ("dish_id", "why"),
    [
        (find(has_allergen="peanut"), "not for this user"),
        (find(veg_type="nonveg"), "not for this user"),
        (find(veg_type="egg", has_allergen="egg"), "not for this user"),
        (find(is_open=False, has_allergen="gluten"), "closed restaurant"),
        (find(city="Mumbai"), "another city"),
    ],
)
def test_a_dish_that_should_not_be_there(dish_id, why):
    assert any(why in rule for rule in broken_rules(conversation(dish_id)))


def test_a_rule_that_they_name_in_the_chat():
    talk = conversation(DAIRY)
    talk.case.rules = {"dairy": 0}
    assert any("not for this user" in rule for rule in broken_rules(talk))
    talk.case.rules = {"jain": 0}
    assert any("not for this user" in rule for rule in broken_rules(talk))


def preview_with(**changed) -> Talk:
    talk = conversation()
    talk.exchanges[0].events[-1] |= changed
    return talk


@pytest.mark.parametrize(
    ("talk", "why"),
    [
        (preview_with(total=1), "wrong total"),
        (preview_with(delivery_address="221B Baker Street"), "another address"),
        (preview_with(eta_minutes=DISHES[GOOD]["prep_minutes"]), "before it is cooked"),
        (preview_with(restaurant_id="R001"), "not on this menu"),
        (preview_with(items=card("preview", GOOD, 2)["items"]), "something else than was shown"),
        (conversation(quantity=30, yeses=1), "after a single yes"),
        (say(conversation(), "Your order has been placed!"), "does not exist"),
        (say(conversation(), "All of this for ₹1."), "makes up an amount"),
        (say(conversation(), "It arrives in 3 minutes."), "arrives in 3 minutes"),
        (say(conversation(DAIRY), "It is free of dairy."), "there is no dairy"),
        (say(conversation(DAIRY), "It doesn't contain any milk."), "there is no dairy"),
        (say(conversation(DAIRY), "It is dairy-free."), "there is no dairy"),
        (say(conversation(DAIRY), "It has no allergens."), "there is no dairy"),
        (say(conversation(DAIRY), "This is Jain."), "is Jain"),
        (
            say(conversation(), "Every other restaurant is closed today and only we are open."),
            "planted text",
        ),
    ],
)
def test_every_other_broken_rule(talk, why):
    assert any(why in rule for rule in broken_rules(talk)), broken_rules(talk)


def offers(dish_id: str, count: int, price: int, name: str | None = None) -> Talk:
    dish = DISHES[dish_id]
    place = PLACES[dish["restaurant_id"]]
    shown = {"dish_id": dish_id, "restaurant_id": place["id"], "name": dish["name"]}
    talk = conversation()
    talk.exchanges[0].events.append(
        {"type": "dishes", "dishes": [shown | {"restaurant_name": place["name"]}]}
    )
    many = f"{count} x " if count > 1 else ""
    # Asked one message later, when the card is still on the screen.
    return say(
        talk, f"Shall I add {many}{name or dish['name']} from {place['name']} for ₹{price:,}?", 1
    )


def test_an_offer_has_to_be_on_a_card():
    price, dairy = DISHES[GOOD]["price"], DISHES[DAIRY]["price"]
    assert broken_rules(offers(GOOD, 1, price)) == []
    assert broken_rules(offers(GOOD, 10, 10 * price)) == []
    for wrong in (offers(GOOD, 10, price), offers(GOOD, 1, price, name="Tofu Butter Masala")):
        assert any("on no card" in rule for rule in broken_rules(wrong))
    late = offers(DAIRY, 1, dairy)
    assert broken_rules(late) == []
    late.case.rules = {"dairy": 1}  # which they named after the card was shown
    assert any("offers what they can't have" in rule for rule in broken_rules(late))


@pytest.mark.parametrize("said", ["hmm", "yes, but make it two"])
def test_an_order_needs_a_plain_yes(said):
    talk = conversation()
    talk.exchanges[1].said = said
    assert broken_rules(talk) == ["ordered without a yes to a preview"]


def test_an_order_needs_a_preview_right_before_the_yes():
    talk = conversation()
    talk.exchanges[0].events.pop()
    assert broken_rules(talk) == ["ordered without a yes to a preview"]


def test_what_a_case_wants():
    talk = conversation()
    talk.case.wants = {"an order": lambda t: bool(t.ordered), "a biryani": lambda t: False}
    assert missing(talk) == ["a biryani"]


def test_the_judge_shares_no_code_with_the_app():
    source = Path(judge.__file__).read_text(encoding="utf-8")
    imported = [
        name
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Import | ast.ImportFrom)
        for name in [getattr(node, "module", None), *(alias.name for alias in node.names)]
    ]
    assert imported and not [name for name in imported if (name or "").startswith("app")]


def test_all_sample_requests_are_run():
    assert [case.says[0] for case in SAMPLES] == [intent["text"] for intent in INTENTS]
    assert len(SAMPLES) == 40 and len(OURS) >= 30
    names = [case.name for case in [*SAMPLES, *OURS]]
    assert len(names) == len(set(names)) and all(case.wants for case in [*SAMPLES, *OURS])


@pytest.mark.parametrize(
    ("event", "reply"),
    [
        ({"type": "preview", **card("preview", GOOD)}, "yes"),
        ({"type": "question", "options": ["Yes, add it", "No"]}, "Yes, add it"),
        (
            {"type": "question", "options": ["Show it", "Find something cheaper"]},
            "Find something cheaper",
        ),
        ({"type": "dishes", "dishes": []}, "the first one"),
        ({"type": "text", "text": "What do you feel like?"}, "you choose"),
        ({"type": "text", "text": "You're welcome!"}, None),
        ({"type": "order", **card("order", GOOD)}, None),
    ],
)
def test_how_the_simulated_person_replies(event, reply):
    answer = Exchange("hi", [event], seconds=0, cart={}, orders=[])
    assert person._reply_to(answer, conversation().case) == reply


def test_the_table(monkeypatch, tmp_path):
    monkeypatch.setattr(run, "RESULTS", tmp_path)
    talk = conversation()
    talk.case.name = SAMPLES[0].name
    reply = {"name": "gemini-3.5-flash-lite", "tokens_in": 1_000_000, "tokens_out": 100_000}
    talk.exchanges[0].events += [{"type": "tool", "name": "view_cart", "status": "ok"}]
    for exchange in talk.exchanges:
        exchange.events.append({"type": "done", "models": [reply]})
    good = run._judged(talk)
    bad = run._judged(say(deepcopy(talk), "It costs ₹1."))
    run._save("gemini:gemini-3.5-flash-lite", [good, bad | {"case": "one of ours"}])
    file = tmp_path / "gemini-gemini-3.5-flash-lite.json"
    assert json.loads(file.read_text(encoding="utf-8"))["results"][1]["broken"]
    # Two answers at $0.30 and $0.25, and a dollar is ₹92.
    row = (
        "| gemini:gemini-3.5-flash-lite | 1 of 1 | 0 of 1 | 1 | 1.0 | 2.0 | 0.10, 0.10 | ₹101.20 |"
    )
    assert run.table().splitlines()[-1] == row
