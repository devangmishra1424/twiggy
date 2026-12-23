# Plan for what is not built yet

The backend is done: see [ARCHITECTURE.md](../ARCHITECTURE.md). This page covers Genie, the web app,
the evals and the extras. When a part is built, its section moves to ARCHITECTURE.md.

## Genie, the assistant

`POST /api/chat` takes one message and streams the answer. The conversation is stored in Postgres, so
a reload or a restart of the free host loses nothing.

**One message, step by step**

1. **Code reads it first**, with the same reader as the search box. Allergies said in the chat are
   kept for the whole conversation, whatever the model makes of them.
2. **Clear cases need no model:** a plain "yes" to a preview, "no", "make it two" with one dish in the
   cart, "where is my order", "cancel it".
3. **Everything else goes to the model** with seven of the eight MCP tools, for at most four steps.
   Genie calls them over `/mcp` with the user's own token.
4. **`place_order` is not among the model's tools.** Code calls it, and only when the last thing shown
   was a preview and the user's new message is a clear yes. "Yes, but make it two" is not one.
5. A yes that can't go through leads to a new preview, never to a guess. Code previews again by
   itself when the order is above ₹2,000 (the second round), when the id has expired, and when the
   cart changed in the meantime, for example with the buttons beside the chat.
6. After every `add_to_cart`, code compares the cart's allergens with those said in the chat. If they
   overlap, the dish comes out again and the model is told why.

**When it asks and when it acts**

| Situation | Genie |
| --- | --- |
| A dish, cuisine, restaurant, price, time or spice level is named | Acts |
| Nothing to go on ("something nice") | Asks one short question |
| "Make it two" with an empty cart or several dishes | Asks which one |
| The place doesn't exist, or it isn't clear if a food is wanted or avoided | Asks |
| It has already asked once about this request | Acts, and says what it assumed |
| Before any order | Shows the preview and waits for a yes. Above ₹2,000, twice |

The signals come from code (the notes in tool replies), and the model writes the question.

**Models.** One small HTTP client for any OpenAI-compatible API, and a chain of free models: Gemini
Flash-Lite first, then models on Groq. If one is out of quota or slow, the next one takes over. If all
fail, Genie still searches, fills the cart and orders with the plain-words reader alone. So the live
site keeps working until 31 January, whatever the free quotas do.

**What the user sees while it works:** each tool call as it starts and ends, with its time; then dish
cards, the cart or the preview; then the text. Cards are drawn from tool replies, never from what
the model writes, so a made-up dish or price can't appear on one.

## Web app

**First, on Devang's word:** a full plan of features and flows, as for an app that stands next to
Swiggy and Zomato. It starts with research into how such apps work, and ends in a complete list:
every feature and sub-feature, each user flow and task flow, what every button and option leads to,
menus, ordering, editing an order and reading it back. What follows here is only a sketch.

React, Vite and TypeScript with Tailwind, built into static files that the same server sends out.

**Start.** One click enters as a demo user, such as "Vegetarian with a peanut allergy, Bengaluru".
Signing up is three questions with pictures to tap (where, what do you eat, what to avoid and spend),
not a form.

**Explore.** Everything a person can order, laid out by dish and not by restaurant.

- Search in plain words. The words turn into chips ("under ₹300", "no peanut") that can be removed.
- Filters, all live: cuisine, veg, egg or non-veg, Jain, price range over a small price chart, spice
  0 to 5, delivery time, rating, and allergens. Those in the profile are locked.
- Sorting: for you, price, fastest, rating, spice.
- Shelves: for you (with the reason on each dish), your usual, quickest now, under ₹150.
- "12 dishes hidden, because they contain peanut" can be opened. It shows that the rules work.

**Dish.** The same dish at different kitchens, sizes and prices side by side, with what it contains.

**Cart.** Always in view: a budget meter, the allergens in the cart, the delivery time and "find
something cheaper".

**Confirm.** One card with everything that matters and one button. Above ₹2,000 a second card
follows.

**Track.** A timeline that moves by itself, and a cancel button until the food leaves the kitchen.

**Genie** is docked beside all of this, and both sides share one cart.

Live updates are read with `fetch`, because the browser's `EventSource` can't send the user's token.

It has to work on a phone, with a keyboard and with a screen reader. The dataset has no photos,
portion sizes or add-ons, and we don't invent any. The look comes from layout, type and our own
drawings of the 46 dishes.

## Evals

- All 40 sample requests run end to end against any address, so also against the live site.
- A separate judge decides what passed. It reads the JSON files itself and shares no code with the
  app, so a mistake in our rules can't hide.
- It reports task success, broken rules, tool calls, time and cost, and writes the table for the
  README.
- One more run uses an "obedient" fake model that does whatever planted text says. No rule may break.

## Extras, in this order

| Extra | How | Worth it because |
| --- | --- | --- |
| Tool trace, live tracking, past orders | Mostly there: `why`, "my usual" and `/live` exist | Named in the brief |
| Hinglish | The reader knows it. Genie answers in the language it was asked in | Bonus |
| Time of day | Already part of the ranking | Bonus |
| Voice | The browser's own speech input and output, no key needed | Bonus |
| Plan a meal | People, budget and time in; three complete meals from one kitchen out | Shows budget, allergies and time working together |
| Group orders | Only if there is time left | Bonus, but it touches every rule |

## Order of work

- **23 December:** merge the backend, first deploy, Genie's loop.
- **24 December:** Genie finished, web app from start to cart.
- **25 December:** confirm, tracking, extras, evals on the live site and fixes.
- **26 December:** README, walkthrough practice, repo public, submit before 11:59 PM.
