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

[CHECKLIST.md](CHECKLIST.md) is compared with the full text of the challenge's page now. Devang decides
when the rest starts:

1. `main` has this branch up to `f9e4ffe`. Merge the commits after it the same way, with a merge
   commit. If your local `twiggy.db` comes from an older version of this branch, delete it. The server
   makes a new one.
2. Create a Neon project in Singapore. In the Render service `twiggy`, set `DATABASE_URL`,
   `GEMINI_API_KEY` and `GROQ_API_KEY` under Environment, and the branch to `main` under Settings. Don't
   create a Blueprint, because that would be a second service with another address. All free services
   of an account share 750 hours a month, so check that no other one is busy.
3. Add an uptime monitor on `/healthz`, every 10 minutes.
4. Put the same two keys into the local `.env`. Write down the real free limits that both consoles
   show (requests a minute, requests a day, tokens), because other websites disagree.
5. Run the evals with real models, one at a time. Start with the 40 sample requests, because a full
   run may need more than a day's quota. `--per-minute` is the number of model calls that the plan
   allows in a minute:

   ```bash
   python -m evals.run gemini:gemini-3.5-flash-lite --sample --per-minute 10
   python -m evals.run groq:openai/gpt-oss-120b --sample --per-minute 10
   ```

   Commit the new files in `evals/results/`, even if the numbers are bad. They hold every
   conversation, so that is where the next fixes come from.
6. Run `python -m evals.brief --url https://the-address`. Every point has to say "ok". It makes about
   50 test users and a few orders.
7. On the live address, connect MCP Inspector and one of Cursor or Claude Desktop with the settings
   in the README. Place one order, and note anything that differs from local. Also send one chat
   message with the README's `curl -N`: the answer has to arrive bit by bit, not all at once.
8. Open the site on a real phone, best an iPhone too, because Safari is not tested yet. Order
   something with Genie and follow it. Speak to Genie with the microphone, and let it read its answer
   aloud.
9. Share a cart, and open the link on a second phone. Both should see each other's changes at once.
10. Check the weather source, which gave the first version on Render no answer. The reply should have
    all three values under `current`. After the next deploy, look for "No weather" in Render's log. When
    it works, the line under the search box names the weather.

    ```bash
    curl "https://api.open-meteo.com/v1/forecast?latitude=12.97&longitude=77.59&current=temperature_2m,apparent_temperature,weather_code"
    ```

## Next for Claude

1. Fix what the runs with real models and the live site show.
2. Practise the walkthrough with Devang.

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
