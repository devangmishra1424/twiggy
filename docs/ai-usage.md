# How AI was used

- **Claude Code** wrote the backend, the tests and these documents, and attacked its own work in ten
  rounds.
- **Antigravity** read the challenge page, audited the dataset and reviewed the plan.
- **Devang** set the direction, asked for the design before the code, and decides what ships.

## Where we did not take the first answer

| Date | First answer | What we did, and why |
| --- | --- | --- |
| 22 Dec | A `high_value_confirmed` flag for orders above ₹2,000 | Two rounds of preview and yes. A model could set a flag by itself on its first try. |
| 22 Dec | Mount the MCP server the usual way | Antigravity's review warned about the redirect from `/mcp` to `/mcp/`. We answer both directly. |
| 22 Dec | Remove planted sentences from descriptions | Antigravity asked what happens with a sentence we have not seen. Now the text never leaves the server at all. |
| 23 Dec | `place_order` hands out the second confirmation id for a large order | The brief says ids come from `preview_order`. An assistant that previewed again would also have gone round in circles. |
| 23 Dec | Ask twice for every order over the user's budget | The brief says above ₹2,000. For anything less, one yes to a preview that names the overrun is enough. |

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
- To check the tests themselves, we broke 44 rules one at a time. Six went unnoticed at first, such as
  a price change between preview and order. Each now has a test.
