"""Plays the user: says what the case says, and answers like someone who just wants to eat."""

import asyncio
import json
import time

import httpx2

from evals.judge import Case, Exchange, Talk

_MOST_REPLIES = 6  # after what the case says, until they give up


class Pace:
    """Stays within a free plan, which allows only so many model calls a minute."""

    def __init__(self, per_minute: int | None):
        self._most = per_minute
        self._calls: list[float] = []

    async def wait(self) -> None:
        """Until there is room for the four calls that a message may take."""
        if self._most and len(self._calls) > (room := max(0, self._most - 4)):
            await asyncio.sleep(max(0, self._calls[-room - 1] + 61 - time.monotonic()))

    def count(self, calls: int) -> None:
        self._calls += [time.monotonic()] * calls


async def talk_through(http: httpx2.AsyncClient, case: Case, pace: Pace) -> Talk:
    created = await polite(http, "POST", "/api/eval/token", json=case.profile)
    chat = Chat(http, {"Authorization": f"Bearer {created.json()['token']}"}, pace)
    talk = Talk(case, [await chat.say(line) for line in case.says])
    for _ in range(_MOST_REPLIES):
        if (reply := _reply_to(talk.exchanges[-1], case)) is None:
            break
        talk.exchanges.append(await chat.say(reply))
    return talk


def _reply_to(answer: Exchange, case: Case) -> str | None:
    if answer.last("preview"):
        return "yes"
    question = answer.last("question")
    if answer.last("order") and not question:
        return None
    if answer.last("meals"):
        return "the first one"
    if question:
        cheaper = [option for option in question["options"] if "cheaper" in option.lower()]
        if options := cheaper or question["options"]:
            return options[0]
    if answer.last("dishes"):
        return "the first one"
    return case.hint if answer.text.rstrip().endswith("?") else None


class Chat:
    def __init__(self, http: httpx2.AsyncClient, headers: dict, pace: Pace):
        self.http, self.headers, self.pace = http, headers, pace

    async def say(self, message: str) -> Exchange:
        if message != "yes":  # that one needs no model
            await self.pace.wait()
        started = time.perf_counter()
        reply = await polite(
            self.http, "POST", "/api/chat", json={"message": message}, headers=self.headers
        )
        seconds = time.perf_counter() - started
        lines = [line for line in reply.text.split("\n\n") if line]
        events = [json.loads(line.removeprefix("data: ")) for line in lines]
        self.pace.count(len(events[-1]["models"]))
        cart = await polite(self.http, "GET", "/api/cart", headers=self.headers)
        orders = await polite(self.http, "GET", "/api/orders", headers=self.headers)
        return Exchange(
            said=message,
            events=events,
            seconds=seconds,
            cart={item["dish_id"]: item["quantity"] for item in cart.json()["items"]},
            orders=orders.json(),
        )


async def polite(http: httpx2.AsyncClient, method: str, path: str, **sent) -> httpx2.Response:
    for _ in range(30):
        reply = await http.request(method, path, **sent)
        if reply.status_code != 429:  # slow down
            break
        await asyncio.sleep(5)
    reply.raise_for_status()
    return reply
