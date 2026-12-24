"""The chain of free models: the formats of different servers, and who rests for how long."""

import json

import httpx2
import pytest

from app.config import Settings
from app.genie import models, tools
from app.genie.models import Model, Models, NoModel, models_from

FIRST, SECOND = Model("gemini", "g", "http://g/v1", "k1"), Model("groq", "q", "http://q/v1", "k2")


def server(*replies):
    """A chain of two models, with these replies in this order, and the requests they got."""
    left, requests = list(replies), []

    def reply(request):
        requests.append(request)
        answer = left.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer if isinstance(answer, httpx2.Response) else httpx2.Response(200, text=answer)

    client = httpx2.AsyncClient(transport=httpx2.MockTransport(reply))
    return Models([FIRST, SECOND], client), requests


async def ask(chain, offered=(), seconds=10):
    said = []
    reply = await chain.ask(lambda name: [], list(offered), lambda: said.append, seconds)
    return reply, said


def sse(*deltas, **extra):
    chunks = [{"choices": [{"delta": delta}]} for delta in deltas] + ([extra] if extra else [])
    return "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"


def piece(index=None, id=None, name=None, arguments=None, **extra):
    function = {k: v for k, v in (("name", name), ("arguments", arguments)) if v is not None}
    part = {"function": function, **extra}
    part |= {"index": index} if index is not None else {}
    return {"tool_calls": [part | ({"id": id} if id is not None else {})]}


OK = sse({"content": "Hello."})


async def test_characters_that_only_look_like_a_space():
    chain, _ = server(
        sse(
            {"content": "₹\u202f49 for Gulab\xa0Jamun,\u2009non\u2011dairy"},
            {"content": "\u200b"},
            {"content": " and\ufeff mild. नमस्\u200dते"},  # that last one belongs to the word
        )
    )
    reply, said = await ask(chain)
    assert reply.text == "₹ 49 for Gulab Jamun, non-dairy and mild. नमस्\u200dते"
    assert "".join(said) == reply.text and len(said) == 2


DOSA = '{"query": "dosa"}'


@pytest.mark.parametrize(
    "deltas",
    [
        # In pieces, as OpenAI and Groq do
        [
            piece(0, "a", "search_restaurants", ""),
            piece(0, arguments='{"query"'),
            piece(0, arguments=': "dosa"}'),
            piece(1, "b", "view_cart", "{}"),
        ],
        # Whole, but with the same index, no index or no id
        [
            piece(0, "a", "search_restaurants", DOSA),
            piece(0, "b", "view_cart", "{}"),
        ],
        [
            piece(None, "a", "search_restaurants", DOSA),
            piece(None, "b", "view_cart"),
        ],
        [piece(0, "", "search_restaurants", DOSA), piece(0, "", "view_cart", "{}")],
        # The id and name are repeated with every piece
        [
            piece(0, "a", "search_restaurants", '{"query"'),
            piece(0, "a", "search_restaurants", ': "dosa"}'),
            piece(1, "b", "view_cart", "{}"),
        ],
    ],
)
async def test_every_way_to_stream_tool_calls(deltas):
    chain, _ = server(sse(*deltas))
    reply, _ = await ask(chain)
    calls = [call["function"] for call in reply.calls]
    assert [call["name"] for call in calls] == ["search_restaurants", "view_cart"]
    assert json.loads(calls[0]["arguments"]) == {"query": "dosa"}
    assert len({call["id"] for call in reply.calls}) == 2


async def test_googles_signature_goes_back_with_the_call():
    signature = {"google": {"thought_signature": "abc"}}
    chain, _ = server(sse(piece(0, "a", "view_cart", "{}", extra_content=signature)))
    reply, _ = await ask(chain)
    sent_back = reply.as_message()["tool_calls"][0]
    assert sent_back["extra_content"] == signature and "index" not in sent_back


@pytest.mark.parametrize("place", ["usage", "x_groq"])
async def test_tokens_are_counted_with_the_thinking(place):
    usage = {"prompt_tokens": 900, "completion_tokens": 20, "total_tokens": 960}
    extra = {"usage": usage} if place == "usage" else {"x_groq": {"usage": usage}}
    chain, _ = server(sse({"content": "Hi."}, **extra))
    reply, said = await ask(chain)
    assert (reply.tokens_in, reply.tokens_out, said) == (900, 60, ["Hi."])


async def test_each_server_gets_the_tools_as_it_wants_them():
    offered = await tools.for_the_model()
    chain, requests = server(httpx2.Response(500), OK)
    await ask(chain, offered)
    for_google, for_groq = (
        {t["function"]["name"]: t["function"]["parameters"] for t in json.loads(r.content)["tools"]}
        for r in requests
    )
    city = "search_restaurants"
    assert "city" not in for_google[city]["properties"]
    assert for_google[city]["properties"]["max_price"]["type"] == "integer"
    assert for_groq[city]["properties"]["max_price"]["type"] == ["integer", "null"]
    assert for_groq["add_to_cart"]["properties"]["dish_id"]["type"] == "string"  # required
    assert None in for_groq["add_to_cart"]["properties"]["mode"]["enum"]
    assert requests[1].headers["authorization"] == "Bearer k2"


@pytest.fixture
def pass_time(monkeypatch):
    now = 1000.0
    monkeypatch.setattr(models.time, "monotonic", lambda: now)

    def move(seconds):
        nonlocal now
        now += seconds

    return move


DAILY = '{"error": {"message": "Quota exceeded: GenerateRequestsPerDayPerProjectPerModel"}}'


@pytest.mark.parametrize(
    ("reply", "rest"),
    [
        (httpx2.Response(429, headers={"retry-after": "7"}), 7),
        (httpx2.Response(429, text='{"retryDelay": "21s"}'), 21),
        (httpx2.Response(429, headers={"retry-after": "Wed, 23 Dec 2026 07:28:00 GMT"}), 60),
        (httpx2.Response(429, text=DAILY), 3600),
        (httpx2.Response(429, text="tokens per day (TPD): Limit 200000"), 3600),
        (httpx2.Response(401), 3600),
        (httpx2.Response(404), 3600),
        (httpx2.Response(503), 30),
        (httpx2.ReadTimeout("slow"), 30),
    ],
)
async def test_how_long_a_failed_model_rests(pass_time, reply, rest):
    chain, requests = server(reply, OK, OK, OK)
    assert (await ask(chain))[0].model == "q"
    pass_time(rest - 1)
    assert (await ask(chain))[0].model == "q"
    pass_time(2)
    assert (await ask(chain))[0].model == "g"
    assert len(requests) == 4


async def test_a_refused_request_does_not_block_the_model_for_others(pass_time):
    bad = httpx2.Response(400, text="tool_use_failed")
    chain, _ = server(bad, OK, OK, bad, OK, bad, OK, bad, OK, OK)
    assert [(await ask(chain))[0].model for _ in range(5)] == ["q", "g", "q", "q", "q"]
    assert chain.awake() == [SECOND]  # three in a row, so it is not about one message
    pass_time(301)
    assert (await ask(chain))[0].model == "g"


async def test_no_model_left():
    chain, requests = server(httpx2.Response(401), httpx2.ConnectError("down"))
    with pytest.raises(NoModel):
        await ask(chain)
    with pytest.raises(NoModel):
        await ask(chain)
    assert len(requests) == 2
    with pytest.raises(NoModel):
        await ask(server(OK)[0], seconds=0)


def test_a_pasted_key_may_end_with_a_line_break(monkeypatch):
    """No request could carry it, and Genie would go on without a model."""
    monkeypatch.setenv("GROQ_API_KEY", " key\n")
    assert Settings(_env_file=None).groq_api_key == "key"


def test_the_chain_comes_from_the_settings():
    def chain(**settings):
        return [m.name for m in models_from(Settings(_env_file=None, **settings))]

    assert chain(gemini_api_key="", groq_api_key="") == []
    assert chain(gemini_api_key="", groq_api_key="k") == [
        "openai/gpt-oss-120b",
        "openai/gpt-oss-20b",
    ]
    assert chain(gemini_api_key="k", groq_api_key="")[0].startswith("gemini-")
    local = {"other_base_url": "http://localhost:8080/v1/", "other_api_key": "none"}
    assert chain(genie_models="other:qwen3, groq:x,", groq_api_key="", **local) == ["qwen3"]
