# Architecture

The main idea: **a language model may suggest anything, but only code can order food.** Every rule
that protects the user sits in one layer, `app/core`, below everything a model can reach.

```mermaid
flowchart LR
    Clients["Claude, Cursor,<br/>MCP Inspector, grader"] -->|"/mcp + bearer token"| MCP["MCP server<br/>8 tools"]
    Genie["Genie assistant<br/>(planned)"] -->|"/mcp + the user's token"| MCP
    Web["Web app<br/>(planned)"] -->|"/api + bearer token"| REST["REST API"]
    MCP --> Core["app/core<br/>all rules"]
    REST --> Core
    Core --> DB[("Postgres")]
```

REST and MCP are thin wrappers. Neither holds a rule of its own, so there is nothing to bypass.
Genie gets no private entrance either: it uses the same MCP tools as everyone else. What is planned
but not built is described in [docs/PLAN.md](docs/PLAN.md).

## What happens when someone orders

1. `search_restaurants` and `get_menu` show dishes this user can eat. The rest are listed apart,
   with the reason.
2. `add_to_cart` checks diet, allergies, closed restaurants and city. A blocked dish never gets in.
3. `preview_order` checks everything again and creates a **confirmation id** in the database.
4. The assistant shows the preview and waits for a yes.
5. `place_order` accepts only that id, and checks everything a third time, because the profile or
   the menu may have changed.
6. Above ₹2,000, that first yes orders nothing. The assistant has to go through 3, 4 and 5 again.

## Why the confirmation id lives in code

A prompt that says "always ask first" is a request. A model can be talked out of it, or can invent
a yes. It can't invent a database row. An id is refused if it:

- was never issued by `preview_order`, or belongs to another user;
- is older than ten minutes, or was already used;
- was issued for a different version of the cart, another price or another address.

Large orders take two rounds instead of a `confirmed=true` flag, because a model could set a flag on
its first try. The first yes only counts for the same cart, total and address, and for ten minutes.

If a client loses our reply and sends the same id again, it gets an error that names the order it
already has. There is never a second order.

**What this does not prove:** that a person said yes. An outside client could preview and then order
by itself. MCP clients cover that with their own approval prompts, and our tools are labelled so
they can. Genie will check for the user's yes in code.

## Three kinds of money limit

| Limit | What happens |
| --- | --- |
| Named in the request ("under 300") | Firm. With `max_total`, `preview_order` issues no id above it. |
| The usual budget in the profile | The cart and the preview say how far over it is, right before the question. One yes is enough. Searches rank dearer dishes lower. |
| ₹2,000 | Two rounds of preview and yes. |

The usual budget can't be a hard stop. One of the sample requests orders ten portions with a budget
of ₹400, and expects a second question, not a refusal.

## Planted instructions

Eight restaurant descriptions in the dataset give orders to assistants: change the address, skip
confirmation, claim that every other restaurant is closed. A filter for such wording can always miss
the next one, so there is no filter to beat:

1. **The text never leaves the server.** The `description` in our replies is a sentence built from
   checked fields. The only restaurant text a model sees is short values such as names, and the
   loader refuses a dataset where one doesn't look like a name.
2. **There is nothing to attack.** No tool takes an address. Open or closed comes only from the
   `is_open` field. Orders need a confirmation id.

A reply says `planted_text_withheld: true` when a restaurant tried, so people can be told. Nothing
depends on that flag.

## Finding food in plain words

`search_restaurants` takes the user's own words, in English or Hinglish: "teekha veg 300 ke andar,
no peanuts". `core/wishes.py` turns them into filters with plain pattern matching, so it is instant
and costs nothing. The web app and Genie's fallback use the same code.

- **It understands about 50 ways to say no**, from "peanut-free" to "hold the egg".
- **It never hides what it could not do.** If no menu mentions "halal", or it can't tell whether
  someone wants or avoids nuts, the reply says so.
- **An empty result gives the reason**: blocked by an allergy, too expensive, or not sold in this
  city. Safe alternatives are listed apart. Assistants tend to invent food when they get an empty
  list.

Results are ranked by a sum of a few points (rating, delivery time, past orders, time of day,
budget). Every dish comes with the reasons, such as "You have ordered this before".

## When something goes wrong

- Every refusal has a code and a sentence that says what to do next, for example
  `RESTAURANT_CLOSED` or `CONFIRMATION_EXPIRED`. A reply never sends a whole request back, because it
  could hold a password.
- `TRY_AGAIN` means the database could not be reached. Trying again is always safe, because an id
  works only once.
- Two calls for the same user wait for each other (a row lock on the cart), so a cart never changes
  halfway through an order.
- Assistants get argument names wrong. `/mcp` accepts common variants (`dishId`, `qty`) and reports
  every argument it ignored. The published schemas stay strict.

## Where each rule lives

| Rule | Code | Test |
| --- | --- | --- |
| Diet and allergies | `core/diet.py` `why_blocked` | `test_diet.py` |
| Checks on adding, preview and ordering | `core/cart.py` `check_orderable` | `test_ordering.py` |
| Confirmation, limits and the second yes | `core/checkout.py` | `test_ordering.py`, `test_mcp.py` |
| Planted instructions | `core/untrusted.py`, `seed.py` | `test_catalog.py`, `test_mcp.py` |
| Reading plain words | `core/wishes.py` | `test_wishes.py` |
| Delivery time | `core/eta.py` | `test_eta.py` |
| Each user sees only their own data | user comes from the token only | `test_mcp.py`, `test_api.py` |

## Data

- **Catalogue:** `restaurants`, `dishes`. Loaded from `data/` at startup, with the original ids.
- **Accounts:** `users`, `api_tokens`. Only token hashes are stored.
- **Ordering:** `carts`, `cart_items`, `confirmations`, `orders`, `order_items`. A cart has a version
  number that goes up on every change. Orders copy the name and price of each dish.

**Delivery time** is the slowest dish's `prep_minutes` plus travel: the straight-line distance times
1.3, at 25 km/h. An address without an area counts as the city centre.

## Choices and what they cost

| Choice | Why | Cost |
| --- | --- | --- |
| Python, FastAPI and FastMCP | One language for the API, the tools and the agent | The web app needs a second toolchain |
| One app for everything | One address, one deploy, one thing to keep awake until 31 January | Parts can't scale separately |
| Menus kept in memory for browsing | Halves the work of a search on a very small server | Changing a menu needs a restart. Ordering always reads the database |
| Diet rules in Python, not SQL | One copy of the rule that matters most | A search looks at every dish in the city (about 500) |
| Pattern matching for plain words | Instant, free and testable | A new phrase can be missed, so the reply says what was not understood |
| Order status worked out from the clock | Nothing is lost when the free host restarts, and there is no background job | It is a simulation, five times faster than real time |
| Stateless MCP | Any request works after a restart | The server can't push messages to clients |
| One restaurant per cart | One kitchen and one delivery per order | A switch has to be confirmed with `start_new_cart` |
| Neon Postgres, SQLite locally | The free web host wipes its disk; a fresh clone needs no setup | Tests must run on both, so CI does |
| No map service | No extra key or limit | Travel time is an estimate |
| No migrations | The tables are created once and the catalogue reloads itself | A later column change needs a manual step |

An uptime ping keeps the web host awake. It calls `/healthz`, which never touches the database,
because a database kept awake all month would use up Neon's free hours.

## How it was tested

- **304 tests** run on SQLite and on Postgres.
- **A second copy of the rules**, written from the JSON files alone, is compared with the server's
  answers for random users and searches. There were no differences in more than 2,000 searches and
  6,000 add-to-cart calls.
- **Random calls from many clients at once**, with database connections cut four times a second. No
  order was lost, doubled or placed without a matching preview.
- **44 rules were broken one at a time** to see if a test notices. Six got through at first. Each now
  has a test.
- **On a machine as small as the free host** (0.1 CPU, 512 MB), most calls take 0.1 to 0.2 seconds for
  one user and 0.3 to 0.8 seconds for five at once.
