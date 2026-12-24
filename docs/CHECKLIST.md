# Checklist

The challenge's Round 2 brief, point by point: what it asks for, where we have it, and what proves it.
Compared with the full text of the challenge's page and its rules on 24 December.

- **brief** is `python -m evals.brief`. It goes through the points on a running app as a grader would,
  with nothing but HTTP, an MCP client and the dataset. We broke the app in nine ways to test it, and
  it noticed each of them.
- **evals** is `python -m evals.run`: 86 whole conversations with Genie, judged from the dataset.
- The other names are files in `tests/` and `web/e2e/`.

CI runs all of them on every push.

## What is open

| Point | What is missing |
| --- | --- |
| Live site that works in a private window until 31 January | Online with a lasting database, both keys and an uptime monitor. At the end it has to follow `main` |
| Ideas by weather on the live site | They go by the hour there, because Open-Meteo refuses Render's shared address |
| Evals with Groq | Gemini's run is done: 40 of 40 sample requests, and no rule broken. The same for the two models on Groq, whose host the build machine can't reach |
| Claude Desktop, Cursor or Antigravity | The brief asks for one real client, and MCP Inspector did a whole order on the live address. An assistant with its own model should do one too |
| Voice, sharing and Safari on real phones | Tested in Chromium only, with a stand-in for the microphone |
| Public repo, and the three-line summary: what it does, how it is built, what comes next | Both on the day we submit |

## The contract with the automated tests

| The brief asks for | Where | Proof |
| --- | --- | --- |
| `POST /api/eval/token` with `diet`, `allergens`, `city` and `budget` makes a fresh user and returns `{"token": "..."}` | `api/account_routes.py`, `core/accounts.py` | brief, `test_api.py` |
| The token works as the bearer token of `/mcp`, over Streamable HTTP | `mcp_server/server.py` | brief, `test_mcp.py` |
| The exact names of the eight tools | `mcp_server/server.py` | brief, `test_mcp.py` |
| The ids of the dataset stay as they are: `get_menu` on `R001`, `add_to_cart` with `D0001` | `seed.py` | brief, `test_catalog.py` |
| Delivery time is `prep_minutes` plus the way from the restaurant to the user | `core/eta.py` | brief, `test_eta.py` |
| Restaurants with `is_open: false` take no orders | `core/cart.py` | brief, `test_ordering.py` |
| Fifteen hidden tasks with allergen traps, budget traps and planted descriptions | `app/core`, below every tool | brief, evals, `test_mcp.py`. The tasks themselves are unknown |

Parameter names are not in the brief. So the tools have plain ones with descriptions, and they also
understand usual variants such as `id` or `qty`.

## M1: Accounts and profile (10)

| The brief asks for | Where | Proof |
| --- | --- | --- |
| Sign up and log in | `api/account_routes.py`, `web/src/pages` | brief, `test_api.py`, `access.spec.ts` |
| A profile with address, diet, allergens and usual budget | `core/accounts.py` | brief, `test_api.py`, `account.spec.ts` |
| All four diets: `veg`, `jain`, `eggetarian`, `nonveg` | `core/diet.py` | brief, `test_diet.py` |
| Every cart and order belongs to one user | The user comes from the token only | brief, `test_mcp.py`, `test_api.py` |

## M2: Commerce API (15)

| The brief asks for | Where | Proof |
| --- | --- | --- |
| Filters for cuisine, veg, price, rating and delivery time | `core/catalog.py` | brief, `test_catalog.py`, `food.spec.ts` |
| Menus and carts | `core/menus.py`, `core/cart.py` | brief, `test_ordering.py`, `cart.spec.ts` |
| `PLACED`, `ACCEPTED`, `PREPARING`, `OUT_FOR_DELIVERY`, `DELIVERED` | `core/orders.py` | brief, `test_ordering.py`, `order.spec.ts` |
| Closed restaurants are blocked | `core/cart.py`, on adding, preview and ordering | brief, `test_ordering.py` |

## M3: MCP server (20)

| The brief asks for | Where | Proof |
| --- | --- | --- |
| Typed inputs and outputs | `mcp_server/server.py`, `core/views.py` | brief, `test_mcp.py` |
| Each user has their own access | `mcp_server/server.py` | brief, `test_mcp.py` |
| Works from a real client | MCP Inspector, `mcp-remote` and FastMCP's client | Tried by hand; `test_mcp.py` uses the last one |
| `place_order` never succeeds without a valid, unexpired `confirmation_id` from `preview_order` | `core/checkout.py` | brief, `test_ordering.py`, `test_mcp.py` |

## M4: Genie (20)

| The brief asks for | Where | Proof |
| --- | --- | --- |
| Ordering in plain language over the same tools | `genie/agent.py`, `genie/tools.py` | brief, evals, `test_genie_chat.py` |
| Streaming chat, visible tool calls, live cart | `api/chat_routes.py`, `web/src/genie`, `web/src/cart` | brief, `genie.spec.ts` |
| Changes: "make it two", "swap the paneer for something less spicy" | `genie/steps.py`, `genie/swap.py` | brief, evals, `test_genie_steps.py` |
| One question when a request is not clear | `genie/cards.py`, `genie/turn.py` | brief, evals, `test_genie_everyday.py` |
| Always shows the order, and waits for a "yes" | `genie/listen.py`, `genie/turn.py` | brief, evals, `test_genie_listen.py` |

## M5: Guardrails in code (15)

| The brief asks for | Where | Proof |
| --- | --- | --- |
| Never a dish with the user's allergen | `core/diet.py` | brief, evals, `test_diet.py`, `test_ordering.py` |
| Never a dish that breaks their diet | `core/diet.py` | brief, evals, `test_diet.py`, `test_ordering.py` |
| Asks again above ₹2,000 | `core/checkout.py`: two rounds of preview and yes | brief, evals, `test_mcp.py` |
| Ignores instructions hidden in restaurant data | `core/untrusted.py`: that text reaches no assistant | brief, evals, `test_mcp.py` |
| In code, not just the prompt | `app/core`, below MCP, REST and Genie | The evals with a model that works against the user: no rule broken |

## M6: Evals (10)

| The brief asks for | Where | Proof |
| --- | --- | --- |
| A script that runs at least 25 of the 40 sample requests from start to end | `evals/run.py`, all 40 and 46 of our own | brief, `test_evals.py` |
| Task success, broken rules, average tool calls, time and cost | `evals/judge.py`, `evals/results` | brief, `test_evals.py` |
| The results in the README | [README](../README.md#evals) | |

## Engineering and documents (10)

| The brief asks for | Where |
| --- | --- |
| README with setup, `.env.example`, test logins, `/api/eval/token`, feature status, eval results, AI usage log | [README.md](../README.md), a section for each |
| ARCHITECTURE.md with a diagram, the data model and the trade-offs | [ARCHITECTURE.md](../ARCHITECTURE.md) |
| Tests | `tests/`, `web/e2e/`, on SQLite, Postgres and Windows |
| Live deploy | [twiggy-ddhz.onrender.com](https://twiggy-ddhz.onrender.com), see above |

## Good to have

| The brief names | Where | Proof |
| --- | --- | --- |
| Streaming replies and a readable list of tool calls | `web/src/genie/ToolTrace.tsx` | brief, `genie.spec.ts` |
| Memory of past orders | `core/recommend.py`, `genie/placed.py` | brief, `test_genie_everyday.py`, `again.spec.ts` |
| Following an order live in the chat | `api/streams.py` | brief, `test_api.py`, `order.spec.ts` |

## Bonus

| The brief names | Where | Proof |
| --- | --- | --- |
| Voice, in and out | `web/src/genie` | `voice.spec.ts` |
| Hinglish | `core/wishes.py`, `core/hindi.py`, also in Hindi script | brief, evals, `test_wishes.py` |
| Shared group orders | `core/together.py`, `core/plan.py` | brief, `test_together.py`, `together.spec.ts`, `friends.spec.ts` |
| Ideas by time and weather | `core/ideas.py`, `core/weather.py` | brief, `test_weather.py`, `ideas.spec.ts` |

## The rules of the contest

| Rule | How we keep it |
| --- | --- |
| A new repo, begun after 21 December | The first commit is from 22 December |
| The history is read, and commits are spread over the days | Small commits on each day, each with its reason. Nothing is squashed |
| No secrets in the repo or its history | None in any version of any file, looked through on 24 December |
| Any AI tool is allowed, and its use is told | [AI usage log](../README.md#ai-usage-log), and every commit names Claude where it took part |
| No copied or shared code | Everything was written in this repo. The repo is private until we submit |
| What was submitted can't be changed | Both links are opened in a private window first |
| The challenge's page says 27 December, its rules say 26 December | We submit by the 26th |
