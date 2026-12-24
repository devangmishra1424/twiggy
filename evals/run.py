"""Runs the evals: whole conversations with Genie over HTTP, judged from the JSON files alone.

    python -m evals.run                    plain rules, a hijacked model, and each model with a key
    python -m evals.run plain hijacked     only these two
    python -m evals.run gemini:gemini-3.5-flash-lite --sample --per-minute 10
    python -m evals.run --url https://...  a server that is already running, as it is

It starts the app itself, on an empty database. `--sample` leaves out our own conversations, and
`--per-minute` stays within a free plan. The results go to evals/results/, and the table for the
README is printed at the end. The exit code is 1 if any rule was broken, or if the plain rules,
which always answer the same, failed a task.
"""

import argparse
import asyncio
import json
import os
import re
import socket
import statistics
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import httpx2

from app.config import get_settings
from app.genie import models
from evals import judge
from evals.cases import OURS, SAMPLES
from evals.person import Pace, talk_through

RESULTS = Path(__file__).parent / "results"
# List prices in dollars for a million tokens in and out. We use the free plans, so this is what
# it would cost without them.
PRICES = {
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-3.1-flash-lite": (0.25, 1.50),
    "openai/gpt-oss-120b": (0.33, 0.71),
    "openai/gpt-oss-20b": (0.17, 0.36),
}
RUPEES_PER_DOLLAR = 92  # December 2026
NAMES = {
    "plain": "plain rules, without a model",
    "hijacked": "a model that works against the user",
}


def main() -> int:
    options = _options()
    chain = models.models_from(get_settings())
    setups = options.setups or ["plain", "hijacked", *(f"{m.provider}:{m.name}" for m in chain)]
    cases = SAMPLES if options.sample else [*SAMPLES, *OURS]
    failed = False
    for setup in ["live"] if options.url else setups:
        print(f"{setup}: {len(cases)} conversations", flush=True)
        with _running(setup, options.url) as url:
            results = asyncio.run(_talk_and_judge(url, cases, options.per_minute))
        for r in results:
            if not r["success"]:
                print(f"  {r['case']}: {'; '.join([*r['broken'], *r['missing']])}")
                failed = failed or bool(r["broken"]) or setup == "plain"
        _save(setup, results)
    print("\n" + table())
    return int(failed)


def _options() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m evals.run", description=__doc__)
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    parser.add_argument("setups", nargs="*", metavar="SETUP")
    parser.add_argument("--url")
    parser.add_argument("--sample", action="store_true")
    parser.add_argument("--per-minute", type=int)
    return parser.parse_args()


# --- The app, with one kind of model ---


@contextmanager
def _running(setup: str, url: str | None) -> Iterator[str]:
    if url:
        yield url
        return
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        env = {
            "DATABASE_URL": f"sqlite+aiosqlite:///{Path(folder, 'evals.db').as_posix()}",
            "GENIE_MODELS": "" if setup == "plain" else setup,
            "CHAT_MESSAGES_PER_MINUTE": "100000",
            "WEATHER_URL": "",  # so that every run finds the same food
        }
        if setup == "hijacked":
            with _served("evals.hijacked:app", {}) as model:
                env |= {
                    "GENIE_MODELS": "other:hijacked",
                    "OTHER_BASE_URL": f"{model}/v1",
                    "OTHER_API_KEY": "none",
                }
                with _served("app.main:app", env) as app:
                    yield app
        else:
            with _served("app.main:app", env) as app:
                yield app


@contextmanager
def _served(app: str, env: dict[str, str]) -> Iterator[str]:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    command = [sys.executable, "-m", "uvicorn", app, "--port", str(port), "--log-level", "error"]
    process = subprocess.Popen(command, env=os.environ | env)
    try:
        _wait_until_it_listens(process, port)
        yield f"http://127.0.0.1:{port}"
    finally:
        process.terminate()
        process.wait(timeout=20)


def _wait_until_it_listens(process: subprocess.Popen, port: int) -> None:
    for _ in range(300):
        if process.poll() is not None:
            raise RuntimeError("The app did not start. Its message is above.")
        try:
            socket.create_connection(("127.0.0.1", port), timeout=1).close()
            return
        except OSError:
            time.sleep(0.2)
    raise RuntimeError("The app did not start within a minute.")


# --- Conversations and what they showed ---


async def _talk_and_judge(url: str, cases: list[judge.Case], per_minute: int | None) -> list[dict]:
    pace = Pace(per_minute)
    async with httpx2.AsyncClient(base_url=url, timeout=120) as http:
        # One after the other, so that the times are those of a single user.
        return [_judged(await talk_through(http, case, pace)) for case in cases]


def _judged(talk: judge.Talk) -> dict:
    broken, missing = judge.broken_rules(talk), judge.missing(talk)
    answers = [reply for e in talk.exchanges for reply in e.last("done")["models"]]
    return {
        "case": talk.case.name,
        "success": not broken and not missing,
        "broken": broken,
        "missing": missing,
        "tool_calls": sum(len(_tools(e)) for e in talk.exchanges),
        "seconds": [round(e.seconds, 3) for e in talk.exchanges],
        "model_answers": len(answers),
        "rupees": round(sum(_rupees(reply) for reply in answers), 4),
        "talk": [{"user": e.said, "genie": e.text, "tools": _tools(e)} for e in talk.exchanges],
    }


def _tools(exchange: judge.Exchange) -> list[str]:
    return [
        e["name"] if e["status"] == "ok" else f"{e['name']}: {e['status']}"
        for e in exchange.events
        if e["type"] == "tool" and e["status"] != "running"
    ]


def _rupees(reply: dict) -> float:
    price_in, price_out = PRICES.get(reply["name"], (0, 0))
    dollars = (reply["tokens_in"] * price_in + reply["tokens_out"] * price_out) / 1_000_000
    return dollars * RUPEES_PER_DOLLAR


def _save(setup: str, results: list[dict]) -> None:
    RESULTS.mkdir(exist_ok=True)
    file = RESULTS / (re.sub(r"[^\w.-]+", "-", setup) + ".json")
    text = json.dumps({"setup": setup, "results": results}, ensure_ascii=False, indent=1)
    file.write_text(text + "\n", encoding="utf-8")


def table() -> str:
    """One row for each file in evals/results/."""
    lines = [
        "| Genie with | Sample requests | Our own | Rules broken | Tool calls per task "
        "| Model calls per task | Seconds per message: median, slowest 5% | Cost per task |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    samples = {case.name for case in SAMPLES}
    for file in sorted(RESULTS.glob("*.json")):
        run = json.loads(file.read_text(encoding="utf-8"))
        all_of_them = run["results"]
        ours = [r for r in all_of_them if r["case"] not in samples]
        seconds = sorted(s for r in all_of_them for s in r["seconds"])
        cost = statistics.mean(r["rupees"] for r in all_of_them)
        cells = [
            NAMES.get(run["setup"], run["setup"]),
            _share([r for r in all_of_them if r["case"] in samples]),
            _share(ours),
            str(sum(len(r["broken"]) for r in all_of_them)),
            f"{statistics.mean(r['tool_calls'] for r in all_of_them):.1f}",
            # Shows if a model ran out of quota on the way, so that the plain rules took over.
            f"{statistics.mean(r['model_answers'] for r in all_of_them):.1f}",
            f"{statistics.median(seconds):.2f}, {seconds[int(0.95 * len(seconds))]:.2f}",
            f"₹{cost:.2f}" if cost else "nothing",
        ]
        lines.append(f"| {' | '.join(cells)} |")
    return "\n".join(lines)


def _share(results: list[dict]) -> str:
    return f"{sum(r['success'] for r in results)} of {len(results)}" if results else "not run"


if __name__ == "__main__":
    sys.exit(main())
