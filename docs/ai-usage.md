# How AI was used

- **Claude Code** wrote the backend, Genie, the web app, the evals, the tests and these documents, and
  attacked its own work in rounds.
- **Antigravity** read the challenge page, audited the dataset, reviewed the plan and tested on
  Windows.
- **Devang** set the direction, asked for the design before the code, and decides what ships.

Every commit made with Claude names it as author or co-author.

## Where we did not take the first answer

| Date | First answer | What we did, and why |
| --- | --- | --- |
| 22 Dec | A `high_value_confirmed` flag for orders above ₹2,000 | Two rounds of preview and yes. A model could set a flag by itself on its first try. |
| 22 Dec | Mount the MCP server the usual way | Antigravity's review warned about the redirect from `/mcp` to `/mcp/`. We answer both directly. |
| 22 Dec | Remove planted sentences from descriptions | Antigravity asked what happens with a sentence we have not seen. Now the text never leaves the server at all. |
| 23 Dec | `place_order` hands out the second confirmation id for a large order | The brief says ids come from `preview_order`. An assistant that previewed again would also have gone round in circles. |
| 23 Dec | Ask twice for every order over the user's budget | The brief says above ₹2,000. For anything less, one yes to a preview that names the overrun is enough. |
| 23 Dec | Take an unsafe dish out again after a model added it | It is checked before it goes in, so it is never in the cart, not even for a moment. |

## What testing caught

- Searching "dosa" returned every dish at a restaurant called Dosa Junction. Restaurant names are now
  read separately.
- Neon's default connection string failed in a local copy of its setup
  (`prepared statement does not exist`). Fixed before the first deploy.
- About 1,000 odd inputs to every address crashed 28 requests, for example a name with a NUL character
  on Postgres. All of them now get a clear refusal.
- The plain-words reader took "nothing with egg" as a wish for egg, and lost the limit in "not more
  than 300". A grid of 31,000 sentences found the rest of its kind.
- Optional tool inputs were published in a form that Gemini's API refuses. Our own tests could not see
  that, because the clients they use accept it.
- Antigravity ran the tests on Windows and three files failed to load, because Windows has no list of
  time zones. Fixed, and Windows is now part of the automatic checks.
- "No nuts, soy or egg" was read as "no nuts" in a quarter of 197,000 generated sentences. Now all of
  them are read in full.
- A push with Genie failed in CI, because the tests ran into our own limit for messages a minute.
- A new function that answers "is there dairy in it?" also swallowed "I'm allergic to dairy, is it
  safe?" without keeping the allergy. Reading the code again caught it before the commit.
- The evals found one broken rule and three missed wishes on their first run. Reading them also showed
  two mistakes in their own judge. The [README](../README.md#what-the-evals-caught) has the list.
- To check the tests themselves, we broke more than 280 rules one at a time. Close to 90 went
  unnoticed at first, such as a price change between preview and order. Each now has a test. Writing
  one of them showed that a model's translation of "I am eggetarian" could loosen a vegetarian's
  diet.
- A real open model on a test machine invented a dish that no menu has and could not swap a paneer
  dish for something less spicy. Names are now compared with the menus, and code does the swap.
- A script that presses and types at random found that "Review order" right after "+" could still show
  the old amount. The preview now waits for the change.
- The same test of the tests in the web app: five of 32 safeguards could be taken out unnoticed. One
  test was named "a late reply does not undo what was tapped", and no reply was late in it.
