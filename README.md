# Twiggy Genie

Order food from any AI assistant. Twiggy has three parts, served by one app:

- **Commerce API** (`/api`): accounts, restaurants, carts and orders.
- **MCP server** (`/mcp`): the same actions as eight tools for Claude, Cursor or any MCP client.
- **Genie**: our own chat assistant, which uses that same MCP server.

How it works and why: [ARCHITECTURE.md](ARCHITECTURE.md).

## Run it

You need Python 3.11 or newer. There is no database to set up: without `DATABASE_URL` the app uses
a local SQLite file.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs to try the API.

```bash
pytest           # all tests, on SQLite
ruff check .     # lint
```

To run the tests on Postgres, set `TEST_DATABASE_URL` first.

## Get a test user

```bash
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}'
```

This makes a new user with that profile and returns `{"token": "..."}`. Use the token for both
`/api` and `/mcp`. `diet` is `veg`, `jain`, `eggetarian` or `nonveg`. Allergens are `dairy`,
`gluten`, `soy`, `peanut`, `tree_nut`, `egg` and `shellfish`.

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
| M4 Genie assistant | Not started |
| M5 Guardrails in code | Done for the API and MCP |
| M6 Evals | Not started |
| Live site | Not deployed yet |

How AI tools were used: [docs/ai-usage.md](docs/ai-usage.md).
