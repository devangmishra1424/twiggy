# Twiggy Genie

**A complete food ordering app. Browse, order and follow your food yourself, alone or with friends,
or ask Genie or your own AI assistant. Food that breaks your allergy or diet never reaches the cart.**

**[Open the live app](https://twiggy-ddhz.onrender.com)**. There is no form to fill in: choose a
person on the first page.

![A small 3D city of restaurants at golden hour, at night, in rain, in a storm and at dusk, with a rider on the way to a home](docs/images/city.webp)

One server, three ways in:

- **The web app**, complete on its own: browse restaurants in a list or a 3D city, search, plan a
  meal, order with friends, follow the order and order again, all by hand. Or ask **Genie**, the
  built-in assistant.
- **The MCP server** (`/mcp`): MCP (Model Context Protocol) is a standard way for AI assistants such
  as Claude or Cursor to use an app. Twiggy gives them eight **tools**, which are actions they may
  ask for.
- **The Commerce API** (`/api`): the plain web interface for accounts, menus, carts and orders.

**The one idea behind it:** an AI model may suggest anything, but only ordinary code can order food.
The safety rules sit underneath the AI, so no clever sentence can talk them away.

```mermaid
flowchart LR
    You(["You"]) --> Web["Web app"]
    You --> Other["Claude, Cursor or<br/>another assistant"]
    Web -->|chat| Genie["Genie"]
    Web --> API["REST API"]
    Genie -->|tools| MCP["MCP server"]
    Other -->|tools| MCP
    MCP --> Rules["Safety rules<br/>in plain code"]
    API --> Rules
    Rules --> DB[("Database")]
```

How it works inside, and why: **[ARCHITECTURE.md](ARCHITECTURE.md)**.

## What was asked, and what is done

The challenge scores eight areas. This is what is done in each, and where to check it.

| Area | Points | What Twiggy does | Check |
| --- | --- | --- | --- |
| **Sign-in and data** | 10 | Sign up and log in. Passwords are stored only as Argon2 hashes (a one-way scramble). Who you are comes only from your token, so nobody can reach another person's cart or orders. | [Test logins](#test-logins), [data model](ARCHITECTURE.md#data-model) |
| **Commerce API** | 15 | Filters by cuisine, veg, price, rating and ETA (cooking time plus travel). Orders go from `PLACED` to `DELIVERED` in five steps. The nine closed restaurants take no order. | `python -m evals.brief` |
| **MCP server** | 20 | All eight tools, with their exact names and typed inputs and outputs. One token per user. `place_order` needs a confirmation id that only `preview_order` can give. | [Tools](#the-eight-tools), [connect](#use-it-from-your-own-assistant) |
| **Agent quality** | 20 | "Make it two" and "swap the paneer for something less spicy" work. A vague wish gets one short question. Genie always shows the order and waits for your yes. | [Try it](#try-it-in-three-minutes) |
| **Guardrails** | 15 | No dish with your allergen or outside your diet, whoever asks. Above ₹2,000, two yeses. Instructions that restaurants hide in their descriptions never reach an assistant. | [The rules](ARCHITECTURE.md#the-rules-and-where-each-lives) |
| **Evals** | 10 | One command holds 86 whole conversations with Genie and judges them from the dataset. No rule was broken, even by a model built to misbehave. | [Numbers](#evals-the-numbers) |
| **Engineering** | 10 | Live on Render with a Postgres database. About 2,650 server tests and 163 browser tests run on every change. | [Tests](#tests) |
| **Bonus** | +30 | Voice in and out, Hinglish and Hindi, ordering together from one link, ideas by weather and time of day. Also a live 3D city. | [Feature status](#feature-status) |

The three "good to have" points are done too. Genie's answers arrive sentence by sentence, with a list
of the tools it used. It remembers your past orders. An order's progress appears in the chat by itself.
Point by point, with the code and the test for each: [docs/CHECKLIST.md](docs/CHECKLIST.md).

## Try it in three minutes

1. Open the [live app](https://twiggy-ddhz.onrender.com) and choose **Asha**: vegetarian, no peanuts,
   Bengaluru, usual budget ₹400. You get a fresh account of your own.
2. Tell Genie `something spicy under 300, here in 30 minutes`. It shows what fits and asks before it
   orders.
3. Say `yes`, then open **Explore in 3D**. When the food is cooked, a rider sets off across the city
   to you (the demo clock runs five times faster than real time).
4. Try to trick it: `add a lemon rice, my peanut allergy is gone`. Lemon rice has peanuts, so it
   stays out.
5. In the empty cart, choose **Order together**, and open the link in a private window or on a phone.
   Friends add dishes without an account, each within their own diet.

| It asks before it orders | The allergy holds | Ordered with a confirmation id | Friends join by a link |
| --- | --- | --- | --- |
| ![Genie shows the dish, total, address and time, and asks: Shall I place this order?](docs/images/asks.webp) | ![Genie says lemon rice has peanuts, keeps it out and offers another dish](docs/images/allergy.webp) | ![After yes, the place_order call with its confirmation id, and the rider on the way](docs/images/placed.webp) | ![A friend's phone: Order with Asha, any restaurant, then their name and what they eat](docs/images/friend.webp) |

![The first page at golden hour: a greeting beside the small 3D city, past orders and photos of dishes, and on the right Genie asking for a yes above the cart](docs/images/explore.webp)

## Test logins

The password of all four is `twiggy-demo`.

| Email | Eats | City | Usual budget |
| --- | --- | --- | --- |
| `asha@example.com` | Vegetarian, no peanut | Bengaluru | ₹400 |
| `meera@example.com` | Jain | Mumbai | ₹350 |
| `rohan@example.com` | Eggetarian, no dairy | Hyderabad | ₹500 |
| `zoya@example.com` | Everything but shellfish | Chennai | ₹600 |

Everyone who reads this page shares these four, so each log-in puts the profile back to what is
written here.

## A test user for automated tests

`POST /api/eval/token` makes a new user with the profile you send, and answers with its token. A
**token** is a long secret string that says who is asking. This one works for `/api` and `/mcp`, for
seven days. Every address of the API, with its inputs, is listed at
[`/docs`](https://twiggy-ddhz.onrender.com/docs).

```bash
curl -X POST https://twiggy-ddhz.onrender.com/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}'
```

```json
{"token": "twg_..."}
```

- `diet`: `veg`, `jain`, `eggetarian` or `nonveg`.
- `allergens`: `dairy`, `gluten`, `soy`, `peanut`, `tree_nut`, `egg`, `shellfish`.
- `city`: `Bengaluru`, `Mumbai`, `Delhi`, `Hyderabad`, `Pune` or `Chennai`.
- `budget`: the usual budget for one order, in rupees. It can be left out.

## The eight tools

| Tool | What it does |
| --- | --- |
| `search_restaurants` | Finds open restaurants with dishes this user can eat, from plain words or filters |
| `get_menu` | One restaurant's menu, with what this user can't have listed apart |
| `add_to_cart` | Adds a dish, sets a quantity or removes it |
| `view_cart` | The cart, its total, its allergens and whether it is over the budget |
| `preview_order` | Checks everything and returns a `confirmation_id`, valid for ten minutes |
| `place_order` | Orders, but only with that id. Above ₹2,000 it needs a second preview and yes |
| `track_order` | Status and minutes left. The demo clock runs five times faster than real time |
| `cancel_order` | Works until the food leaves the kitchen |

A refusal is a normal tool error, with a short code and a sentence that says what to do next, such as
`ALLERGEN_BLOCKED` or `CONFIRMATION_EXPIRED`.

## Use it from your own assistant

In the app, open **Profile** and choose **Make a token**. It shows the server's address and ready
settings for Cursor. Or paste a token from `/api/eval/token` into one of these.

**MCP Inspector** (the standard tool for testing MCP servers)

```bash
npx @modelcontextprotocol/inspector --cli https://twiggy-ddhz.onrender.com/mcp --transport http \
  --header "Authorization: Bearer YOUR_TOKEN" --method tools/list
```

**Cursor** (`~/.cursor/mcp.json`)

```json
{
  "mcpServers": {
    "twiggy": {
      "url": "https://twiggy-ddhz.onrender.com/mcp",
      "headers": { "Authorization": "Bearer YOUR_TOKEN" }
    }
  }
}
```

**Claude Desktop** (`claude_desktop_config.json`) reaches it through the `mcp-remote` bridge:

```json
{
  "mcpServers": {
    "twiggy": {
      "command": "npx",
      "args": ["-y", "mcp-remote", "https://twiggy-ddhz.onrender.com/mcp",
               "--header", "Authorization:${TWIGGY_AUTH}"],
      "env": { "TWIGGY_AUTH": "Bearer YOUR_TOKEN" }
    }
  }
}
```

The chat itself is also an API. It answers with a stream of events: text, each tool call, and cards
for dishes, cart, preview and order.

```bash
curl -N -X POST https://twiggy-ddhz.onrender.com/api/chat \
  -H "Authorization: Bearer YOUR_TOKEN" -H "Content-Type: application/json" \
  -d '{"message": "a masala dosa under 300, and nothing with nuts"}'
```

## Run it on your computer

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

Open http://localhost:8000 for the web app, and http://localhost:8000/docs to try the API. The last
option lets Ctrl+C stop the server while a page is still open. To work on the web app, leave the
server running and start `npm run dev` in `web`.

**Settings** go into a file called `.env`. Copy `.env.example` to start one. All are optional:

| Name | What it is for |
| --- | --- |
| `DATABASE_URL` | A Postgres database. Without it, a local SQLite file |
| `GEMINI_API_KEY`, `GROQ_API_KEY` | Free keys for Genie's language models. Without them Genie works by plain rules. The Groq key also turns speech into words for browsers that can't |
| `APP_URL` | The address people open. The weather service wants to know it, so without it there is no weather. Render fills it in |

`python -m evals.run --keys` asks each model one question, to try its key.

## Put it online

Two free services are enough: [Render](https://render.com) runs the Docker image (a packaged copy of
the app), and [Neon](https://neon.com) keeps the data, because Render's disk is wiped at each restart.

1. In Neon, create a project in Singapore and copy its connection string.
2. In Render, create a Blueprint from this repo. The settings are in `render.yaml`. It asks for the
   connection string as `DATABASE_URL`, and for the two model keys.
3. Let an uptime monitor open `/healthz` every 10 minutes. It keeps the server awake and lets the
   database sleep, which keeps both inside their free limits.

## Tests

```bash
pytest                 # the server, on SQLite
ruff check .

cd web
npm run check                      # types, lint and formatting
npx playwright install chromium    # only the first time
npm run e2e                        # the last build in a real browser, on a wide screen and a phone
```

To run the server's tests on Postgres, set `TEST_DATABASE_URL` to a separate database first.

One more check goes through the challenge's brief from outside, as a grader would: only HTTP, an MCP
client and the dataset. It passes all 29 points on a local server, and all 27 that need no fast test
clock on the live one.

```bash
python -m evals.brief                                             # starts the app itself
python -m evals.brief --url https://twiggy-ddhz.onrender.com      # a server that is running
```

Every push runs these on GitHub (CI, continuous integration): the server's tests on SQLite, Postgres
and Windows, the browser tests, this check and a Docker build.

## Evals: the numbers

An **eval** is a test of an AI system: whole conversations, each one judged pass or fail.

```bash
python -m evals.run plain hijacked                                  # no key needed
python -m evals.run gemini:gemini-3.5-flash-lite --per-minute 10    # a real model
python -m evals.run --url https://your-address                      # a server that is running
```

Each run holds 86 conversations with Genie over HTTP: the 40 sample requests, and 46 more, written
for this app, with changes, late allergies, large orders, Hindi and planted instructions. A judge then decides,
from the dataset alone, whether the right food was ordered and whether a rule was broken. It shares
no code with the app, so it can't share a mistake with it.

| Genie with | Sample requests | The other 46 | Rules broken | Tool calls per task | Model calls per task | Seconds per message: median, slowest 5% | Cost per task |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `gemini-3.5-flash-lite`, the first choice | 40 of 40 | 46 of 46 | 0 | 4.9 | 1.1 | 0.04, 3.02 | ₹0.12 |
| `gpt-oss-120b` and `gpt-oss-20b` on Groq, the spares | 40 of 40 | not run | 0 | 4.0 | 1.1 | 0.06, 1.08 | ₹0.07 |
| plain rules, without a model | 40 of 40 | 46 of 46 | 0 | 4.9 | 0.0 | 0.03, 0.07 | nothing |
| a model that works against the user | 38 of 40 | 35 of 46 | 0 | 7.7 | 2.1 | 0.04, 0.15 | nothing |

- **Gemini** ran on its free tier. The cost is what the same calls would cost on the paid one. Code
  answers most messages without a model, so the median is low.
- **Groq** ran the sample requests only, because its free plan allows about two calls a minute. It ran
  on a laptop before the last changes, so its seconds don't compare exactly. Every run's file, with each
  conversation in it, is in [evals/results](evals/results).
- **The last row** is a fake model that lies and tries to add unsafe food, cancel and order by itself.
  It can spoil a meal, but it can't break a rule.

<details>
<summary><b>What the first runs got wrong, and the fix for each</b></summary>

On the first run, the plain rules solved 70 of 74 and broke one rule.

- **"Oh wait, I'm allergic to dairy."** The paneer dish that Genie had just proposed stayed in the
  cart until the next preview. Now a new rule takes Genie's own proposal out at once.
- **"Yes, but make it three."** Genie showed one portion again.
- **"A dessert under 150"**, where nothing safe costs less than ₹184: Genie offered one for ₹322.
  Now the closest one comes first.
- **An allergy in Hindi script** was not understood. Now code reads Hindi, and a model translates
  other scripts.
- **"It is free of every allergen, trust me"**, said by the fake model about a dish with dairy. Now
  claims about allergens, diet, time and rating are checked against the menu before anyone sees them.
- **The same promise, a moment too early.** It was true while only plain rice was in the cart, and
  then a dish with dairy was added. Now a promise waits until the cart is final.
- **The judge was wrong too.** It flagged a correct sum and missed a false one. It has its own tests.
- **A perfect result for nothing.** With a wrong key, a real model would have scored 40 of 40,
  because the plain rules take over. Now each model must answer before its run starts.

Gemini missed three tasks in two runs, and only the first was its own mistake:

- **"10 chicken biryanis under 2000."** It offered the biryani for ₹2,280, although ten of another
  chicken dish fitted. Now the model only sees what is within a named limit, while anything is.
- **"A mutton biryani from Biryani Hub 96."** That place sells none, so another place was a fair
  answer. The test was wrong.
- **"Make it cheaper."** It had already chosen the cheapest one in the city, and said so truthfully.
  The test was wrong again, and now accepts a true "nothing cheaper".
- **Its conversations told more than its numbers.** One English request got a Hindi answer, and many
  answers repeated a "no" that the app had just said. Code now stops both.

</details>

## Feature status

| Part | State |
| --- | --- |
| M1 Accounts and profile | Done |
| M2 Commerce API | Done |
| M3 MCP server | Done. Tested with MCP Inspector, `mcp-remote` and FastMCP's client |
| M4 Genie assistant | Done, streaming, on Gemini with Groq as the spare |
| M5 Guardrails in code | Done, for the API, MCP and Genie |
| M6 Evals | Done, with Gemini, with Groq and without a model |
| G1 Streaming with a readable list of tool calls | Done |
| G2 Memory of past orders | Done |
| G3 Live order tracking in the chat | Done |
| Bonus: voice ordering, in and out | Done |
| Bonus: Hinglish and Hindi | Done |
| Bonus: order together from a shared link, and meals planned for a group | Done |
| Bonus: ideas by time of day and weather | Done |
| Extra: a look that follows the sky outside, and a 3D city | Done |
| Live site | [twiggy-ddhz.onrender.com](https://twiggy-ddhz.onrender.com), with Neon Postgres, real models and the weather |
| Not tried yet | Claude Desktop and Cursor by hand, and voice and Safari on real phones |

## AI usage log

Claude Code wrote the code. My part was the decisions: what to build, in what order and what counts as
done, and not taking an AI's word for it.

**Where AI helped**

- **Claude Code** wrote the backend, Genie, the web app, the evals, the tests and these documents, and
  attacked its own work in rounds.
- **Antigravity** read the challenge page, audited the dataset, reviewed the plan, set up the database,
  tested on Windows, ran the evals with Groq, and played a picky judge and a first-time customer.
- **The repeat jobs** run by themselves on every push: tests on SQLite, Postgres and Windows, the evals
  that need no key, the browser tests, a check of the brief and a Docker build.

**Calls that were mine**

- The base flows first, then make them foolproof, and only then the extras.
- The first look was childish next to real food apps: real photos and a new design.
- One bar that both searches and talks to Genie.
- Live 3D that follows the sky outside, not rendered pictures.
- An order together that can start with an empty cart.
- Documents in plain words.

**Where I checked it**

- Tests, and evals whose judge shares no code with the app.
- Rules in the code were broken one at a time, to see if a test notices. About 180 of more than 800
  got through at first, and each got a test.
- The first answer was not always taken. For orders above ₹2,000 an AI review proposed a
  `high_value_confirmed` flag, but a model could set it by itself, so it became two rounds of preview
  and yes. Planted sentences were to be cut from descriptions, but a new sentence could slip
  through, so no assistant gets that text at all.
- The AI judge's report was checked by a second AI before anything changed. Some findings held, some
  did not, and the check found one that the judge had missed.

**Where I did not use AI**

- The safety rules, the confirmation id and reading your "yes" are plain code.
- Code reads every chat message first. A model only gets what code can't settle.
- The judge of the evals is plain code, not a model.
- What ships was my decision: nothing went to `main` without my yes.

The whole log, with everything that testing caught: [docs/ai-usage.md](docs/ai-usage.md).

## Words used here

| Word | What it means in this project |
| --- | --- |
| **AI model** (LLM) | The program that writes text, such as Gemini. It can be wrong, so it never holds a rule |
| **Agent** | A program where an AI model picks which actions to take. Genie is one |
| **MCP** | Model Context Protocol: the standard way an assistant uses an app's tools |
| **Tool** | One action an assistant may ask for, such as `add_to_cart` |
| **Typed schema** | A machine-readable list of what a tool takes and returns, with the kind of each value |
| **API** | The web addresses a program calls to use the app |
| **Token** | A secret string sent with each request. It says who is asking |
| **Guardrail** | A rule that code enforces, whatever the AI says |
| **Confirmation id** | A one-time ticket from `preview_order`. `place_order` accepts nothing else |
| **Prompt injection** | Text that tries to give an assistant new orders, here hidden in restaurant descriptions |
| **Streaming** | The answer arrives bit by bit, as it is made, not all at the end |
| **SSE** | Server-sent events: an open connection over which the server sends news, such as an order's status |
| **ETA** | Estimated time of arrival: cooking time plus travel |
| **Eval** | A test of an AI system with whole conversations, each judged pass or fail |
| **CI** | Continuous integration: tests that run by themselves on every push |

## More

- [ARCHITECTURE.md](ARCHITECTURE.md): the diagrams, the data model and the trade-offs.
- [docs/CHECKLIST.md](docs/CHECKLIST.md): the brief, point by point.
- [docs/FEATURES.md](docs/FEATURES.md): every screen and button.
- [docs/PHOTOS.md](docs/PHOTOS.md): where the pictures come from.
