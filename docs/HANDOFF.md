# Handoff

Shared notes for the people and agents working on this repo. Update this file when you hand over.

## How we work

- Claude pushes to `claude/great-gauss-jwr4dn`.
- Antigravity checks that branch on the real setup, merges it into `main` **without squashing**, and
  deploys `main`.
- Nothing goes to `main` before Devang agrees.
- Keys and connection strings never go in git, in chat or in this file.
- Whoever did the work is named in the commit. Commits made with Claude carry a `Co-Authored-By`
  line.

## State on 24 December

**Done:** M1 to M6 on the server, the web app, and all six extras of [FEATURES.md](FEATURES.md): order
again and change an order, the window of a dish, the budget line, voice, meals for several people,
the weather, and a cart that friends add to. About 2,500 server tests pass on SQLite, Postgres and
Windows, and 124 browser tests pass on a wide screen and on a phone. In the evals, the plain rules
solve all 86 conversations, and a model that works against the user breaks no rule. `python -m
evals.brief` goes through 29 points of the challenge's brief on the running app, and all of them hold.

**Online for a first look:** https://twiggy-ddhz.onrender.com, the Render service `twiggy`. It runs this
branch with a throwaway SQLite file, so every push to this branch and every restart empties it. A
commit with `[skip deploy]` in its message changes nothing there. `python -m evals.brief --url` found
all 27 points in order. Only the weather is missing.

**Not done:** a run with Gemini and Groq, a lasting database for the live site, and everything that
needs a real phone. The plan is in [PLAN.md](PLAN.md).

## Next for Antigravity

[CHECKLIST.md](CHECKLIST.md) is compared with the full text of the challenge's page. What is left is
setup, and Antigravity does all of it. Devang only signs in where a page asks for it.

- **Secrets.** These are the address of the database and the two keys. The keys go into the local
  `.env` and into Render, the address only into Render. None of them goes into a chat, a commit, a log
  or a screenshot.
- **Money.** Everything runs on free plans. If a page asks for a card, stop and ask Devang.
- **Code.** Leave it to Claude, so that two agents never change the same file. If a step fails, note
  the exact message and go on with the next step that doesn't need it.

The commands are for PowerShell, in the folder of the repo.

1. **Merge.** `main` has this branch up to `ef4dac9`. Merge the commits after it the same way, with a
   merge commit, and push. If the local `twiggy.db` comes from an older version of this branch, delete
   it. The server makes a new one.

2. **Database.** Neon's own tool creates it. The first command opens a browser to sign in:

   ```powershell
   npx -y neonctl login
   npx -y neonctl projects create --name twiggy --region-id aws-ap-southeast-1 --no-secrets
   ```

   Note the id of the project for step 4. The region is Singapore, like our server's, and can't be
   changed later. If the tool asks for an organization, `npx -y neonctl orgs list` shows the id for
   `--org-id`.

3. **Keys.** Create a free one for [Gemini](https://aistudio.google.com/apikey) and one for
   [Groq](https://console.groq.com/keys), and put both into the local `.env`. `DATABASE_URL` stays empty
   there, so that nothing local works on the live data. Then ask each model one question:

   ```powershell
   .venv\Scripts\python -m evals.run --keys
   ```

   All four should answer. If Google refuses its new key, create another one, because some fail for no
   visible reason. One provider alone is enough to go on.

4. **Render.** In the service `twiggy`, under Environment, replace the value of `DATABASE_URL` with the
   address of the database. This copies it without showing it:

   ```powershell
   npx -y neonctl connection-string --project-id THE_ID | Set-Clipboard
   ```

   Add `GEMINI_API_KEY` and `GROQ_API_KEY`, and choose "Save, rebuild, and deploy". Don't import the
   whole `.env`, because its `DATABASE_URL` is empty. Don't create a Blueprint, because that would be a
   second service with another address.

5. **Check the live site.** `/healthz` shows `{"status":"ok"}`. Log in as `asha@example.com` and order
   with Genie, in a sentence of your own. After that, Render's log names Genie's models, and no line
   says that one of them "rests". Then restart the service, and see that the order is still there.

6. **Uptime monitor** on `https://twiggy-ddhz.onrender.com/healthz`, every 10 minutes, for example with
   UptimeRobot. A free service on Render falls asleep after 15 minutes without visitors. All free
   services of an account share 750 hours a month, and Twiggy alone needs up to 744. So no other one
   should be busy.

7. **Evals with the real models,** one run after the other. Not on 26 December, because they use up the
   same free quota as the live site:

   ```powershell
   .venv\Scripts\python -m evals.run gemini:gemini-3.5-flash-lite --per-minute 10
   .venv\Scripts\python -m evals.run "groq:openai/gpt-oss-120b,groq:openai/gpt-oss-20b" --sample --per-minute 2
   ```

   They take about half an hour and about an hour, because of the limits a minute. If a quota runs out,
   the run ends by itself and keeps what it has. Commit the new files in `evals/results/`, even if the
   numbers are bad. They hold every conversation, so that is where the next fixes come from.

8. **A real assistant.** Antigravity can be one itself. Get a test token from the live address, as in
   the [README](../README.md#get-a-test-user), and add this to Antigravity's own MCP settings, outside
   the repo:

   ```json
   {
     "mcpServers": {
       "twiggy": {
         "serverUrl": "https://twiggy-ddhz.onrender.com/mcp",
         "headers": { "Authorization": "Bearer THE_TOKEN" }
       }
     }
   }
   ```

   Then order "something spicy under ₹300 that arrives in 30 minutes, no peanuts, I'm vegetarian". It
   should show the order, and wait for Devang's yes before it calls `place_order`.

9. **Results.** Fill in this table and push it to `main`. Claude reads it there.

   | Step | What happened |
   | --- | --- |
   | Database | |
   | Keys, and the free limits that both consoles show: requests a minute, requests a day, tokens | |
   | Render, and the order after a restart | |
   | Uptime monitor | |
   | Evals with real models | |
   | A real assistant | |

The service on Render follows this branch, so that a fix can be tried at once. After the last merge,
its branch has to change to `main` under Settings.

## Next for Claude

1. Weather and voice. Devang wants both to work on the live site, and we talk about them first. The
   weather needs a look at Render's log ("No weather: ..."), and the voice a try on a real phone,
   Android and iPhone.
2. Fix what the runs with real models show.
3. Practise the walkthrough with Devang.

## Good to know

- The web app needs Node 22 or newer. After each pull, run `npm ci && npm run build` in `web`. The
  Python server then sends out the new files. Docker and Render do this by themselves.
- To change a menu, edit `data/` and restart. The server keeps menus in memory.
- A shared cart tells its open pages about changes from the memory of the one server process. Don't
  start a second one (`--workers 2`), or those pages will be late.
- Any Postgres works as the database. We take Neon, because it wakes up by itself. Supabase pauses a
  free project after a quiet week, and our `/healthz` doesn't touch the database.
- There are no migrations. New tables appear by themselves, but a changed column needs a manual step
  or an empty database.
- `GENIE_MODELS` changes the order of the models without a new version. An empty value means plain
  rules only.
- If a model's quota runs out, Genie takes the next one, then plain rules. "Model calls per task" in
  the eval table shows if that happened.
- Limits by address: 300 test tokens, 60 chat messages (`CHAT_MESSAGES_PER_MINUTE`) and 20 log-ins a
  minute.
- The five design points that were open before the build are settled in
  [ARCHITECTURE.md](../ARCHITECTURE.md).
