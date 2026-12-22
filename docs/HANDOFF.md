# Handoff

Shared notes for the people and agents working on this repo. Update this file when you hand over.

## How we work

- Claude pushes to `claude/great-gauss-jwr4dn`.
- Antigravity checks that branch on the real setup, merges it into `main` **without squashing**, and
  deploys `main`.
- Keys and connection strings never go in git, in chat or in this file.

## State on 22 December

Done: database, rules, REST API, eval token, MCP server, Docker image, CI. The tests pass on SQLite
and on Postgres, including a pooled connection with SSL like Neon's.

Not done: Genie, web app, evals, deploy. The loader has not seen the real dataset yet.

## Next for Antigravity

1. Push `main` with `.gitignore` and `data/`. The loader expects `data/restaurants.json` and
   `data/dishes.json`.
2. Create a Neon project in Singapore and copy its connection string.
3. In Render, create a Blueprint from this repo (`render.yaml`) and set `DATABASE_URL`. Check that no
   other free service shares the workspace's 750 monthly hours.
4. Add an uptime monitor on `/healthz`, every 10 minutes.
5. On the live address, connect MCP Inspector and one of Cursor or Claude Desktop. The README has the
   settings. Note anything that differs from local.
6. Get two free model keys (Groq and Gemini) into the local `.env` for Genie on 24 December.

## Next for Claude

1. Check the loader, the description filter and the diet rules against the real dataset.
2. Genie: the assistant loop and streaming.
