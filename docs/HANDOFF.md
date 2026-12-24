# Handoff

Shared notes for the people and agents working on this repo. Update this file when you hand over.

## How we work

- Claude pushes to `claude/great-gauss-jwr4dn`.
- Antigravity checks that branch on the real setup, merges it into `main` **without squashing**, and
  deploys `main`.
- Nothing goes to `main` before Devang agrees.
- Keys and connection strings never go in git, in chat or in this file.
- Whoever did the work is named in the commit. Commits made with Claude carry a `Co-Authored-By`
  line.

## State on 24 December

**Done:** M1 to M6 on the server, the web app, and all six extras of [FEATURES.md](FEATURES.md): order
again and change an order, the window of a dish, the budget line, voice, meals for several people,
the weather, and a cart that friends add to. About 2,500 server tests pass on SQLite, Postgres and
Windows, and 124 browser tests pass on a wide screen and on a phone. In the evals, the plain rules
solve all 86 conversations, and a model that works against the user breaks no rule. `python -m
evals.brief` goes through 29 points of the challenge's brief on the running app, and all of them hold.

**Online for a first look:** https://twiggy-ddhz.onrender.com, the Render service `twiggy`. It runs this
branch with a throwaway SQLite file, so every push to this branch and every restart empties it. A
commit with `[skip deploy]` in its message changes nothing there. `python -m evals.brief --url` found
all 27 points in order. Only the weather is missing.

**Not done:** a run with Gemini and Groq, a lasting database for the live site, and everything that
needs a real phone. The plan is in [PLAN.md](PLAN.md).

## Next for Antigravity

[CHECKLIST.md](CHECKLIST.md) is compared with the full text of the challenge's page. What is left is
setup. Devang signs in and pastes the three secret values, so none of them gets into git or a chat.

1. **Database.** In Neon, create a project in Singapore, and copy its connection string: the part that
   starts with `postgresql://`.
2. **Keys.** Create a free key for Gemini and one for Groq. Write down the real free limits that both
   consoles show (requests a minute, requests a day, tokens), because other websites disagree.
3. **Render.** In the service `twiggy`, under Environment, replace `DATABASE_URL` and add
   `GEMINI_API_KEY` and `GROQ_API_KEY`. Choose "Save, rebuild, and deploy". Don't create a Blueprint,
   because that would be a second service with another address. All free services of an account share
   750 hours a month, so check that no other one is busy.
4. **Check.** `/healthz` shows `{"status":"ok"}`, Render's log names Genie's models, and an order with
   Genie works. After that, Claude runs `python -m evals.brief --url` on the live address.
5. **Uptime monitor** on `/healthz`, every 10 minutes. Free Render services fall asleep without visitors.
6. **Local `.env`.** Put the two keys there as well, and leave `DATABASE_URL` empty. If the local
   `twiggy.db` comes from an older version of this branch, delete it. The server makes a new one.
7. **Merge.** `main` has this branch up to `ef4dac9`. Merge the commits after it the same way, with a
   merge commit.
8. **Evals with the real models,** one at a time. Start with the 40 sample requests, because a full run
   may need more than a day's quota. `--per-minute` is the number of model calls that the plan allows in
   a minute:

   ```bash
   python -m evals.run gemini:gemini-3.5-flash-lite --sample --per-minute 10
   python -m evals.run groq:openai/gpt-oss-120b --sample --per-minute 10
   ```

   Commit the new files in `evals/results/`, even if the numbers are bad. They hold every
   conversation, so that is where the next fixes come from.
9. **A real assistant.** Connect MCP Inspector, Cursor or Claude Desktop to the live address with the
   settings in the README. Place one order, and note anything that differs from local.

The service on Render follows this branch, so that a fix can be tried at once. After the last merge,
change its branch to `main` under Settings.

## Next for Claude

1. Weather and voice. Devang wants both to work on the live site, and we talk about them first. The
   weather needs a look at Render's log ("No weather: ..."), and the voice a try on a real phone,
   Android and iPhone.
2. Fix what the runs with real models show.
3. Practise the walkthrough with Devang.

## Good to know

- The web app needs Node 22 or newer. After each pull, run `npm ci && npm run build` in `web`. The
  Python server then sends out the new files. Docker and Render do this by themselves.
- To change a menu, edit `data/` and restart. The server keeps menus in memory.
- A shared cart tells its open pages about changes from the memory of the one server process. Don't
  start a second one (`--workers 2`), or those pages will be late.
- Any Postgres works as the database. We take Neon, because it wakes up by itself. Supabase pauses a
  free project after a quiet week, and our `/healthz` doesn't touch the database.
- There are no migrations. New tables appear by themselves, but a changed column needs a manual step
  or an empty database.
- `GENIE_MODELS` changes the order of the models without a new version. An empty value means plain
  rules only.
- If a model's quota runs out, Genie takes the next one, then plain rules. "Model calls per task" in
  the eval table shows if that happened.
- Limits by address: 300 test tokens, 60 chat messages (`CHAT_MESSAGES_PER_MINUTE`) and 20 log-ins a
  minute.
- The five design points that were open before the build are settled in
  [ARCHITECTURE.md](../ARCHITECTURE.md).
