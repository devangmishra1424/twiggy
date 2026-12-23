# Twiggy Genie

Order food from any AI assistant. Twiggy has three parts, served by one app:

- **Commerce API** (`/api`): accounts, restaurants, carts and orders.
- **MCP server** (`/mcp`): the same actions as eight tools for Claude, Cursor or any MCP client.
- **Genie**: our own chat assistant, which uses that same MCP server.

How it works and why: [ARCHITECTURE.md](ARCHITECTURE.md). What comes next:
[docs/PLAN.md](docs/PLAN.md).

## Run it

You need Python 3.11 or newer. There is no database to set up: without `DATABASE_URL` the app uses
a local SQLite file.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs to try the API. The one setting you may need is `DATABASE_URL`; copy
`.env.example` to `.env` to set it.

```bash
pytest           # all tests, on SQLite
ruff check .     # lint
```

To run the tests on Postgres, set `TEST_DATABASE_URL` first. Use a separate database, because the
tests write their own menus and users into it.

## Get a test user

```bash
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}'
```

This makes a new user with that profile and returns `{"token": "..."}`. Use the token for both
`/api` and `/mcp`.

- `diet` is `veg`, `jain`, `eggetarian` or `nonveg`.
- `allergens` are `dairy`, `gluten`, `soy`, `peanut`, `tree_nut`, `egg` and `shellfish`.
- `city` is `Bengaluru`, `Mumbai`, `Delhi`, `Hyderabad`, `Pune` or `Chennai`.
- `budget` is the usual budget for one order, in rupees. It can be left out.

## The tools

| Tool | What it does |
| --- | --- |
| `search_restaurants` | Finds open restaurants with dishes this user can eat, from plain words or filters |
| `get_menu` | One restaurant's menu, with what this user can't have listed apart |
| `add_to_cart` | Adds a dish, sets a quantity or removes it |
| `view_cart` | The cart, its total, its allergens and whether it is over the budget |
| `preview_order` | Checks everything and returns a `confirmation_id`, valid for ten minutes |
| `place_order` | Orders, but only with that id. Above ₹2,000 it asks for a second preview and yes first |
| `track_order` | Status and minutes left. The demo clock runs five times faster than real time |
| `cancel_order` | Works until the food leaves the kitchen |

A refusal is a normal tool error with a code and a sentence that says what to do next, such as
`ALLERGEN_BLOCKED` or `CONFIRMATION_EXPIRED`. In the REST API it looks like
`{"error": {"code": "...", "message": "..."}}`.

## Connect an assistant

**MCP Inspector**

```bash
npx @modelcontextprotocol/inspector --cli http://localhost:8000/mcp --transport http \
  --header "Authorization: Bearer YOUR_TOKEN" --method tools/list
```

**Cursor** (`~/.cursor/mcp.json`)

```json
{
  "mcpServers": {
    "twiggy": {
      "url": "http://localhost:8000/mcp",
      "headers": { "Authorization": "Bearer YOUR_TOKEN" }
    }
  }
}
```

**Claude Desktop** (`claude_desktop_config.json`) uses the `mcp-remote` bridge to send the token:

```json
{
  "mcpServers": {
    "twiggy": {
      "command": "npx",
      "args": ["-y", "mcp-remote", "http://localhost:8000/mcp", "--allow-http",
               "--header", "Authorization:${TWIGGY_AUTH}"],
      "env": { "TWIGGY_AUTH": "Bearer YOUR_TOKEN" }
    }
  }
}
```

For a hosted `https://` address, leave out `--allow-http`.

## Status

| Part | State |
| --- | --- |
| M1 Accounts and profile | Done |
| M2 Commerce API | Done |
| M3 MCP server | Done; tested with MCP Inspector, `mcp-remote` and FastMCP's client |
| M4 Genie assistant | Planned |
| M5 Guardrails in code | Done for the API and MCP |
| M6 Evals | Planned |
| Web app | Planned; the API for it is done, with live order tracking |
| Live site | Not deployed yet |

How AI tools were used: [docs/ai-usage.md](docs/ai-usage.md).
