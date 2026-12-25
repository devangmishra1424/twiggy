# How AI was used

- **Claude Code** wrote the backend, Genie, the web app, the evals, the tests and these documents, and
  attacked its own work in rounds. It also chose the openly licensed dish photos, checking each one,
  and rendered the lamp, the scooter, the sun, the moon and the clouds in 3D ([PHOTOS.md](PHOTOS.md)).
- **Antigravity** read the challenge page, audited the dataset, reviewed the plan, set up the
  database, tested on Windows and ran the evals with Groq.
- **Devang** set the direction, asked for the design before the code, tries each look, and decides
  what ships.

Every commit made with Claude names it as author or co-author.

## Where the first answer was not taken

| Date | First answer | What was done, and why |
| --- | --- | --- |
| 22 Dec | A `high_value_confirmed` flag for orders above ₹2,000 | Two rounds of preview and yes. A model could set a flag by itself on its first try. |
| 22 Dec | Mount the MCP server the usual way | Antigravity's review warned about the redirect from `/mcp` to `/mcp/`. Both are answered directly. |
| 22 Dec | Remove planted sentences from descriptions | Antigravity asked what happens with a sentence that was never seen. Now the text never leaves the server at all. |
| 23 Dec | `place_order` hands out the second confirmation id for a large order | The brief says ids come from `preview_order`. An assistant that previewed again would also have gone round in circles. |
| 23 Dec | Ask twice for every order over the user's budget | The brief says above ₹2,000. For anything less, one yes to a preview that names the overrun is enough. |
| 23 Dec | Take an unsafe dish out again after a model added it | It is checked before it goes in, so it is never in the cart, not even for a moment. |
| 23 Dec | Build the web app with all of its features in one go | Devang set another order: first the base flows, then make them foolproof, and only then the extras. |
| 24 Dec | A tap on "+" in a shared cart sends the new number | Two people who tapped at the same moment lost a portion. Now the server also learns which number was on the screen, and counts both. |
| 25 Dec | Drawn dishes and a plain look. Genie's list of dishes went away once it picked one | Devang tried the app and found it childish next to real food apps, and the vanishing list frustrating. Real photos, a new design, and the other choices stay under the order. |
| 25 Dec | Photos chosen by their look, one for every dish | A second look found eggplant standing in for chilli paneer, what seemed to be meat on vegetarian dishes and a dabeli for a vada pav. Six were replaced. Three dishes have no true photo in the source and show a drawing. |
| 25 Dec | Those three dishes show drawings | Devang let the search go on to Wikimedia Commons, which asks who is calling: it got the app's address. Its three photos are under CC BY-SA 4.0, so the credits page names each licence. |
| 25 Dec | One look all day, in all weather | Devang asked for an interface that changes with the hour and weather outside, with 3D and transitions, but subtle. The server works out the sun for the city, the app turns dark after sunset, and anyone can preview another hour. |
| 25 Dec | A search field on the page and a separate box for Genie | Devang wanted one. The bar now searches and talks to Genie. |
| 25 Dec | 3D as rendered pictures in the sky: a lamp, a scooter, clouds | Devang meant the live 3D that people share clips of. Now a small city drawn with three.js can be spun, follows the time and weather and shows the order on its way. |
| 25 Dec | README and architecture notes written for engineers | Devang asked for plain words, with each technical word explained and each point of the brief set beside what was done. |
| 25 Dec | An order together needs a dish in the cart first | Devang asked to start one with nothing. The first dish anyone adds picks the restaurant. |

## What testing caught

- A frame-by-frame look at the new transitions showed the whole page sliding when a dish opened, and
  the tab bar drawn over the dish's window. Now only the photo moves there.
- The accessibility check found that the sky button showed the temperature, but its spoken name did
  not say it.

- Searching "dosa" returned every dish at a restaurant called Dosa Junction. Restaurant names are now
  read separately.
- Neon's default connection string failed in a local copy of its setup
  (`prepared statement does not exist`). Fixed before the first deploy.
- About 1,000 odd inputs to every address crashed 28 requests, for example a name with a NUL character
  on Postgres. All of them now get a clear refusal.
- The plain-words reader took "nothing with egg" as a wish for egg, and lost the limit in "not more
  than 300". A grid of 31,000 sentences found the rest of its kind.
- Optional tool inputs were published in a form that Gemini's API refuses. The app's own tests could not see
  that, because the clients they use accept it.
- Antigravity ran the tests on Windows and three files failed to load, because Windows has no list of
  time zones. Fixed, and Windows is now part of the automatic checks.
- "No nuts, soy or egg" was read as "no nuts" in a quarter of 197,000 generated sentences. Now all of
  them are read in full.
- A push with Genie failed in CI, because the tests ran into the app's own limit for messages a minute.
- A new function that answers "is there dairy in it?" also swallowed "I'm allergic to dairy, is it
  safe?" without keeping the allergy. Reading the code again caught it before the commit.
- The evals found one broken rule and three missed wishes on their first run. Reading them also showed
  two mistakes in their own judge. The [README](../README.md#evals-the-numbers) has the list.
- To check the tests themselves, more than 800 rules were broken one at a time. About 180 went
  unnoticed at first, such as a price change between preview and order. Each now has a test. Writing
  one of them showed that a model's translation of "I am eggetarian" could loosen a vegetarian's
  diet.
- A real open model on a test machine invented a dish that no menu has and could not swap a paneer
  dish for something less spicy. Names are now compared with the menus, and code does the swap.
- A script that presses and types at random found that "Review order" right after "+" could still show
  the old amount. The preview now waits for the change.
- The same test of the tests in the web app: five of 32 safeguards could be taken out unnoticed. One
  test was named "a late reply does not undo what was tapped", and no reply was late in it.
- An owner and several friends did random things to one shared cart at the same time. Everybody saw the
  same cart in the end, but "remove the last one" made Genie crash when no dish was on the screen. A
  repeat found more: a dish that a friend added while Genie was thinking counted as Genie's own idea,
  so its next idea could throw it away without a question.
- "Yes" to "Would you like the last one again?" was not understood. The question had buttons, and all
  tests used them.
- "Nobody here eats non-veg" was read as a wish for non-veg food.
- With dishes on the screen, "cancel my order" only closed the dishes, and an order that was on its way
  went on. A small change to what counts as a no had caused it. The tests in the browser found it.
- Going through the brief on the running app showed two gaps that no test had: this log was missing in
  the README, and MCP clients that look for a log-in under `/.well-known` got a web page.
- To check the newest tests, their rules were broken one at a time as well. Writing one of the missing
  tests showed that "just the vada", as the reply to "5 of what?", took everything else out of the
  cart.
- "Remove the upma and add a vada", said right after ordering, cancelled the order and forgot the
  vada when no model answered. Whole conversations tried by hand showed it.
- In an order together with no restaurant yet, a friend who took out the last dish was not always
  told that anyone could pick again: the answer to their own tap and the live update raced. A browser
  test on the phone size found it, and the note now follows either of the two.
- The same way of testing showed that "yes, but only one", as the reply to "Shall I add Medu Vada?",
  changed the dosa that was in the cart already. And "make it 0" left one portion.
- Without a model, "how much is the large upma?" put an upma in the cart. A question now only gets an
  answer. And "remove the large upma" took out the large vada, as it was the only large dish there.
- Right after "I'm allergic to seafood", Genie offered a button "Seafood".
- The evals would have given a real model 40 of 40 even with a wrong key, because the plain rules do the
  work when no model answers. Writing down the steps for the first real run showed it.
- The first run with the real Gemini broke no rule, but reading its conversations helped more than its
  numbers. It offered a dish above a limit that the person had named, and it repeated refusals that the
  app had just given. Going through everyday Hinglish then showed that 24 of 91 lines about an allergy or
  a diet were not read as meant, such as "doodh se pet kharab ho jata hai". Each kind is a test now.
- One of those tests found a hole in the same change: "is it ok? isme nuts nahi" was only answered, and
  the nuts were not noted.
- Two of Gemini's three misses in the evals were mistakes of the tests, not of Gemini. The numbers alone
  would have led to a wrong fix.
- The weather worked in every test and never on the live site. The log there told why: Open-Meteo
  counts requests by address, and free servers on Render share theirs. It comes from MET Norway now.
- A suggestion for mild days showed that "street food" found every restaurant, in the search box, in
  Genie and over MCP. The check of the brief had only tried North Indian. Now it tries every cuisine.
- Whisper on Groq was tried on the live site with silence and seven kinds of noise. Out of a chirp it
  made "Subtitles by the Amara.org community", and was sure of it. So a spoken "yes" only counts if
  several things agree: how loud it was, what Whisper says about noise, and how sure it is of the words.
- After the redesign, the live site showed a ₹272 dosa for "show me options under 250". The model had
  searched again for the person's usual dish, found nothing within the price, and the near matches took
  the place of the dishes that fit. Now they can't, and cards that only come close say so.
