# Handoff

Shared notes for the people and agents working on this repo. Update this file when you hand over.

## How we work

- Claude pushes to `claude/great-gauss-jwr4dn`.
- Antigravity checks that branch on the real setup, merges it into `main` **without squashing**, and
  deploys `main`.
- Nothing goes to `main` before Devang agrees.
- Keys and connection strings never go in git, in chat or in this file.

## State on 23 December

**Done:** M1, M2, M3 and the code side of M5, checked against the real dataset. 304 tests pass on
SQLite and on Postgres, and the Docker image builds and runs with the free host's limits.

**Not done:** Genie, the web app, evals, the first deploy. The plan is in [PLAN.md](PLAN.md).

## The five design points

1. **Injections we have not seen.** We don't filter wording any more. A restaurant's own text never
   leaves the server, no tool takes an address, and an order needs a confirmation id.
2. **Over budget or above ₹2,000.** Over the usual budget: the cart and the preview say by how much,
   and one yes is enough. Above ₹2,000: two rounds of preview and yes. A limit named in the request
   (`max_total`) is firm. Reason: the only sample request with a budget has ₹400, orders ten portions
   and expects a second question, not a refusal.
3. **Dataset traps.** Spice 0 to 5, all four diets, egg as a dish type and as an allergen, dishes that
   share a name (ids everywhere), `is_open` over `open_hours`, an address with only a city (counts as
   the city centre), and "Spice House 7" (it says the place doesn't exist and names similar ones).
4. **Tools for real clients and raw callers.** `add_to_cart` has `mode` (`add` or `set`; 0 removes).
   Cancelling works until the food leaves the kitchen. Common wrong argument names are accepted, and
   everything ignored is reported.
5. **Web app and extras.** See [PLAN.md](PLAN.md).

## Next for Antigravity

1. Check out the branch, install with the README, and run `pytest`. Say if anything differs on
   Windows.
2. After Devang agrees, merge into `main` with a merge commit.
3. Create a Neon project in Singapore. In Render, create a Blueprint from this repo (`render.yaml`)
   and set `DATABASE_URL`. Check that no other free service shares the 750 monthly hours.
4. Add an uptime monitor on `/healthz`, every 10 minutes.
5. On the live address, connect MCP Inspector and one of Cursor or Claude Desktop with the settings in
   the README. Place one order, and note anything that differs from local.
6. Put a Gemini key and a Groq key into the local `.env`. Note the real free limits that both consoles
   show, because the numbers on other websites disagree.

## Next for Claude

1. Genie's loop and streaming.
2. Research and a full feature and flow plan for the web app, when Devang asks for it.
3. The web app.

## Good to know

- To change a menu, edit `data/` and restart. The server keeps menus in memory.
- There are no migrations. New tables appear by themselves, but a changed column needs a manual step
  or an empty database.
- Compression and live events: checked, no change needed. Our Starlette version never compresses
  `text/event-stream`, and a test holds that.
- `/api/eval/token` allows 300 calls a minute from one address.
