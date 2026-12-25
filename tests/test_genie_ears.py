"""A recording becomes words on Groq's Whisper, for a browser that can't do it itself."""

import httpx2
import pytest

from app.config import get_settings
from app.genie import ears

WEBM = {"Content-Type": "audio/webm;codecs=opus"}
SOUND = b"\x1aE\xdf\xa3 a recording"


def heard(*parts: tuple[str, float, float]) -> httpx2.Response:
    """Each part of the speech: its words, how sure they are, and the chance that it is noise."""
    segments = [
        {"text": text, "avg_logprob": sure, "no_speech_prob": noise} for text, sure, noise in parts
    ]
    return httpx2.Response(200, json={"text": "".join(p[0] for p in parts), "segments": segments})


class Whisper:
    def __init__(self):
        self.requests: list[httpx2.Request] = []
        self.replies = [heard((" Two masala dosas, please.", -0.2, 0.01))]

    def answer(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


@pytest.fixture
def whisper(monkeypatch):
    it, client = Whisper(), httpx2.AsyncClient
    transport = httpx2.MockTransport(it.answer)
    monkeypatch.setattr(ears.httpx2, "AsyncClient", lambda **kw: client(transport=transport, **kw))
    monkeypatch.setattr(get_settings(), "groq_api_key", "a-key")
    return it


@pytest.fixture
async def say(http, eval_token):
    """Sends a recording as the page does."""
    token = await eval_token()

    async def send(recording=SOUND, language="en", headers=WEBM) -> httpx2.Response:
        return await http.post(
            f"/api/chat/speech?language={language}",
            content=recording,
            headers={"Authorization": f"Bearer {token}", **headers},
        )

    return send


def field(request: httpx2.Request, name: str) -> str:
    form = request.content.decode("utf-8", "replace")
    return form.split(f'name="{name}"')[1].split("\r\n\r\n")[1].split("\r\n--")[0]


async def test_a_recording_becomes_words(say, whisper):
    reply = await say()
    assert reply.json() == {"text": "Two masala dosas, please.", "is_sure": True}
    (request,) = whisper.requests
    assert str(request.url) == "https://api.groq.com/openai/v1/audio/transcriptions"
    assert request.headers["authorization"] == "Bearer a-key"
    assert field(request, "model") == "whisper-large-v3"
    assert field(request, "language") == "en"
    assert field(request, "file") == SOUND.decode("utf-8", "replace")
    assert 'filename="speech.webm"' in request.content.decode("utf-8", "replace")
    assert "masala dosa" in field(request, "prompt")


async def test_in_hindi(say, whisper):
    whisper.replies = [heard((" एक मसाला डोसा", -0.3, 0.1))]
    assert (await say(language="hi")).json()["text"] == "एक मसाला डोसा"
    assert field(whisper.requests[0], "language") == "hi"
    assert "मसाला डोसा" in field(whisper.requests[0], "prompt")


async def test_a_noise_is_no_yes(say, whisper):
    """Whisper makes words out of a noise, and a "yes" would place an order."""
    whisper.replies = [
        heard((" Yes.", -0.4, 0.7)),
        heard((" Yes.", -0.9, 0.3)),
        heard((" Yes.", -0.2, 0.05)),
        heard((" A biryani", -0.2, 0.0), (" and a dosa", -1.1, 0.0), (" Thank you.", -0.3, 0.9)),
        heard(),
    ]
    assert (await say()).json() == {"text": "", "is_sure": True}
    assert (await say()).json() == {"text": "Yes.", "is_sure": False}
    assert (await say()).json() == {"text": "Yes.", "is_sure": True}
    assert (await say()).json() == {"text": "A biryani and a dosa", "is_sure": False}
    assert (await say()).json() == {"text": "", "is_sure": True}


@pytest.mark.parametrize(
    "line", [" Subtitles by the Amara.org community", " Thanks for watching!", " सब्सक्राइब करें"]
)
async def test_lines_from_films_are_no_order(say, whisper, line):
    whisper.replies = [heard((line, -0.24, 0.14))]
    assert (await say()).json() == {"text": "", "is_sure": True}


async def test_the_words_given_for_the_spelling_are_no_order(say, whisper):
    whisper.replies = [
        heard((" Masala dosa, idli, vada pav, hakka noodles, gulab jamun.", -0.1, 0.1)),
        heard((" Masala dosa, idli, vada pav.", -0.1, 0.1)),
        heard((" Idli, masala dosa, vada pav, gulab jamun.", -0.1, 0.1)),
    ]
    assert (await say()).json()["text"] == ""
    assert (await say()).json()["text"] == ""
    assert (await say()).json()["text"].startswith("Idli")


@pytest.mark.parametrize(
    "trouble",
    [
        httpx2.Response(429, json={"error": {"message": "Rate limit reached"}}),
        httpx2.Response(503),
        httpx2.ReadTimeout("too slow"),
        httpx2.Response(200, text="<html>"),
        httpx2.Response(200, json=[]),
        httpx2.Response(200, json={"text": "no segments"}),
        httpx2.Response(200, json={"segments": [{"text": None}]}),
    ],
)
async def test_the_second_model_is_a_spare(say, whisper, trouble):
    whisper.replies = [trouble, heard((" Idli", -0.2, 0.0))]
    assert (await say()).json()["text"] == "Idli"
    assert field(whisper.requests[1], "model") == "whisper-large-v3-turbo"

    whisper.replies = [trouble, trouble]
    reply = await say()
    assert reply.status_code == 503
    assert reply.json()["error"] == {
        "code": "CANT_HEAR",
        "message": "I can't turn speech into words right now. Please type it.",
    }


async def test_a_broken_recording_is_silence(say, whisper):
    whisper.replies = [httpx2.Response(400, json={"error": {"message": "file is too short"}})]
    assert (await say()).json() == {"text": "", "is_sure": True}
    assert len(whisper.requests) == 1


async def test_what_is_no_recording(say, whisper):
    for headers in ({"Content-Type": "application/json"}, {"Content-Type": ""}, {}):
        reply = await say(headers=headers)
        assert reply.status_code == 415 and reply.json()["error"]["code"] == "BAD_INPUT"
    assert (await say(language="fr")).status_code == 422
    assert not whisper.requests


async def test_a_long_recording_fits_and_a_huge_one_does_not(say, whisper, http):
    assert (await say(b"x" * ears.MOST_BYTES)).status_code == 200
    reply = await say(b"x" * (ears.MOST_BYTES + 1))
    assert reply.status_code == 413 and len(whisper.requests) == 1
    # Everywhere else the limit is as it was.
    assert (await http.post("/api/auth/login", content=b"x" * 70_000)).status_code == 413


async def test_who_may_use_it(say, whisper, http, monkeypatch):
    assert (await http.post("/api/chat/speech", content=SOUND, headers=WEBM)).status_code == 401
    whisper.replies = [heard((" Idli", -0.2, 0.0))] * 20
    codes = [(await say()).status_code for _ in range(12)]
    assert codes.count(429) >= 2 and 200 in codes and codes[-1] == 429

    assert (await http.get("/api/meta")).json()["can_hear"] is True
    monkeypatch.setattr(get_settings(), "groq_api_key", "")
    assert (await http.get("/api/meta")).json()["can_hear"] is False


async def test_without_a_key(say, whisper, monkeypatch):
    monkeypatch.setattr(get_settings(), "groq_api_key", "")
    reply = await say()
    assert reply.status_code == 503 and reply.json()["error"]["code"] == "CANT_HEAR"
    assert not whisper.requests


async def test_the_log_never_has_the_words(say, whisper, caplog):
    whisper.replies = [heard((" My address is 12 Beach Road", -0.2, 0.0))]
    assert (await say()).status_code == 200
    assert "Heard: 0.00 that it is noise" in caplog.text and "Beach" not in caplog.text
