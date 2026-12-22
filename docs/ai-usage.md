# How AI was used

- **Claude Code** (Claude Opus 5.6) wrote the backend, tests and docs in this repo.
- **Antigravity** read the challenge page, audited the dataset and reviewed the plan.
- **Devang** set the direction, approved the plan and decides what ships.

## Where we did not take the first answer

| Date | Suggestion | What we did, and why |
| --- | --- | --- |
| 22 Dec | A `high_value_confirmed` flag for orders above ₹2,000 | A second confirmation id. A model could set a flag by itself on the first try. |
| 22 Dec | Mount the MCP server the usual way | Antigravity's review warned about the redirect from `/mcp` to `/mcp/`. We answer both directly. |
| 22 Dec | Pass descriptions through and rely on the prompt | Planted sentences are removed first. On `/mcp` the prompt belongs to someone else. |

## What testing caught

- Searching "dosa" returned every dish at a restaurant called Dosa Junction. Dish names now come
  first.
- Neon's default connection string failed in a local copy of its setup
  (`prepared statement does not exist`). Fixed before the first deploy.
- To check the tests themselves, we broke 14 rules one at a time. All 14 were caught.
