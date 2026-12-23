# Plan for what is not built yet

The API, the MCP server, Genie, the evals and the web app are done: see
[ARCHITECTURE.md](../ARCHITECTURE.md). When a part is built, its section moves there.

Devang set the order on 23 December:

1. **The base flows.** Everything a person needs to get from the first visit to a delivered order.
   Done.
2. **Make them foolproof.** Break them in rounds, in a real browser, and fix what breaks. Done.
3. **Extras.** Only then come the features that make it nicer. Next.

## Extras

**First, research and a full plan**, as for an app that stands next to Swiggy and Zomato: every
feature and sub-feature, each user flow and task flow, what every button and option leads to, menus,
ordering, editing an order and reading it back.

Ideas so far, in this order:

| Extra | How | Worth it because |
| --- | --- | --- |
| The same dish side by side at different kitchens, "find something cheaper", a budget meter, words turned into chips | On top of the catalogue | Makes choosing quick |
| Order again, my usual | `why` and past orders are there | Named in the brief as preference memory |
| Hinglish and Hindi | Done by code, and named in the prompt. To be checked with real models | Bonus |
| Time of day | Already part of the ranking | Bonus |
| Voice | The browser's own speech input and output, no key needed | Bonus |
| Plan a meal | People, budget and time in; three complete meals from one kitchen out | Shows budget, allergies and time working together |
| Group orders | Only if there is time left | Bonus, but it touches every rule |

## Order of work

- **23 December:** the web app with its base flows, made foolproof. The research for the extras.
- **24 December:** merge, first deploy, evals with real models. The first extras.
- **25 December:** the last extras, evals on the live site, and fixes.
- **26 December:** README, walkthrough practice, repo public, submit before 11:59 PM.
