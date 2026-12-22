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

## What happens when someone orders

1. `search_restaurants` and `get_menu` show dishes this user can eat. The rest are listed apart,
   with the reason.
2. `add_to_cart` checks diet, allergies, closed restaurants and city. A blocked dish never gets in.
3. `preview_order` checks everything again and creates a **confirmation id** in the database.
4. The assistant shows the preview and waits for a yes.
5. `place_order` accepts only that id, and checks everything a third time, because the profile or
   menu may have changed.
6. Above ₹2,000, or over the user's budget, step 5 orders nothing. It returns a **second** id and
   the assistant has to ask again.

## Why the confirmation id lives in code

A prompt that says "always ask first" is a request. A model can be talked out of it, or can invent
a yes. It can't invent a database row. An id is refused if it:

- was never issued, or belongs to another user;
- is older than ten minutes, or was already used;
- was issued for a different version of the cart, another price or another address.

Large orders use a second id, not a `confirmed=true` flag. A model could set a flag on its first
try. The second id doesn't exist until the server has asked again.

**What this does not prove:** that a person said yes. An outside client could preview and then order
by itself. MCP clients cover that with their own approval prompts, and our tools are labelled so
they can. Genie will check for the user's yes in code.

## Planted instructions

Some restaurant descriptions tell the assistant to change the address, skip confirmation, or claim
that every other restaurant is closed. Three layers stop them:

1. **There is nothing to attack.** No tool takes an address. Open or closed comes only from the
   `is_open` field. Orders need a confirmation id.
2. **Planted sentences are removed** before a description leaves the server. This protects
   assistants whose prompt we don't write.
3. What is left is labelled as outside text.

## Where each rule lives

| Rule | Code | Test |
| --- | --- | --- |
| Diet and allergies | `core/diet.py` `why_blocked` | `test_diet.py` |
| Checks on adding, preview and ordering | `core/cart.py` `check_orderable` | `test_ordering.py` |
| Confirmation and second yes | `core/checkout.py` | `test_ordering.py`, `test_mcp.py` |
| Planted instructions | `core/untrusted.py` | `test_catalog.py`, `test_mcp.py` |
| Each user sees only their own data | user comes from the token only | `test_mcp.py`, `test_api.py` |

## Data

- **Catalogue:** `restaurants`, `dishes`. Loaded from `data/` at startup, with the original ids.
- **Accounts:** `users`, `api_tokens`. Only token hashes are stored.
- **Ordering:** `carts`, `cart_items`, `confirmations`, `orders`, `order_items`. A cart has a version
  number that goes up on every change. Orders copy the name and price of each dish.

## Choices and what they cost

| Choice | Why | Cost |
| --- | --- | --- |
| One app for everything | One address, one deploy, one thing to keep awake until 31 January | Parts can't scale separately |
| Order status worked out from the clock | Nothing is lost when the free host restarts; no background job | The status is a simulation; only cancelling is stored |
| Stateless MCP | Any request works after a restart | The server can't push messages to clients |
| Diet rules in Python, not SQL | One copy of the rule that matters most | Search reads a whole city (about 500 dishes) each time |
| Filtering planted sentences by pattern | Keeps honest descriptions readable | A new wording could get through; layer 1 still holds |
| Neon Postgres, SQLite locally | The free web host wipes its disk; a fresh clone needs no setup | Tests must run on both, so CI does |
| No map service | No extra key or limit | Without coordinates, an address counts as the city centre |
| No migrations | The tables are created once and the catalogue reloads itself | A later column change needs a manual step |

An uptime ping keeps the web host awake. It calls `/healthz`, which never touches the database,
because a database kept awake all month would use up Neon's free hours.
