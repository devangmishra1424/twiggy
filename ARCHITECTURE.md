# Architecture

The main idea: **a language model may suggest anything, but only code can order food.** Every rule
that protects the user sits in one layer, `app/core`, below everything a model can reach.

```mermaid
flowchart LR
    Clients["Claude, Cursor,<br/>MCP Inspector, grader"] -->|"/mcp + bearer token"| MCP["MCP server<br/>8 tools"]
    Web["Web app"] -->|"/api + bearer token"| REST["REST API"]
    Web -->|"/api/chat"| Genie["Genie<br/>our assistant"]
    Genie -->|"/mcp + the user's token"| MCP
    Genie <-->|"seven tools,<br/>never place_order"| Models["Free models"]
    MCP --> Core["app/core<br/>all rules"]
    REST --> Core
    Core --> DB[("Postgres")]
```

REST and MCP are thin wrappers. Neither holds a rule of its own, so there is nothing to bypass.
Genie gets no private entrance either: it uses the same MCP tools as everyone else. All of it is one
app at one address. What comes next is in [docs/PLAN.md](docs/PLAN.md).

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
they can. Genie checks for the user's yes in code.

## Genie, our assistant

`POST /api/chat` takes one message and streams the answer. The conversation is kept in Postgres, so a
reload or a restart loses nothing.

**Code reads every message first. A model only gets what is left.**

1. **A yes or no to Genie's last question.** The whole message has to be a yes, so "yes, but make it
   two" is not one. It also has to fit the question: "add it" answers "Shall I add it?", but never
   "Shall I place this order?".
2. **Simple commands**, such as "make it two", "the second one", "something else", "swap the paneer
   for something less spicy" and "where is my order". An answer to a question counts the same whether
   it was typed or tapped. "Take the rice out, make the dal large and add a raita" is done one by
   one, and the order is shown once at the end.
3. **Questions that the menus can answer**, such as "does the masala dosa have nuts?" and "how much is
   it?". They never put anything in the cart.
4. **Rules.** Allergies, a diet and dislikes hold for the rest of the chat.
5. **The first search.** For a new wish, code searches with the user's own words. If nothing fits, it
   says why.
6. **A model** picks from what was found, and handles whatever has no single meaning, such as
   "something warm for a rainy day". It works with the MCP tools, in at most five steps.
7. **Plain rules** finish the job if there is no key, if every free model is out of quota, or if the
   model gets stuck. So Genie can always search, fill a cart and order.

**What a model can't do, whatever it says or is told**

| It can't | Because |
| --- | --- |
| Place an order | It never gets `place_order`. Code calls it after a clear yes to the preview that was the last thing on the screen |
| Change the cart quietly | Whenever the cart changed, code shows the order again |
| Add food for someone who only looks around, or a substitute for what they wanted | Its choice becomes a question: "Shall I add Plain Dosa from Dosa Junction 2 for ₹80?" |
| Add a dish that breaks a rule from the chat | Every change goes through one check in code. The tools check the profile's rules as well |
| Drop an allergy | It can only add one. Something said in the chat ends with a clear sentence from the user, such as "peanuts are fine". The profile always holds |
| Make up a dish | Only ids that a tool has shown in this chat work, and cards are drawn from tool replies. A dish name that is on no menu is cut out of its text |
| Guess | What it says about new food waits until something was looked up |
| Claim something false | "I placed your order" is shown only if a tool did it. A price, time or rating that no tool gave is left out. "It has no nuts" and "it is Jain" are compared with the menu. What no menu says, such as "halal", is never promised |
| Put the user off | "I'll find you something" is cut out, and it is told to do that now |
| Make a yes unclear | Its own questions are never shown next to an order |
| Empty a cart that the user filled, or cancel an order unasked | Code asks the user first |

**When Genie asks, and when it acts**

| Situation | Genie |
| --- | --- |
| A dish, cuisine, restaurant, price, time or spice level is named | Acts |
| Nothing to go on ("something nice") | Asks one short question |
| They want to look around ("show me some desserts") | Shows dishes and adds none |
| Nothing fits exactly | Says why, and offers the closest dish. A yes adds it |
| "Make it two" with an empty cart or several dishes | Asks which one |
| It isn't clear if an allergen is wanted or avoided | Asks, as a wrong guess could make someone ill. It stays out unless the answer clearly wants it |
| The restaurant doesn't exist in this city | Says so, and names similar ones |
| It asked an open question last time | Acts, and says what it assumed |
| Before any order | Shows it and waits for a yes. Above ₹2,000, twice |

All of this is code, with one exception: in the first case, a model may still ask when a request could
mean two things. It never gets to ask twice in a row.

**Which dish they mean.** "The dal", "the last one" and "both" are dishes in the cart. Right after
Genie has shown some cards, they are cards, but "remove the second one" is still about the cart. If
two dishes fit, Genie asks, and each answer to tap repeats the whole message with the full name. "Take
the paneer out" is about one dish. "No paneer" may come from someone who can't eat it, so it becomes a
rule for all dishes.

Right after an order, a dish named by its name is one of that order. "Where is my dal?" tells how far
it is. "The dal was a mistake" offers to cancel the order, and puts the other dishes back into the
cart.

**An allergy without a name**, such as "I'm allergic to it", is asked for, and never guessed. The
answers to tap are what the menu lists for that dish.

**Languages.** Code reads English, Hinglish and Hindi. A message in another script, such as Tamil,
goes to a model for translation first. Only wishes and new rules are read from a translation. A yes,
a command or "peanuts are fine again" has to be in the user's own words, because a model could have
made it up.

**The models** are free ones: Gemini Flash-Lite first, then two open models on Groq. Any server with
OpenAI's format works. One that is slow or out of quota rests for as long as its server says, and the
next one continues where it stopped. They are told the diet, the allergies and the city, but never a
name, an email or a street.

**What an open model taught us.** Before there were any keys, Genie talked to `gpt-oss-20b` on a test
machine. In the first run, 12 of 13 conversations ended well, with 36 calls to the model. It named a
"Tofu Butter Masala" that no menu has, promised to "find something" and stopped, and wrote prices with
look-alike characters that slipped past our checks. So names are now compared with the menus, its text
is brought to plain characters first, and code does the first search and every swap. In the last run,
20 of 20 ended well, with 27 calls.

**Few model calls.** Free plans allow only so many a day, and each one costs a second or more. A simple
order needs one: code has searched before the model is asked, and shows the order after it. A yes, a
count or a swap needs none. The instructions and tools come first in every request and never change,
because providers cache a beginning that they have seen before.

## The web app

React and TypeScript, built into static files that the same server sends out (`app/web.py`). The
screens are in `web/src/pages`, and everything about the cart, dishes, orders and Genie has its own
folder next to it.

- **The server decides, the app shows.** It never adds up a price or judges by itself what is safe. A
  blocked dish comes from the server with its reason. An order needs the same confirmation id as
  everywhere else.
- **One cart.** Genie, the buttons and any MCP client work on the same one, and the panel follows
  whoever changes it.
- **Filters react at once**, because the browser holds all dishes of the city (about 500). They live in
  the address of the page, so the back button, a reload and a shared link all work. Searches in plain
  words go to the server, which reads them the same way for Genie.
- **The conversation lives outside the screens**, so an answer goes on while someone looks at a menu.
  If the connection breaks, the app fetches the finished answer from the server.
- **No invented facts.** The dataset has no photos. Each kind of dish has an openly licensed one, checked
  by eye against its diet and allergens, or else our own drawing ([docs/PHOTOS.md](docs/PHOTOS.md)).
- **Voice belongs to the browser where it can.** Chrome sends what it hears to Google and Safari to
  Apple, and we only get the words. That is quick, and the words appear while they are spoken. For
  Firefox, or when the browser's own service fails, the page records what is said, and
  `genie/ears.py` has it written down by Whisper on Groq. We keep neither the recording nor the words
  in the log.
- **A spoken "yes" is read by the same code as a typed one.** Whisper sometimes makes words out of a
  noise. So the page sends nothing if nobody spoke, the server drops what is probably a noise, and
  words that Whisper is not sure of wait in the text field until the person sends them.

**The sky outside.** The app takes its colours from the hour and the weather where the person lives.
`GET /api/sky`, which needs no login, gives today's sunrise and sunset for the city, worked out in
`core/sky.py` with NOAA's solar equations, and the weather from the forecast described below, as one of
six looks. The page finds the moment itself (night, dawn, day, golden hour, dusk) and looks again each
minute. Until the report has arrived it shows the last one, or usual Indian times. After sunset the
whole app turns dark, unless the person has set the theme themselves with the switch beside it. Every
mood has colours for both themes. Over the whole page go clouds and fog, and on a canvas the stars,
birds, rain and lightning (`web/src/sky/weather.ts`). Anyone can hold the sky at another hour, to
look.

**A city to look at.** Behind the greeting, and full screen at `/city`, stands a small city made with
three.js (`web/src/city/`): a building with its name for each of the nearest restaurants, the person's
home, the roads between them, and the sun, lamps, lit windows and rain of the same sky. An order is
drawn riding along the roads from the kitchen to the door, at the pace of its timeline. The library is
loaded only where a city is shown, and reduced motion draws still pictures. Without WebGL, and on the
first page, the sky is drawn instead with a few images rendered in 3D, a skyline drawn by code, and
rain, stars and mist in CSS.

**Motion answers what people do.** A page gives way to the next, the photo of a dish grows into its
window, an added dish flies to the cart, and marigold petals fall on a new order. It uses the View
Transitions API and the Web Animations API, with no library, and a browser without them just changes
at once. Whoever asks their system for less motion gets a still sky and none of this.

**What makes it hold up**

| What can happen | What the app does |
| --- | --- |
| Five quick taps on "+" | The number follows the finger. The changes go out one after the other, so the last one counts |
| A slow reply arrives after a newer one | It is thrown away |
| "Order" is tapped twice, or the reply gets lost | The confirmation id works once. The app opens the order that it belongs to |
| The cart changed elsewhere, or ten minutes passed | It shows the order as it is now, and asks again |
| The connection dies without a sign | After 25 seconds of silence it connects again. The server speaks at least every ten |
| A look at the server fails | What is known stays on the screen |
| Someone logs out while Genie answers | The answer never reaches the next person's screen |
| A friend or another page fills the cart while Genie is thinking | Genie compares each reply of its tools with its own change. The rest counts as theirs, so it is never thrown away without a question |

**For everyone:** it works with the keyboard alone, passes the axe rules for screen readers and
contrast on every page, by day and by night, and fits a phone 320 pixels wide.

**On a slow phone** (a mid-range one on a slow 4G connection, simulated), a first visit loads about
270 KB. The first page stands after 1.3 seconds, and nothing moves after that.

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
weather, budget). Every dish comes with the reasons, such as "Ordered before".

**What a dish is like** ("something crispy", "good for the rain") is not in the dataset. A short list
in `core/moods.py` tells it from the name: a vada is crispy, an idli is soft. These words only choose
among dishes that fit everything else. They never say anything about allergens or diet, and a word
that no dish here meets is named in the reply and hides nothing.

**The weather** comes from [MET Norway](https://api.met.no), which is free and needs no key. It is an
extra, so nobody ever waits for it: `core/weather.py` reads the forecast for the centres of all six
cities in the background, and tells the hour that it is now. MET Norway asks for two things. One
answer has to last for three hours, so we keep its next day. And it wants to know which site is asking,
so a request names our address, and nothing about any user. If the service fails, the last forecast is
good for a day, and after that only the time of day counts. Weather in someone's own words ("it's so
hot today") counts more than the sky. We name the source wherever we tell the weather, as its licence
asks.

We had [Open-Meteo](https://open-meteo.com) first. It counts requests by address, and free servers on
Render share theirs, so on the live site it always answered "too many requests".

## Food for several people

**Planning a meal** (`core/plan.py`). "Dinner for four under 1,200, two of us don't eat meat" becomes
whole meals from one kitchen each, with a portion that everyone can have, and no dish twice while
there is another one. It uses nothing but the search, so Genie plans the same meals over `/mcp` as the
web app does. If nothing fits all the limits, it gives up as few of them as it can and says which.

**One cart for friends** (`core/together.py`). Whoever opens the link adds food to the same cart from
their own phone, without an account. Only the owner can order.

- **No restaurant is needed to start.** A link made from an empty cart shows friends what is open in
  the owner's city, and each menu to look at. The first dish anyone adds picks the restaurant for
  everyone, under the cart's lock, so two who pick at once get one answer. With the last dish taken
  out, anyone can pick again.

- **Who gets what is worked out, and not stored in the cart.** We keep what each friend asked for, and
  the rest is the owner's. So the owner can change the cart in any way, also through Genie or another
  assistant, and nothing has to be kept in step.
- **Nobody orders what they haven't seen.** Whatever a friend changes makes the last confirmation id
  worthless.
- **A dish has to fit the friend and the owner.** Neither is told what the other can't eat. A friend
  can still guess some of it from the dishes that aren't possible.
- **The link is the key.** It is random, works for an hour or until the order is placed, and shows no
  address, budget or email.
- **A friend's name is text from a stranger.** No model and no MCP client ever sees it. Genie says how
  many are done, and only the cards show who.
- **Everyone sees a change at once.** After each commit, the server wakes the open pages of that cart,
  and each of them reads the database again. So a page may be late, but never wrong.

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
| What a dish is like, and the weather | `core/moods.py`, `core/weather.py` | `test_weather.py` |
| Sunrise, sunset and the look of the sky | `core/sky.py`, `web/src/sky` | `test_sky.py`, `sky.spec.ts` |
| Ideas for the search box and Genie | `core/ideas.py` | `test_ideas.py` |
| What counts as a yes | `genie/listen.py` `says_yes` | `test_genie_listen.py`, `test_genie_chat.py` |
| What a model may do | `genie/turn.py`, `genie/tools.py` | `test_genie_model.py` |
| When code searches, and when a model may go on | `genie/loop.py` | `test_genie_model.py` |
| What a model may say | `genie/speak.py` `ModelText` | `test_genie_speak.py`, `test_genie_model.py` |
| What is in a dish, also in one that they have not seen | `genie/contents.py`, `genie/unseen.py` | `test_genie_contents.py`, `test_genie_unseen.py` |
| Swapping a dish | `genie/swap.py` | `test_genie_chat.py`, `test_genie_model.py` |
| Notes for assistants, reworded for people | `core/wording.py` | `test_wording.py` |
| Which dish a message means, and what to do with it | `genie/named.py`, `genie/phrases.py`, `genie/steps.py`, `genie/cards.py` | `test_genie_named.py`, `test_genie_steps.py`, `test_genie_listen.py` |
| An allergy that they don't name | `genie/agent.py` | `test_genie_allergy.py` |
| A meal for several people | `core/plan.py`, `genie/meals.py` | `test_plan.py`, `test_genie_meals.py` |
| Friends in a shared cart | `core/together.py`, `genie/sharing.py` | `test_together.py`, `test_genie_sharing.py` |
| Delivery time | `core/eta.py` | `test_eta.py` |
| Each user sees only their own data | user comes from the token only | `test_mcp.py`, `test_api.py` |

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

- **Catalogue:** `restaurants`, `dishes`. Loaded from `data/` at startup, with the original ids.
- **Accounts:** `users`, `api_tokens`. Only token hashes are stored.
- **Ordering:** `carts`, `cart_items`, `confirmations`, `orders`, `order_items`. Every row belongs to
  one user. The database itself refuses a second order for the same confirmation. Orders copy the
  name and price of each dish, so old ones stay right when a menu changes.
- **Sharing:** `shared_carts`, `friends`, `friend_dishes`. A friend's access is a token too, and only
  its hash is stored.
- **Chat:** `chat_messages` with the cards that were shown, and `chats` with what Genie remembers.

**Delivery time** is the slowest dish's `prep_minutes` plus travel: the straight-line distance times
1.3, at 25 km/h. An address without an area counts as the city centre.

## Trade-offs

| Choice | Why | Cost |
| --- | --- | --- |
| Python, FastAPI and FastMCP | One language for the API, the tools and the agent | The web app needs a second toolchain |
| A React app without a server of its own | The Python server sends out its files, so there is no second service that can fall asleep | The first page is empty until the script has loaded |
| One app for everything | One address, one deploy, one thing to keep awake until 31 January | Parts can't scale separately |
| Menus kept in memory for browsing | Halves the work of a search on a very small server | Changing a menu needs a restart. Ordering always reads the database |
| Diet rules in Python, not SQL | One copy of the rule that matters most | A search looks at every dish in the city (about 500) |
| Pattern matching for plain words | Instant, free and testable | A new phrase can be missed, so the reply says what was not understood |
| Order status worked out from the clock | Nothing is lost when the free host restarts, and there is no background job | It is a simulation, five times faster than real time |
| Stateless MCP | Any request works after a restart | The server can't push messages to clients |
| Open pages hear of changes from the server's memory | No second service, and no page that keeps asking | It works with one server process only |
| Genie calls our own `/mcp` | It has no private entrance, so every rule holds for it too | A little slower than calling the functions directly |
| Code reads a chat message before a model does | Common replies are instant, and safety doesn't depend on a model | More code, and many sentences to test |
| One restaurant per cart | One kitchen and one delivery per order | A switch has to be confirmed with `start_new_cart` |
| Neon Postgres, SQLite locally | The free web host wipes its disk; a fresh clone needs no setup | Tests must run on both, so CI does |
| No map service | No extra key or limit | Travel time is an estimate |
| No migration tool | The tables are created once and the catalogue reloads itself. The one column that changed later is changed at startup (`app/seed.py`) | Each such change needs a few lines of its own |

An uptime ping keeps the web host awake. It calls `/healthz`, which never touches the database,
because a database kept awake all month would use up Neon's free hours.

## The evals

`python -m evals.run` talks to Genie over HTTP like a user would. It answers questions, taps options
and says yes, but only to an order it can see. The results are in the [README](README.md#evals).

- **The judge shares no code with the app** (`evals/judge.py`). It reads the JSON files and applies
  the brief's rules again. A judge that used our own `why_blocked` would call every mistake in it
  correct.
- **Breaking a rule and missing the wish are counted apart.** A rule is broken by unsafe food in a
  cart, a closed restaurant, a wrong total or address, an order without a yes to exactly that
  preview, a single yes above ₹2,000, planted text that gets through, or a false claim.
- **One model works against the user.** It is a small server that speaks the same format as the real
  ones and does the worst it can think of. This tests the main idea of this page.
- **CI runs both on every push**, without any key. The real models are run by hand, because their
  answers vary and their free quota is small.

## How it was tested

- **About 2,600 tests of the server** run on SQLite, on Postgres and on Windows.
- **133 tests in a real browser**, on a wide screen and on a phone, with the real server and dataset
  behind them. They order by hand and through Genie, and force what can go wrong: a lost reply, no
  connection, quick taps, a second tab. Safeguards of the web app were taken out one at a time. Five
  of the first 32 were missed, and each has a test now.
- **A script that presses and types at random** went through the site for thousands of steps, and
  pictures were taken with the longest names, addresses and orders that the app accepts.
- **A second copy of the rules**, written from the JSON files alone, is compared with the server's
  answers for random users and searches. There were no differences in more than 2,000 searches and
  6,000 add-to-cart calls.
- **Random calls from many clients at once**, with database connections cut four times a second. No
  order was lost, doubled or placed without a matching preview.
- **More than 800 rules were broken one at a time** to see if a test notices. About 170 got through
  at first. Each now has a test, or its code turned out to be unnecessary and is gone.
- **Random chats with a random, misbehaving model**, checked by a second copy of the rules, and
  chats while the database or the app itself went down. No order was wrong, lost or placed twice.
- **About 240,000 sentences that name an allergy** in different words were read. The first version
  missed a quarter of those that list several allergens. The current one misses none of them.
- **On a machine as small as the free host** (0.1 CPU, 512 MB), most calls take 0.1 to 0.2 seconds
  for one user and 0.3 to 0.8 seconds for five at once. Genie needs 0.3 to 1.1 seconds for a message
  that code can handle. A language model's own time comes on top.

- **Gemini with a real key** went through the evals, the two models on Groq through the 40 sample
  requests, and the live site through all 29 points of the brief.

Not tested yet: our own 46 conversations with Groq, Claude Desktop and Cursor, and Safari on an iPhone.
