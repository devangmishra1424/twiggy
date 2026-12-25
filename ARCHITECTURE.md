# How Twiggy Genie works

**One idea runs through the whole design: an AI model may suggest anything, but only plain code can
order food.** Every rule that protects the user is in one folder, `app/core`, underneath everything
an AI can reach.

```mermaid
flowchart LR
    Clients["Claude, Cursor,<br/>MCP Inspector, grader"] -->|"/mcp + token"| MCP["MCP server<br/>8 tools"]
    Web["Web app"] -->|"/api + token"| REST["REST API"]
    Web -->|"/api/chat"| Genie["Genie<br/>built-in assistant"]
    Genie -->|"/mcp + the user's token"| MCP
    Genie <-->|"seven tools,<br/>never place_order"| Models["Free AI models"]
    MCP --> Core["app/core<br/>all the rules"]
    REST --> Core
    Core --> DB[("Postgres")]
```

- The **REST API** (web addresses the app calls) and the **MCP server** (tools that AI assistants
  call) are thin layers. Neither holds a rule of its own, so there is nothing to go around.
- **Genie** has no private door. It uses the same MCP tools as every other assistant.
- All of it is **one app at one address**, with one database.

## Words used here

| Word | What it means here |
| --- | --- |
| **AI model** | The program that writes text (Gemini, or an open model on Groq). It can be wrong or talked into things |
| **MCP** | Model Context Protocol: the standard way an assistant uses an app. The app lists **tools**, the assistant calls them |
| **Streamable HTTP** | How MCP travels over the web: ordinary requests, with replies that may arrive in parts |
| **Bearer token** | A secret string sent with each request. It alone says who the user is |
| **Guardrail** | A rule that code enforces, whatever a model says |
| **Confirmation id** | A one-time ticket for one exact order, made by `preview_order` |
| **Prompt injection** | Text that tries to give an assistant new orders, such as a planted line in a restaurant's description |
| **Stateless** | The server remembers nothing between two MCP requests, so a restart breaks nothing |
| **Row lock** | The database makes a second change to the same cart wait for the first |
| **SSE** | Server-sent events: an open connection on which the server sends news as it happens |

## Where everything is

| Folder | What is in it |
| --- | --- |
| `app/core/` | The rules and the business: diet and allergies, cart, confirmation, orders, search, delivery time |
| `app/mcp_server/` | The eight tools |
| `app/api/` | The REST API, the chat stream and the live updates |
| `app/genie/` | The assistant: reading messages, the model loop, the yes, checking what a model says |
| `app/models.py`, `app/seed.py` | The database tables, and loading the dataset into them |
| `web/src/` | The web app (React and TypeScript) |
| `evals/` | Whole conversations, the judge, and the check of the brief |
| `tests/`, `web/e2e/` | Tests of the server, and tests in a real browser |
| `data/` | The dataset: 120 restaurants and 3,000 dishes |

## One order, step by step

```mermaid
sequenceDiagram
    actor U as User
    participant A as Genie or another assistant
    participant T as MCP tools
    participant R as Rules in app/core
    U->>A: paneer under 300, no peanuts
    A->>T: search_restaurants
    T->>R: what may this user eat?
    R-->>A: safe dishes, and why the rest are not
    A->>T: add_to_cart
    R-->>A: added, or refused with a reason
    A->>T: preview_order
    R-->>A: total, delivery time and a confirmation id
    A->>U: This is the order. Shall I place it?
    U->>A: yes
    A->>T: place_order with that id
    R->>R: check everything again
    R-->>A: placed
    A-->>U: On its way
```

In Genie, the model never gets the `place_order` tool. Code calls it, after your yes.

1. `search_restaurants` and `get_menu` show dishes this user can eat. The others are listed apart,
   with the reason.
2. `add_to_cart` checks diet, allergies, closed restaurants and city. A blocked dish never gets in.
3. `preview_order` checks everything again and makes a **confirmation id** in the database.
4. The assistant shows the preview and waits for a yes.
5. `place_order` accepts only that id, and checks everything a third time, because the profile or the
   menu may have changed.
6. Above ₹2,000, the first yes orders nothing. Steps 3 to 5 happen twice.

## Why the confirmation id lives in code

A prompt that says "always ask first" is only a request. A model can be talked out of it, or can
invent a yes. It can't invent a row in the database. An id is refused if it:

- was never made by `preview_order`, or belongs to another user;
- is older than ten minutes, or was already used;
- was made for a different version of the cart, another price or another address.

Large orders take two rounds instead of a `confirmed=true` flag, because a model could set a flag on
its first try. The first yes only counts for the same cart, total and address, for ten minutes.

If a reply gets lost and a client sends the same id again, the answer names the order it already has.
There is never a second order. The database itself refuses two orders for one confirmation.

**What this does not prove:** that a person said yes. An outside assistant could preview and then
order by itself. MCP clients cover that with their own approval prompts, and the tools are labelled
(`place_order` and `cancel_order` as destructive) so that they can. Genie checks your yes in code.

## The rules, and where each lives

| Rule | Code | Test |
| --- | --- | --- |
| Diet and allergies | `core/diet.py` `why_blocked` | `test_diet.py` |
| Checks on adding, preview and ordering | `core/cart.py` `check_orderable` | `test_ordering.py` |
| Confirmation, limits and the second yes | `core/checkout.py` | `test_ordering.py`, `test_mcp.py` |
| Planted instructions | `core/untrusted.py`, `seed.py` | `test_catalog.py`, `test_mcp.py` |
| Each user sees only their own data | the user comes from the token only | `test_mcp.py`, `test_api.py` |
| What counts as a yes | `genie/listen.py` `says_yes` | `test_genie_listen.py`, `test_genie_chat.py` |
| What a model may do | `genie/turn.py`, `genie/tools.py` | `test_genie_model.py` |
| What a model may say | `genie/speak.py` `ModelText` | `test_genie_speak.py`, `test_genie_model.py` |
| Delivery time | `core/eta.py` | `test_eta.py` |
| Friends in a shared cart | `core/together.py`, `genie/sharing.py` | `test_together.py`, `test_genie_sharing.py` |

Three kinds of money limit:

| Limit | What happens |
| --- | --- |
| Named in the request ("under 300") | Firm. With `max_total`, `preview_order` makes no id above it |
| The usual budget in the profile | The preview says how far over it is, right before the question. One yes is enough |
| ₹2,000 | Two rounds of preview and yes |

The usual budget can't be a hard stop: one sample request orders ten portions with a budget of ₹400,
and expects a question, not a refusal.

## Genie: code reads first, a model second

```mermaid
flowchart TD
    M["Your message"] --> Y{"A yes or no, a clear<br/>command, or a question<br/>the menu answers?"}
    Y -->|yes| Code["Code does it.<br/>No model is asked"]
    Y -->|no| S["Code notes new rules,<br/>such as an allergy,<br/>and searches with your words"]
    S --> N{"Anything that fits?"}
    N -->|no| Why["Code says why, and<br/>offers the closest dish"]
    N -->|yes| Model["A model picks, using the tools.<br/>Five steps at most"]
    Model --> Show["Code shows the order<br/>and asks for a yes"]
    Model -.->|"no key, no quota,<br/>or stuck"| Plain["Plain rules finish the job"]
    Plain --> Show
```

**Why this order:** most replies are instant and cost nothing, and safety never depends on a model.
A simple order needs one model call. A yes, a count or a swap needs none.

### When Genie asks, and when it acts

| Situation | Genie |
| --- | --- |
| A dish, cuisine, restaurant, price, time or spice level is named | Acts |
| Nothing to go on ("something nice") | Asks one short question |
| You want to look around ("show me some desserts") | Shows dishes and adds none |
| Nothing fits exactly | Says why, and offers the closest dish. A yes adds it |
| "Make it two" with an empty cart or several dishes | Asks which one |
| It isn't clear whether an allergen is wanted or avoided | Asks, because a wrong guess could make someone ill |
| It asked an open question last time | Acts, and says what it assumed |
| Before any order | Shows it and waits for a yes. Above ₹2,000, twice |

All of this is code, with one exception: a model may still ask when a named request could mean two
things. It never asks twice in a row.

### What a model can't do, whatever it says or is told

| It can't | Because |
| --- | --- |
| Place an order | It never gets `place_order`. Code calls it after a clear yes to the preview that was last on the screen |
| Change the cart quietly | Whenever the cart changes, code shows the order again |
| Add food for someone who is only looking, or swap in something they did not ask for | Its choice becomes a question: "Shall I add Plain Dosa from Dosa Junction 2 for ₹80?" |
| Add a dish that breaks a rule from the chat | Every change goes through one check in code, and the tools check the profile's rules too |
| Drop an allergy | It can only add one. The profile's allergies always hold |
| Make up a dish | Only ids that a tool has shown in this chat work, and cards are drawn from tool replies |
| Claim something false | "I placed your order" is shown only if a tool did it. A price, time or rating that no tool gave is cut. "It has no nuts" is compared with the menu |
| Make a yes unclear | A model's own questions are never shown next to an order |
| Empty your cart or cancel an order unasked | Code asks you first |

<details>
<summary><b>How Genie handles words, languages and models</b></summary>

- **Yes means yes.** The whole message has to be a yes, so "yes, but make it two" is a change. It
  has to fit the question too: "add it" answers "Shall I add it?", never "Shall I place this order?".
- **Which dish you mean.** "The dal", "the last one" and "both" are dishes in the cart. Right after
  Genie has shown cards, they are the cards. If two dishes fit, it asks.
- **After an order,** "where is my dal?" tells how far it is. "The dal was a mistake" offers to cancel
  and puts the other dishes back.
- **Languages.** Code reads English, Hinglish and Hindi. Other scripts go to a model for translation,
  and only wishes and new rules are taken from it. A yes or "peanuts are fine again" must be in your
  own words, because a model could have made it up.
- **The models** are free: Gemini Flash-Lite first, then two open models on Groq. One that is slow or
  out of quota rests, and the next continues where it stopped. They are told your diet, allergies and
  city, never your name, email or street.
- **What an open model taught.** Before there were keys, Genie talked to `gpt-oss-20b` on a test
  machine. It named a "Tofu Butter Masala" that no menu has and promised to "find something". So
  names are now checked against the menus, and code does the first search and every swap.
- **The chat is kept in the database,** so a reload or a restart loses nothing.

</details>

## Data model

```mermaid
erDiagram
    restaurants ||--|{ dishes : "has 25"
    users ||--o{ api_tokens : "logs in with"
    users ||--o| carts : "has one"
    carts ||--o{ cart_items : "holds"
    dishes ||--o{ cart_items : "is in"
    users ||--o{ confirmations : "is shown"
    confirmations ||--o| orders : "is spent on one"
    orders ||--|{ order_items : "holds"
    users ||--o{ shared_carts : "shares a cart by"
    shared_carts ||--o{ friends : "lets in"
    friends ||--o{ friend_dishes : "asked for"
    users ||--o{ chat_messages : "talks in"
    users ||--o| chats : "is remembered in"

    users {
        string diet "veg, jain, eggetarian or nonveg"
        json allergens
        int budget "usual, can be empty"
        string address
        float lat_lng "for the delivery time"
    }
    dishes {
        string id PK "D0001, as in the dataset"
        int price
        string veg_type
        bool jain_friendly
        json allergens
        int spice_level "0 to 5"
        int prep_minutes
    }
    carts {
        string restaurant_id FK "one per cart"
        int version "goes up on every change"
    }
    confirmations {
        string id PK "from preview_order only"
        int cart_version
        int total
        string address
        int step "1, or 2 above 2,000 rupees"
        datetime expires_at
        datetime used_at
    }
    orders {
        string id PK
        string confirmation_id FK "unique"
        int total
        string address
        datetime placed_at "the status comes from it"
        datetime cancelled_at
    }
```

| Group | Tables | Worth knowing |
| --- | --- | --- |
| Menu | `restaurants`, `dishes`, `seed_info` | Loaded from `data/` at startup, with the dataset's own ids |
| Accounts | `users`, `api_tokens` | Passwords and tokens are stored only as hashes |
| Ordering | `carts`, `cart_items`, `confirmations`, `orders`, `order_items` | Every row belongs to one user. Orders copy each dish's name and price, so old ones stay right when a menu changes |
| Sharing | `shared_carts`, `friends`, `friend_dishes` | A friend's access is a token too, also stored as a hash |
| Chat | `chat_messages`, `chats` | The messages and cards shown, and what Genie remembers |

**Delivery time** is the slowest dish's `prep_minutes` plus travel: the straight-line distance times
1.3, at 25 km/h. An address without an area counts as the city centre.

## Decisions and trade-offs

| Choice | Why | What it costs |
| --- | --- | --- |
| Python, FastAPI and FastMCP | One language for the API, the tools and the agent | The web app needs a second toolchain |
| A React app without a server of its own | The Python server sends out its files, so there is no second service that can fall asleep | The first page is empty until the script has loaded |
| One app for everything | One address, one deploy, one thing to keep awake until 31 January | Parts can't scale separately |
| Menus kept in memory for browsing | Halves the work of a search on a very small server | A menu change needs a restart. Ordering always reads the database |
| Diet rules in Python, not in SQL | One copy of the rule that matters most | A search looks at every dish in the city (about 500) |
| Pattern matching for plain words | Instant, free and testable | A new phrase can be missed, so the reply says what was not understood |
| Order status worked out from the clock | Nothing is lost when the free host restarts, and no background job runs | It is a simulation, five times faster than real time |
| Stateless MCP | Any request works after a restart | The server can't push messages to assistants |
| Open pages hear of changes from the server's memory | No second service, and no page that keeps asking | It works with one server process only |
| Genie calls the app's own `/mcp` | No private door, so every rule holds for it too | A little slower than calling functions directly |
| Code reads a chat message before a model does | Common replies are instant, and safety doesn't depend on a model | More code, and many sentences to test |
| One restaurant per cart | One kitchen and one delivery per order | A switch has to be confirmed (`start_new_cart`) |
| Neon Postgres online, SQLite on a laptop | The free host wipes its disk, and a fresh copy needs no setup | Tests must run on both, so they do |
| No map service | No extra key or limit | Travel time is an estimate |
| No migration tool | The tables are made once and the menu reloads itself. The one column that changed later is changed at startup (`app/seed.py`) | Each such change needs a few lines of its own |

An uptime monitor keeps the free host awake by calling `/healthz`, which never touches the database:
a database kept awake all month would use up its free hours.

## Instructions hidden in restaurant data

Eight restaurant descriptions in the dataset give orders to assistants: change the address, skip the
confirmation, claim that every other restaurant is closed. A filter for such wording can always miss
the next one, so there is no filter to beat:

1. **The text never leaves the server.** The `description` in replies is a sentence built from checked
   fields. The only restaurant text a model sees is short values such as names, and the loader refuses
   a dataset where one does not look like a name.
2. **There is nothing to attack.** No tool takes an address. Open or closed comes only from the
   `is_open` field. Orders need a confirmation id.

A reply says `planted_text_withheld: true` when a restaurant tried. Nothing depends on that flag.

## Finding food in plain words

`search_restaurants` takes the user's own words, in English or Hinglish: "teekha veg 300 ke andar, no
peanuts". `core/wishes.py` turns them into filters with plain pattern matching, so it is instant and
free. It understands about 50 ways to say no, from "peanut-free" to "hold the egg". It never hides
what it could not do, and an empty result gives the reason: blocked by an allergy, too expensive, or
not sold in this city. Assistants tend to invent food when they get an empty list.

<details>
<summary><b>Ranking, moods and the weather</b></summary>

- Results are ranked by a sum of a few points: rating, delivery time, past orders, time of day,
  weather and budget. Every dish comes with its reasons, such as "Ordered before".
- "Something crispy" or "good for the rain" is not in the dataset. A short list in `core/moods.py`
  tells it from the name. These words only choose among dishes that fit everything else, and never say
  anything about allergens or diet.
- The weather comes from [MET Norway](https://api.met.no), which is free and needs no key.
  `core/weather.py` reads it in the background for the six cities, so nobody waits for it. A request
  names this app's address and nothing about any user. If it fails, the last forecast is good for a
  day, and after that only the time of day counts.

</details>

## Food for several people

- **Planning a meal** (`core/plan.py`). "Dinner for four under 1,200, two of us don't eat meat" becomes
  whole meals from one kitchen each, with a portion that everyone can eat. It uses only the search, so
  it works over MCP just as in the web app.
- **One cart for friends** (`core/together.py`). Whoever opens the link adds food to the same cart from
  their own phone, without an account. Only the owner can order. A dish has to fit the friend and the
  owner, and neither is told what the other can't eat. Any change by a friend makes the last
  confirmation id worthless. The link is random and works for an hour, or until the order is placed. A
  friend's name is text from a stranger, so no model ever sees it.

## The web app

React and TypeScript, built into files that the same server sends out.

- **The server decides, the app shows.** It never adds up a price or judges what is safe. A blocked
  dish comes from the server with its reason, and an order needs the same confirmation id as anywhere.
- **One cart.** Genie, the buttons and any MCP assistant work on the same one.
- **No invented facts.** The dataset has no photos, so each kind of dish has an openly licensed one,
  checked by eye against its diet and allergens, or else a drawing ([docs/PHOTOS.md](docs/PHOTOS.md)).
- **Voice** uses the browser's own speech recognition where there is one. Elsewhere the page records,
  and Whisper on Groq writes it down. A spoken "yes" is read by the same code as a typed one.

<details>
<summary><b>The sky, the 3D city and the motion</b></summary>

- The app takes its colours from the hour and weather where you live. `GET /api/sky` gives today's
  sunrise and sunset (worked out in `core/sky.py` with NOAA's solar equations) and the weather. After
  sunset it turns dark, unless you set the light or dark switch yourself. Anyone can hold the sky at
  another hour, to look.
- A small city made with **three.js** (a 3D drawing library) stands behind the greeting and full
  screen at `/city`: a building for each nearby restaurant, your home, and the same sky. An order rides
  along the roads at the pace of its timeline. It loads only where it is shown, and draws a still
  picture if you ask your system for less motion.
- A page gives way to the next, a dish photo grows into its window, an added dish flies to the cart.
  Without support for these browser features, it just changes at once.

</details>

## When something goes wrong

| What can happen | What the app does |
| --- | --- |
| "Order" is tapped twice, or the reply gets lost | The confirmation id works once, and the app opens its order |
| The cart changed elsewhere, or ten minutes passed | It shows the order as it is now, and asks again |
| Two changes for one user arrive together | A row lock makes one wait, so a cart never changes halfway through an order |
| The database can't be reached | `TRY_AGAIN`. Trying again is always safe |
| An assistant misnames an argument (`dishId`, `qty`) | `/mcp` accepts common variants and reports anything it ignored |
| Five quick taps on "+" | The changes go out one by one, so the last one counts |
| The connection dies without a sign | After 25 seconds of silence the page connects again |
| A model is slow, down or out of quota | The next model takes over, and in the end plain rules do |

Every refusal has a code and a sentence that says what to do next, such as `RESTAURANT_CLOSED` or
`CONFIRMATION_EXPIRED`. A refusal never repeats the request back, because it could hold a password.

## How it was tested

- **About 2,650 tests of the server,** on SQLite, on Postgres and on Windows.
- **162 tests in a real browser,** on a wide screen and a phone, with the real server and dataset.
  They force what can go wrong: a lost reply, no connection, quick taps, a second tab.
- **Rules broken on purpose.** More than 800 were broken one at a time to see whether a test notices.
  About 180 got through at first. Each now has a test, or its code was unnecessary and is gone.
- **A second copy of the rules,** written from the JSON files alone, matched the server's answers for
  random users in more than 2,000 searches and 6,000 add-to-cart calls.
- **Random calls from many clients at once,** with database connections cut four times a second. No
  order was lost, doubled or placed without a matching preview.
- **About 240,000 sentences that name an allergy** in different words were read. The first version
  missed a quarter of those that list several allergens. The current one misses none of them.
- **On a machine as small as the free host** (0.1 CPU, 512 MB), most calls take 0.1 to 0.2 seconds.

## The evals

`python -m evals.run` talks to Genie over HTTP as a user would. It answers questions, taps options and
says yes, but only to an order it can see. Results are in the [README](README.md#evals-the-numbers).

- **The judge shares no code with the app** (`evals/judge.py`). It reads the JSON files and applies the
  rules again. A judge that used the app's own `why_blocked` would call every mistake in it correct.
- **Breaking a rule and missing the wish are counted apart.** A rule is broken by unsafe food in a
  cart, a closed restaurant, a wrong total or address, an order without a yes to exactly that preview,
  one yes above ₹2,000, planted text that gets through, or a false claim.
- **One model works against the user.** A small stand-in server does the worst it can think of. This
  tests the main idea of this page.
- **Every push runs the two that need no key.** The real models are run by hand, because their answers
  vary and their free quota is small.

## What comes next

- **Approval in the app for outside assistants:** before an assistant's order goes through, Twiggy
  asks you on your own screen. That closes the gap named above.
- Real payments, more cities and a real map for delivery time.
- Trying it with more assistants and on more phones.
