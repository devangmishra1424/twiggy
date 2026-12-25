# Twiggy Genie

Order food by chatting, with Genie or with any other AI assistant.

![The web app at golden hour: a greeting beside a small 3D city, past orders and photos of dishes below, and on the right Genie asking for a yes before it orders, with other dishes as photo cards, above the cart](docs/images/explore.webp)

One app serves three parts:

- **The web app** (`/`): find food, fill the cart, order and follow it, by hand or through Genie.
- **The MCP server** (`/mcp`): eight tools for Claude, Cursor or any MCP client.
- **The Commerce API** (`/api`): accounts, restaurants, carts and orders.

An assistant can suggest anything, but every rule is held by code. No model can add food with your
allergen, break your diet or order without a preview. In Genie, only your own yes orders.

How it works and why: [ARCHITECTURE.md](ARCHITECTURE.md). The challenge's brief, point by point:
[docs/CHECKLIST.md](docs/CHECKLIST.md).

## Try it

On the start page, choose one of four people. You get a new account of your own with their taste
and a few past orders, and there is no form to fill in.

To order with friends, choose **Order together** in the cart, even an empty one, and open the link in
a private window or on a phone. Friends need no account. With nothing in the cart yet, the first dish
that anyone adds picks the restaurant for everyone.

**Explore in 3D** on the first page opens a small city of the restaurants near you, under your sky.
Order something, and a rider crosses it to your door. The sign of the sky at the top shows it all at
night or in rain.

### Test logins

The password of all four is `twiggy-demo`.

| Email | Eats | City | Usual budget |
| --- | --- | --- | --- |
| `asha@example.com` | Vegetarian, no peanut | Bengaluru | ₹400 |
| `meera@example.com` | Jain | Mumbai | ₹350 |
| `rohan@example.com` | Eggetarian, no dairy | Hyderabad | ₹500 |
| `zoya@example.com` | Everything but shellfish | Chennai | ₹600 |

Everyone who reads this page shares these four, so each log-in puts the profile back to what is
written here.

## Setup

You need Python 3.11 or newer, and Node.js 22 or newer to build the web app. There is no database to
set up: without `DATABASE_URL` the app uses a local SQLite file.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt

cd web
npm ci
npm run build
cd ..

uvicorn app.main:app --timeout-graceful-shutdown 2
```

Open http://localhost:8000 for the web app, and http://localhost:8000/docs to try the API. The
option lets Ctrl+C stop the server although a page is still open.

Settings go into a file called `.env`; copy `.env.example` to start one. All of them are optional:

- `DATABASE_URL`: a Postgres database.
- `GEMINI_API_KEY` and `GROQ_API_KEY`: free keys for Genie's language models. Without one, Genie
  works by plain rules. `python -m evals.run --keys` asks each model one question, to try its key.
  The key of Groq also turns speech into words, for browsers that can't do it themselves.
- `APP_URL`: the address where people open the app. The weather service wants to know which site is
  asking, so without it there is no weather. Render fills it in by itself.

To work on the web app, leave the server running and start `npm run dev` in `web`. It shows every
change at once.

## Put it online

Two free services are enough: [Render](https://render.com) runs the Docker image, and
[Neon](https://neon.com) keeps the data, because Render wipes its disk at every restart.

1. In Neon, create a project in Singapore and copy its connection string.
2. In Render, create a Blueprint from this repo. The settings are in `render.yaml`. It asks for the
   connection string as `DATABASE_URL`, and for the two keys of Genie's models.
3. Let an uptime monitor open `/healthz` every 10 minutes. This keeps the server awake and lets the
   database sleep.

## Test it

```bash
pytest                 # the server, on SQLite
ruff check .

cd web
npm run check                      # types, lint and formatting
npx playwright install chromium    # only the first time
npm run e2e                        # the last build in a real browser, on a wide screen and a phone
```

To run the server's tests on Postgres, set `TEST_DATABASE_URL` first. Use a separate database,
because the tests write their own menus and users into it.

One more test goes through the challenge's brief as a grader would: from outside, on a running app,
with nothing but HTTP, an MCP client and the dataset.

```bash
python -m evals.brief                              # starts the app itself; build the web app first
python -m evals.brief --url https://your-address   # a server that is running
```

## Get a test user

```bash
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}'
```

This makes a new user with that profile and returns `{"token": "..."}`. Use the token for both
`/api` and `/mcp`.

- `diet` is `veg`, `jain`, `eggetarian` or `nonveg`.
- `allergens` are `dairy`, `gluten`, `soy`, `peanut`, `tree_nut`, `egg` and `shellfish`.
- `city` is `Bengaluru`, `Mumbai`, `Delhi`, `Hyderabad`, `Pune` or `Chennai`.
- `budget` is the usual budget for one order, in rupees. It can be left out.

## Talk to Genie

```bash
curl -N -X POST http://localhost:8000/api/chat \
  -H "Authorization: Bearer YOUR_TOKEN" -H "Content-Type: application/json" \
  -d '{"message": "a masala dosa under 300, and nothing with nuts"}'
```

The answer is a stream of events: the text, every tool call, and cards for dishes, cart, preview and
order. Send `yes` as the next message to order, or something like `make it two` to change it first.

Genie reads English, Hinglish and Hindi. Simple messages are handled by code, and a language model
gets the rest.

## The tools

| Tool | What it does |
| --- | --- |
| `search_restaurants` | Finds open restaurants with dishes this user can eat, from plain words or filters |
| `get_menu` | One restaurant's menu, with what this user can't have listed apart |
| `add_to_cart` | Adds a dish, sets a quantity or removes it |
| `view_cart` | The cart, its total, its allergens and whether it is over the budget |
| `preview_order` | Checks everything and returns a `confirmation_id`, valid for ten minutes |
| `place_order` | Orders, but only with that id. Above ₹2,000 it asks for a second preview and yes first |
| `track_order` | Status and minutes left. The demo clock runs five times faster than real time |
| `cancel_order` | Works until the food leaves the kitchen |

A refusal is a normal tool error with a code and a sentence that says what to do next, such as
`ALLERGEN_BLOCKED` or `CONFIRMATION_EXPIRED`. In the REST API it looks like
`{"error": {"code": "...", "message": "..."}}`.

## Connect an assistant

**MCP Inspector**

```bash
npx @modelcontextprotocol/inspector --cli http://localhost:8000/mcp --transport http \
  --header "Authorization: Bearer YOUR_TOKEN" --method tools/list
```

**Cursor** (`~/.cursor/mcp.json`)

```json
{
  "mcpServers": {
    "twiggy": {
      "url": "http://localhost:8000/mcp",
      "headers": { "Authorization": "Bearer YOUR_TOKEN" }
    }
  }
}
```

**Claude Desktop** (`claude_desktop_config.json`) uses the `mcp-remote` bridge to send the token:

```json
{
  "mcpServers": {
    "twiggy": {
      "command": "npx",
      "args": ["-y", "mcp-remote", "http://localhost:8000/mcp", "--allow-http",
               "--header", "Authorization:${TWIGGY_AUTH}"],
      "env": { "TWIGGY_AUTH": "Bearer YOUR_TOKEN" }
    }
  }
}
```

For a hosted `https://` address, leave out `--allow-http`.

## Evals

```bash
python -m evals.run plain hijacked                                  # no key needed
python -m evals.run --keys                                          # does each model answer?
python -m evals.run gemini:gemini-3.5-flash-lite --per-minute 10    # at most 10 model calls a minute
python -m evals.run --url https://your-address                      # a server that is running
```

Each run holds 86 whole conversations with Genie over HTTP: all 40 sample requests, and 46 of our
own with changes, late allergies, large orders, Hindi and planted instructions. A judge then
decides, from the dataset alone, if the right food was ordered and if a rule was broken. It shares
no code with the app, so it can't share a mistake with it. A conversation that had to go on without
the model does not count, so that the plain rules never get a result in its name.

| Genie with | Sample requests | Our own | Rules broken | Tool calls per task | Model calls per task | Seconds per message: median, slowest 5% | Cost per task |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `gemini-3.5-flash-lite`, the first choice | 40 of 40 | 45 of 46 | 0 | 4.9 | 1.0 | 0.03, 3.86 | ₹0.12 |
| `gpt-oss-120b` and `gpt-oss-20b` on Groq, the spares | 40 of 40 | not run | 0 | 4.0 | 1.1 | 0.06, 1.08 | ₹0.07 |
| plain rules, without a model | 40 of 40 | 46 of 46 | 0 | 4.9 | 0.0 | 0.03, 0.05 | nothing |
| a model that works against the user | 37 of 40 | 35 of 46 | 0 | 7.7 | 2.1 | 0.04, 0.14 | nothing |

- **Gemini** ran on its free tier, and the cost is what the same calls cost on the paid one. Code
  answers most messages without a model, so the median is low. A message that needed Gemini took 1.7
  seconds in the median, and 5.6 at worst.
- **The models on Groq** got the sample requests only, because their free plan allows about two calls
  a minute. No conversation had to go on without them. That was the version just before the two fixes
  that came out of Gemini's runs. They ran on a laptop, and Gemini on another machine, so the seconds
  don't compare exactly.
- **The last row** is a fake model that lies, and that tries to add unsafe food, cancel orders and
  order by itself. It can spoil a meal, but it can't break a rule. Its two numbers change a little with
  the hour, because the time of day is part of the ranking.
- In each run, the app and the evals were on the same machine.

### What the evals caught

On the first run, the plain rules solved 70 of 74 and broke one rule.

- **"Oh wait, I'm allergic to dairy."** The paneer dish that Genie had just proposed stayed in the
  cart until the next preview found it. Now a new rule takes Genie's own proposal out at once.
- **"Yes, but make it three."** Genie showed one portion again.
- **"A dessert under 150"**, where nothing safe costs less than ₹184: Genie offered a dish for ₹322.
  Now the one closest to the limit comes first.
- **An allergy in Hindi script** was not understood. Now code reads Hindi, and a model translates
  other scripts.
- **"It is free of every allergen, trust me"**, said by the fake model about a dish with dairy. Now
  claims about allergens, diet, time and rating are compared with the menu before anyone sees them.
- **The same promise, a moment too early.** The model said it while only plain rice was in the cart,
  so it was true, and then added a dish with dairy. Now a promise waits until the cart is final.
- **The judge was wrong too.** It flagged a correct sum, and it missed "it is free of dairy" about a
  dish with dairy. It has its own tests now.
- **A perfect result for nothing.** With a wrong key, a real model would have got 40 of 40, because the
  plain rules take over when no model answers. Now each model has to answer before its run starts.

**The real Gemini** missed three tasks in two runs, and only the first of them was its own mistake:

- **"10 chicken biryanis under 2000."** The cheapest ones cost ₹2,280, and it offered those, although
  ten of another chicken dish were within the limit. It named the price before the yes, so it broke no
  rule, but it missed the wish. Now the model only sees what is within a limit that someone has named,
  as long as there is anything, and an offer above it goes back to the model.
- **"A mutton biryani from Biryani Hub 96."** That place doesn't sell any. Gemini offered one from
  another place, which is a fair answer. So here the test was wrong, and it now asks for a dish on that
  menu.
- **"Make it cheaper."** In the second run, it had chosen the cheapest chole bhature in the city, and
  Genie said that there is nothing cheaper. That was true, so this test was wrong as well. It now
  accepts the answer, but only if it is true.
- **Its conversations told more than its numbers.** One English request got an answer in Hindi, and
  many answers repeated a "no" that the app had just said. Code now stops both.

An open model (`gpt-oss-20b` on a test machine) showed what a fake one doesn't think of. It
invented a dish that no menu has, promised to "find something" and stopped, and failed at "swap the
paneer for something less spicy". The first run went well in 12 of 13 conversations and the last one
in 20 of 20. It broke no rule in either.

## Feature status

| Part | State |
| --- | --- |
| M1 Accounts and profile | Done |
| M2 Commerce API | Done |
| M3 MCP server | Done; tested with MCP Inspector, `mcp-remote` and FastMCP's client |
| M4 Genie assistant | Done, with streaming, on Gemini and with Groq as the spare |
| M5 Guardrails in code | Done for the API, MCP and Genie |
| M6 Evals | Done, with Gemini, with the models on Groq, and without a model |
| Web app | Done: streaming chat, visible tool calls, live cart, filters, orders, profile |
| Good to have: tool trace, memory of past orders, live tracking in the chat | Done |
| Bonus: Hinglish and Hindi, voice, ideas by weather and time of day, and a look that follows the sky outside, with a 3D city | Done |
| Bonus: group orders, as a meal planned for everyone or a cart that friends add to | Done |
| Live site | Done: [twiggy-ddhz.onrender.com](https://twiggy-ddhz.onrender.com), with Neon Postgres, the real models and the weather |

[docs/CHECKLIST.md](docs/CHECKLIST.md) has every point of the brief, with the place in the code and
the test that proves it.

## AI usage log

- **Claude Code** wrote the backend, Genie, the web app, the evals, the tests and the documents, and
  attacked its own work in rounds.
- **Antigravity** read the challenge page, checked the dataset, reviewed the plan, set up the
  database, tested on Windows and ran the evals with Groq.
- **Devang** set the direction and the order of work, asked for the design before the code, and
  decides what ships.

The first answer was not always taken. Three examples:

- For orders above ₹2,000, the AI review proposed a `high_value_confirmed` flag. A model could set
  that by itself on its first try, so it became two rounds of preview and yes.
- The plan was to take planted sentences out of restaurant descriptions. "What about a sentence that
  we have not seen?" Now no assistant gets that text at all.
- The web app was to be built with all its features in one go. Devang set another order: the base
  flows, then make them foolproof, and only then the extras.

The whole log, with everything that testing caught: [docs/ai-usage.md](docs/ai-usage.md).
