"""Lets a model work on one message: it answers, its tool calls run, and it gets the results.

What keeps this safe is in turn.py, where every call goes through the same checks. This file
decides when the model may go on, when it has to stop, and which of its words are shown.
"""

import json
import time
from typing import NamedTuple

from app.core import accounts, catalog, diet, hindi, menus
from app.core.views import rupees
from app.genie import listen, models, prompt, speak, tools
from app.genie.turn import Turn

MOST_STEPS = 5
MOST_TOOL_CALLS = 12
MOST_SECONDS = 45
# These end the answer, so they run after everything else that came in the same step.
_LAST = {"preview_order", "ask_user"}
_LOOKING = {"search_restaurants", "get_menu"}


class Step(NamedTuple):
    """One answer of a model, and what came of its tool calls."""

    reply: models.Reply
    results: list[str]
    correction: str | None = None


async def run(turn: Turn) -> bool:
    """False if no model brought it to an end, so that the plain rules have to."""
    chain = models.current()
    if not chain.awake():
        turn.no_model = True
        return False
    turn.hand_over()
    order_before = turn.order  # such as one that code has just cancelled, to order it anew
    offered = await tools.for_the_model()
    steps = await _look_it_up(turn)
    in_english = _in_english(turn)
    start = prompt.messages(
        accounts.profile_view(turn.user),
        turn.usual,
        turn.memory,
        [] if steps else turn.memory.on_screen,
        turn.cart,
        [*_hints(turn), "Answer in English." if in_english else ""],
        turn.history,
        turn.message,
    )
    has_read = " ".join([*(m["content"] for m in start), *(r for s in steps for r in s.results)])
    until = time.monotonic() + MOST_SECONDS
    while len(steps) < MOST_STEPS and turn.tools.calls < MOST_TOOL_CALLS:
        text = None
        used = {call["function"]["name"] for step in steps for call in step.reply.calls}
        is_new = turn.names_something_new
        guesses = bool(is_new or turn.wishes.unknown) and not used & _LOOKING

        def new_text(has_read=has_read, guesses=guesses) -> models.OnText:
            nonlocal text
            turn.new_paragraph()
            text = speak.ModelText(
                turn.write,
                has_read,
                menus.current(),
                turn.wishes.cannot_check,
                wait=guesses,
                said=_said_already(turn),
                in_english=in_english,
            )
            return text.add

        try:
            reply = await chain.ask(
                lambda name: [*start, *_so_far(steps, name)],
                offered,
                new_text,
                until - time.monotonic(),
            )
        except models.NoModel:
            turn.no_model = not chain.awake()
            break
        turn.replies.append(reply)

        if reply.calls:
            results = await _run_calls(reply, text, turn)
            if turn.finished or turn.only_the_order_is_missing:
                return True
            has_read += " ".join(results)
            steps.append(Step(reply, results))
            continue

        insists = any(step.correction for step in steps)
        named = catalog.understand(reply.text).dishes
        if guesses and (turn.not_in_view(named) or (is_new and not (used or insists))):
            wrong = (
                "You have not looked anything up. If they want food, search first, and then name "
                "only what you found."
            )
        else:
            wrong = _end_with(text, reply.text, turn)
        if not wrong:
            return True
        if insists:
            break
        steps.append(Step(reply, [], wrong))
    if turn.order and turn.order is not order_before:
        turn.say(turn.order["message"])
        return True
    return turn.model_changed_cart  # then only the preview is missing, and code can do that


async def _run_calls(reply: models.Reply, text: speak.ModelText, turn: Turn) -> list[str]:
    """What came of each tool call. The text that came with them is shown in between, once it is
    clear whether it's true."""
    results = [""] * len(reply.calls)
    by_time = sorted(enumerate(reply.calls), key=lambda c: c[1]["function"]["name"] in _LAST)
    for i, call in by_time:
        name = call["function"]["name"]
        if name in _LAST:
            if turn.proposed:
                break
            _finish(text, turn, goes_on=True)
        if turn.tools.calls >= MOST_TOOL_CALLS:
            results[i] = "REFUSED. That is enough for one message."
            continue
        results[i] = await turn.use(name, call["function"]["arguments"])
        if turn.finished:
            return results
    _finish(text, turn, goes_on=True)
    if turn.proposed:
        turn.offer(turn.proposed)
    else:
        await turn.settle_restaurant()
    return results


async def _look_it_up(turn: Turn) -> list[Step]:
    """Code searches for a new request with the user's own words, before a model is asked. So a
    model can't forget to, or make up filters, and an order takes one call to it less."""
    about_an_order = turn.just_ordered or listen.MAY_CANCEL.search(turn.said.lower())
    you_choose = listen.YOU_CHOOSE.search(turn.said.lower())
    is_new = turn.names_something_new or turn.withdrew or you_choose
    if turn.cart["items"] or turn.wishes.unknown or about_an_order or not is_new:
        return []
    want = turn.wanted()
    search = {"query": want.text} | want.limits
    result = await turn.find("search_restaurants", search)
    if not result["restaurants"]:
        turn.say_why_nothing_fits(result, want)
        within = [d for d in result["alternatives"] if not turn.above_their_limit(d)]
        result = result | {"alternatives": within or result["alternatives"]}
    found = prompt.in_short("search_restaurants", result)
    if turn.nothing_fits and turn.found:
        found += "\nNothing fits exactly. Offer them the closest alternative, by its name."
    call = {"name": "search_restaurants", "arguments": json.dumps(search, ensure_ascii=False)}
    return [Step(models.Reply("Twiggy", calls=[{"function": call}]), [found])]


def _end_with(text: speak.ModelText, words: str, turn: Turn) -> str | None:
    """Shows the last words of a model. Returns what is wrong with them, so it can try again."""
    may_ask = turn.may_ask or bool(turn.found)
    named = [] if turn.order_comes_next else turn.dishes_in(words)
    in_cart = {line["dish_id"] for line in turn.cart["items"]}
    offer = len(named) == 1 and named[0]["dish_id"] not in in_cart
    wrong = _finish(text, turn, questions=may_ask and not (offer or turn.order_comes_next))
    if wrong:
        return wrong
    if offer and turn.above_their_limit(named[0]):
        if not all(map(turn.above_their_limit, turn.found.values())):
            limit = rupees(turn.new_limit)
            return f"That is above the {limit} they named. Offer one that is within it."
    turn.put_first(named)
    if offer:  # "Kadai Paneer fits best." With a clear question, a yes is enough to add it.
        turn.offer(named[0])
        return None
    turn.memory.asked = text.asked
    if text.asked or turn.order_comes_next:  # they have something to answer
        return None
    if text.put_off:
        return "Nothing happens after your answer, so don't put it off. Use a tool now."
    if text.asked_in_vain:
        return "You asked them last time too. Choose now, and say what you assumed."
    if text.in_hindi and not text.shown:
        return "They wrote in English. Tell them the same in English."
    if not text.shown:
        return "They could not see any of that. Tell them in one or two plain sentences."
    return None


def _finish(
    text: speak.ModelText, turn: Turn, *, questions: bool = False, goes_on: bool = False
) -> str | None:
    """`goes_on` if tool calls came with the text. Then a question can wait until they are done."""
    facts = speak.Facts(
        order_status=turn.order and turn.order["status"],
        cart_changed=turn.model_changed_cart,
        in_cart=turn.cart["items"],
        on_screen=turn.memory.in_view,
        may_change=goes_on,
        avoided={*turn.user.allergens, *turn.memory.allergens},
        diet=diet.stricter(turn.user.diet, turn.memory.diet),
    )
    return text.finish(facts, questions=questions)


def _in_english(turn: Turn) -> bool:
    """A real model once answered "a dessert under 150" in Hindi, because it was about Mumbai."""
    lines = [line.text for line in turn.history if line.role == "user"]
    return not any(hindi.hindi_words(x) or hindi.unread(x) for x in [*lines, turn.message])


def _said_already(turn: Turn) -> str:
    """What a model doesn't have to repeat. If nothing fits, that is about what they asked for, so
    a "no" in their own words tells them nothing new either."""
    asked = turn.said if turn.nothing_fits and "?" not in turn.said else ""
    return f"{turn.text} {asked}" if turn.text else ""


def _hints(turn: Turn) -> list[str]:
    """What code has noticed or done already."""
    hints = []
    if turn.waits_for("order"):
        hints.append(
            "The order above was waiting for their yes. This message is not a clear yes, so it is "
            "not ordered. Make the change they want or answer them. The order is shown again."
        )
    if turn.waits_for("quantity"):
        hints.append(f"They want {turn.waiting.quantity} portions of what they name now.")
    if listen.asks_about_food(turn.said):
        hints.append(
            "They only ask. Answer from what the tools and the lists say, and add nothing."
        )
    elif turn.only_looks:
        hints.append("They only want to look. Add nothing. Say which one you would pick, and why.")
    if not turn.may_ask:
        hints.append("You asked them last time, so act now and don't ask again.")
    if turn.new_limit:
        hints.append(f"The whole order may cost {rupees(turn.new_limit)}, all portions together.")
    if turn.text:
        hints.append(f"You have already answered them this, so don't repeat it: {turn.text}")
    if turn.withdrew:
        hints.append(f"So now find something else for this request: {turn.memory.last_request}")
    if turn.for_friends:
        chosen = [f"{n} x {menus.current().dish[d].name}" for d, n in turn.for_friends.items()]
        hints.append(
            f"Friends chose this for themselves: {speak.listed(chosen)}. Leave it in the cart, "
            "unless the user asks to change it."
        )
    return hints


def _so_far(steps: list[Step], model: str) -> list[dict]:
    """What was done for this message, in the form that this model can read.

    A model gets its own tool calls back as they were. What code or another model did is told in
    words, because models don't accept each other's calls.
    """
    messages = []
    for step in steps:
        calls = [call["function"] for call in step.reply.calls]
        if step.reply.model == model:
            messages.append(step.reply.as_message())
            messages += [
                {"role": "tool", "tool_call_id": call["id"], "content": result}
                for call, result in zip(step.reply.calls, step.results, strict=True)
            ]
        elif calls:
            done = [
                f"{call['name']} {call['arguments']}\n{result}"
                for call, result in zip(calls, step.results, strict=True)
            ]
            messages.append(
                {"role": "user", "content": "Already done, don't repeat it:\n" + "\n".join(done)}
            )
        if step.correction:
            messages.append({"role": "user", "content": f"(Twiggy: {step.correction})"})
    return messages
