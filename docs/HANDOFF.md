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

## State on 23 December

**Done:** M1 to M6 on the server (accounts, API, MCP, Genie with streaming, the guardrails, the
evals) and the web app with every base flow. 1,503 server tests pass on SQLite, Postgres and Windows,
and 58 browser tests pass on a wide screen and on a phone. In the evals, the plain rules solve all 76
conversations, and a model that works against the user breaks no rule.

**Not done:** a run with Gemini and Groq, the first deploy, the extras. The plan is in
[PLAN.md](PLAN.md).

## Next for Antigravity

1. Merge this branch into `main` with a merge commit, once Devang agrees.
2. Create a Neon project in Singapore. In Render, create a Blueprint from this repo (`render.yaml`).
   Set `DATABASE_URL`, `GEMINI_API_KEY` and `GROQ_API_KEY` there. Check that no other free service
   shares the 750 monthly hours.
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
6. On the live address, connect MCP Inspector and one of Cursor or Claude Desktop with the settings
   in the README. Place one order, and note anything that differs from local. Also send one chat
   message with the README's `curl -N`: the answer has to arrive bit by bit, not all at once.
7. Open the site on a real phone, best an iPhone too, because Safari is not tested yet. Order
   something with Genie and follow it.

## Next for Claude

1. Fix what the runs with real models show.
2. The extras in [PLAN.md](PLAN.md).

## Good to know

- The web app needs Node 22 or newer. After each pull, run `npm ci && npm run build` in `web`. The
  Python server then sends out the new files. Docker and Render do this by themselves.
- To change a menu, edit `data/` and restart. The server keeps menus in memory.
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
