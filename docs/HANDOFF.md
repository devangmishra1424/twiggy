# Handoff

Shared notes for the people and agents working on this repo. Update this file when you hand over.

## How we work

- Claude pushes to `claude/great-gauss-jwr4dn`, the branch that Render deploys.
- That branch reaches `main` by a merge commit, **never squashed**.
- One AI changes the code at a time, so two never edit the same file.
- Nothing goes to `main` before Devang agrees.
- Keys and connection strings never go in git, in chat or in this file.
- Whoever did the work is named in the commit. Commits made with Claude carry a `Co-Authored-By`
  line.

## State on 26 December

**Done:** M1 to M6 on the server, the web app, and all six extras of [FEATURES.md](FEATURES.md): order
again and change an order, the window of a dish, the budget line, voice, meals for several people,
the weather, and a cart that friends add to. The web app was rebuilt around photos of the food, with
Genie at its centre. It now follows [the sky outside](FEATURES.md#the-sky-outside): sun or moon,
cloud or rain, and a dark look after sunset, with a switch for light or dark. A 3D city behind the
greeting and at `/city` shows the same sky, and an order riding to the door. One bar searches and
talks to Genie. An order together can start with an empty cart. About 2,650 server tests pass on
SQLite and Postgres, and Windows runs them in CI. 163 browser tests run on a wide screen and on a
phone. In the evals,
Gemini and the plain rules each solve all 86 conversations, and a model that works against the user
breaks no rule.
`python -m evals.brief` goes through 29 points of the challenge's brief on the running app, and all
of them hold. On 26 December a Hinglish request in the bar started to reach Genie, and the header
stopped cutting the address on a laptop.

**Online:** https://twiggy-ddhz.onrender.com, the Render service `twiggy`, since 24 December with the
Neon database and both keys. It deploys `claude/great-gauss-jwr4dn`, so every push to that branch
restarts it, and a fix can be tried at once. A commit with `[skip deploy]` in its message changes nothing
there.

**Not done:** everything that needs a real phone or Safari, the 3D city on a phone's graphics chip
among it. The plan is in [PLAN.md](PLAN.md).

## The setup, on 24 December

| Step | What happened |
| --- | --- |
| Database | Neon project in Singapore |
| Keys | All four models answer. `gemini-3.1-flash-lite` failed twice on the laptop, and answered 4 of 4 times from the build machine, so nothing has to change. It is the last spare now |
| Free limits in the consoles | Each Gemini model: 15 requests a minute, 500 a day, 250,000 tokens a minute. Each Groq model: 10 a minute, 100 a day, 8,000 tokens a minute, 200,000 a day |
| Render | The address of the database and both keys are set |
| Uptime monitor | UptimeRobot looks at `/healthz` every 10 minutes |
| Evals with Gemini | Three runs. 40 of 40 sample requests in each, then 44, 45 and, on 25 December, 46 of the other 46. No rule broken, about ₹0.12 a task at paid prices. The misses are in the [README](../README.md#evals-the-numbers) |
| Evals with Groq | `groq:openai/gpt-oss-120b,groq:openai/gpt-oss-20b` (`--sample --per-minute 2`): 40 of 40 sample requests, 0 rules broken, 4.0 tools/task, 1.1 model calls/task, 0.06s median / 1.08s slowest 5%, ₹0.07/task ([results](../evals/results/groq-openai-gpt-oss-120b-groq-openai-gpt-oss-20b.json)) |
| A real assistant | Connected `https://twiggy-ddhz.onrender.com/mcp` via Antigravity MCP settings (8 tools verified); previewed and placed `ORD-9EEC532C` (`1 x Mysore Masala Dosa (Regular)`, ₹272, Sweet Corner 85, 19 min ETA) after Devang's yes, and verified with `track_order` (`PLACED`) |

One call of Genie takes about 3,000 tokens, so a Groq model can answer two a minute and about 65 a day.

## Still open

- Claude Desktop and Cursor by hand, and voice and Safari on real phones.
- Render deploys `claude/great-gauss-jwr4dn`. To deploy `main` instead, change the branch of the
  service under Settings.

## Good to know

- The web app needs Node 22 or newer. After each pull, run `npm ci && npm run build` in `web`. The
  Python server then sends out the new files. Docker and Render do this by themselves.
- To change a menu, edit `data/` and restart. The server keeps menus in memory.
- A shared cart tells its open pages about changes from the memory of the one server process. Don't
  start a second one (`--workers 2`), or those pages will be late.
- Any Postgres works as the database. Neon is used because it wakes up by itself. Supabase pauses a
  free project after a quiet week, and `/healthz` doesn't touch the database.
- There is no migration tool. New tables appear by themselves, and the one column that changed since
  (a shared cart may not have a restaurant yet) is changed at startup by `upgrade` in `app/seed.py`.
  Another change of a column needs a few lines of its own.
- The sign of the sky at the top shows the app at another hour or in rain, until "As it is outside" is
  picked. The switch beside it turns the app light or dark, until "Auto". Both stay in that browser.
- The browser tests run with the 3D city off, but for `city.spec.ts`. `localStorage` `twiggy-city` set
  to `off` does the same in any browser.
- `GENIE_MODELS` changes the order of the models without a new version. An empty value means plain
  rules only.
- If a model's quota runs out, Genie takes the next one, then plain rules. "Model calls per task" in
  the eval table shows if that happened.
- Limits by address: 300 test tokens, 60 chat messages (`CHAT_MESSAGES_PER_MINUTE`) and 20 log-ins a
  minute.
- The five design points that were open before the build are settled in
  [ARCHITECTURE.md](../ARCHITECTURE.md).
