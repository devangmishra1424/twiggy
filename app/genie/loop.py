"""Lets a model work on one message: it answers, its tool calls run, and it gets the results.

What keeps this safe is in turn.py, where every call goes through the same checks. This file
decides when the model may go on, when it has to stop, and which of its words are shown.
"""

import time
from typing import NamedTuple

from app.core import accounts, diet
from app.core.views import rupees
from app.genie import models, prompt, speak, tools
from app.genie.turn import Turn

MOST_STEPS = 5
MOST_TOOL_CALLS = 12
MOST_SECONDS = 45
# These end the answer, so they run after everything else that came in the same step.
_LAST = {"preview_order", "ask_user"}


class Step(NamedTuple):
    """One answer of a model, and what came of its tool calls."""

    reply: models.Reply
    results: list[str]
    correction: str | None = None


async def run(turn: Turn, portions: int = 0) -> bool:
    """False if no model brought it to an end, so that the plain rules have to."""
    chain = models.current()
    if not chain.awake():
        return False
    offered = await tools.for_the_model()
    start = prompt.messages(
        accounts.profile_view(turn.user),
        turn.usual,
        turn.memory,
        turn.cart,
        _hints(turn, portions),
        turn.history,
        turn.message,
    )
    has_read = " ".join(m["content"] for m in start)
    until = time.monotonic() + MOST_SECONDS
    steps: list[Step] = []
    while len(steps) < MOST_STEPS and turn.tools.calls < MOST_TOOL_CALLS:
        text = None

        def new_text(has_read=has_read) -> models.OnText:
            nonlocal text
            turn.new_paragraph()
            text = speak.ModelText(turn.write, has_read, turn.wishes.cannot_check)
            return text.add

        try:
            reply = await chain.ask(
                lambda name: [*start, *_so_far(steps, name)],
                offered,
                new_text,
                until - time.monotonic(),
            )
        except models.NoModel:
            break
        turn.replies.append(reply)

        results = [""] * len(reply.calls)
        by_time = sorted(enumerate(reply.calls), key=lambda c: c[1]["function"]["name"] in _LAST)
        for i, call in by_time:
            name = call["function"]["name"]
            if name in _LAST:
                _finish(text, turn, questions=False)
            if turn.tools.calls >= MOST_TOOL_CALLS:
                results[i] = "REFUSED. That is enough for one message."
                continue
            results[i] = await turn.use(name, call["function"]["arguments"])
            if turn.finished:
                return True
        has_read += " ".join(results)
        await turn.settle_restaurant()
        # Between two tool calls the model is not waiting for an answer, so it can't ask.
        may_ask = turn.may_ask or turn.showed_dishes
        questions = may_ask and not (reply.calls or turn.order_comes_next)
        wrong = _finish(text, turn, questions=questions)
        if turn.finished:
            return True
        if not reply.calls:
            if not wrong and text.asked_in_vain and not may_ask:
                wrong = "You asked them last time too. Choose now, and say what you assumed."
            elif not (wrong or text.shown):
                wrong = "They could not see any of that. Tell them in one or two plain sentences."
            if not wrong:
                turn.memory.asked = text.asked
                return True
            if any(step.correction for step in steps):
                break  # it insists on something false
        steps.append(Step(reply, results, None if reply.calls else wrong))
    if turn.order:
        turn.say(turn.order["message"])
        return True
    return turn.cart_changed  # then only the preview is missing, and code can do that


def _finish(text: speak.ModelText, turn: Turn, *, questions: bool) -> str | None:
    facts = speak.Facts(
        order_status=turn.order and turn.order["status"],
        cart_changed=turn.cart_changed,
        in_cart=turn.cart["items"],
        on_screen=turn.memory.on_screen,
        avoided={*turn.user.allergens, *turn.memory.allergens},
        diet=diet.stricter(turn.user.diet, turn.memory.diet),
    )
    return text.finish(facts, questions=questions)


def _hints(turn: Turn, portions: int) -> list[str]:
    """What code has noticed or done already."""
    hints = []
    if turn.waits_for("order"):
        hints.append(
            "The order above was waiting for their yes. This message is not a clear yes, so it is "
            "not ordered. Make the change they want or answer them. The order is shown again."
        )
    if portions:
        hints.append(f"They want {portions} portions of what they name now.")
    if not turn.may_ask:
        hints.append("You asked them last time, so act now and don't ask again.")
    if turn.new_limit:
        hints.append(f"The whole order may cost {rupees(turn.new_limit)}, all portions together.")
    if turn.text:
        hints.append(f"You have already answered them this, so don't repeat it: {turn.text}")
    if turn.withdrew:
        hints.append(f"So now find something else for this request: {turn.memory.last_request}")
    return hints


def _so_far(steps: list[Step], model: str) -> list[dict]:
    """What was done for this message, in the form that this model can read.

    A model gets its own tool calls back as they were. What another model did before it failed is
    told in words, because models don't accept each other's calls.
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
                {"role": "user", "content": "Already done for you:\n" + "\n".join(done)}
            )
        if step.correction:
            messages.append({"role": "user", "content": f"(Twiggy: {step.correction})"})
    return messages
