# Features

What a person can do in Twiggy, what every button leads to, and what comes next. It is planned as if
Twiggy stood next to Swiggy and Zomato in the app store.

**State:** "done" works and has a test. "Next" is planned, in the order at the end.

## What others do, and what we take from it

Read through web search on 23 December. The pages themselves could not be opened from the build
machine, so these points rest on the search engine's summaries.

| Where | What we found | What we make of it |
| --- | --- | --- |
| [Baymard's benchmark of eight food delivery sites, 2026](https://baymard.com/research-articles/food-delivery-and-takeout-ux-benchmark-2026) | No way from the home page to past orders. No support for dietary needs at any point where people decide | "Order again" on the home page. Diet and allergies at every step, from the card to the last look |
| [Baymard's survey of 1,113 people, 2026](https://baymard.com/research-articles/food-delivery-and-takeout-quantitative-ux-insights-2026) | Unexpected fees put people off most. It recommends reordering from the home page and the cart | One price from the card to the order. "Order again" on both pages |
| [A study of Swiggy's cart](https://medium.com/@ajaykumar.jai1111/swiggy-adding-cart-comparision-feature-60c96874c119) | People can't compare the same dish at different restaurants, and change their order several times | The same dish side by side |
| [A review of the design of Zomato and Swiggy](https://uxplanet.org/zomato-delivery-and-swiggy-a-heuristic-evaluation-6242de5f0037) | The order of a list is not explained. The cart disappears when you leave a restaurant | Every suggestion says why it is there. The cart is always in sight |
| Swiggy's [allergen filter](https://www.newsbytesapp.com/news/science/food-allergy-here-s-how-you-can-filter-food-on-swiggy/story), Zomato's [Veg Mode](https://www.newsbytesapp.com/news/science/how-to-activate-veg-only-mode-on-zomato/story) | A setting that has to be found and switched on | Part of the profile, always on, and checked on the server |
| [Group orders at Swiggy and Zomato](https://yourstory.com/2024/08/zomato-swiggy-unveil-group-ordering-feature) | One person shares a link, everyone adds food on their own phone, and the first person pays | The same, with everyone's allergies counted |
| [Ask DoorDash](https://techcrunch.com/2026/06/11/doordashs-new-ai-chatbot-lets-you-order-with-prompts-and-photos/) | A chat next to the search box. It fills a cart by diet, budget, group size or past orders, and listens | Genie beside every page. A meal for a group within one budget. Voice |
| [Swiggy inside ChatGPT and Claude](https://www.swiggy.com/corporate/press-release/swiggy-now-lets-you-order-food-dineout-and-shop-on-instamart-directly-inside-chatgpt-and-claude/) | The cart can be filled from another assistant | Our MCP server does that, and holds the last word on the order |

## Come in

| What people see | What it leads to | Fine points | State |
| --- | --- | --- | --- |
| Four people to try: "Start as Asha" | A private account with their taste and a few past orders, on the home page | Each click makes a new one, so nobody meets someone else's cart | done |
| Sign up, log in | The page they wanted to see | Wrong fields say what is wrong. One message for a wrong email or password | done |
| A login that ended | The start page, with the reason | The address stays, so logging in leads back to it | done |

## Decide what to eat

| What people see | What it leads to | Fine points | State |
| --- | --- | --- | --- |
| Search in own words | The dishes that fit, and how the words were read | "spicy veg under 300" works here and in Genie alike. Nothing found: why, and the closest | done |
| Suggestions while typing | A dish, a cuisine or a restaurant, one tap away, and "Ask Genie" with the same words | Works with the arrow keys. Only what this person can have | done |
| "What's on your mind?": round photos of the dishes | A search for that dish, one tap | Only dishes that this person can have, one cuisine after the other | done |
| Cuisines among the quick filters | Only this kitchen. Several can be on | Only those that have something for this person | done |
| Filters: price, spice, time, rating, veg or egg or non-veg, Jain | The list reacts at once | Kept in the address: back button, reload and a shared link work. One button clears them | done |
| Sort: for you, cheapest, fastest, best rated | The same dishes in another order | "For you" weighs past orders, rating, time, budget and the hour | done |
| Why a dish is suggested: "Ordered before", "Good for dinner" | Says it on the card, also on Genie's cards | One reason, the strongest that the card doesn't show anyway | done |
| By restaurant | Restaurants with photos of their dishes, and how many fit. "Ask Genie" about one | Closed ones come last and can be read | done |
| "38 dishes hidden" | What was left out, and for which reason | With a way to the profile | done |
| Order again | Past orders on the home page and beside an empty cart. One tap opens the last look | Each meal once, the newest first, and only what this person can have now | done |
| An order on its way | A line on top of the home page that follows it to the door | Stays until the page is left, so nothing jumps under a finger | done |
| "It's raining in Bengaluru, 21°. Hot and crispy for the rain" | Food for this weather and this hour, in the search box and in Genie | Every idea finds something that this person can have. Without a weather service only the hour counts, and nobody waits for it | done |
| "Something crispy", "warm and filling", "for this weather" | Dishes that are like that, by their names | What no dish here is like is said, and hides nothing | done |
| Plan a meal, on its own page or in Genie: "plan a dinner for four, two don't eat meat" | People, budget, time, and what someone at the table can't eat. Whole meals come back, and one tap puts one into the cart | Each from one kitchen, with a dish for everyone and some variety, within the budget and in time | done |

## Look at a dish

| What people see | What it leads to | Fine points | State |
| --- | --- | --- | --- |
| The card: photo, price, rating, minutes, spice, allergens, veg mark | "Add", which turns into fewer and more | The number follows the finger | done |
| "Why this?" on a card | In place: when it arrives, cooking and road, when the kitchen closes, how hot, what it contains, the price against the usual budget | Made from the menu, nothing guessed | done |
| "Compare" on up to three cards | Side by side: price, time, rating, spice, allergens, with the cheapest, the fastest and the best rated marked | A bar keeps them while browsing | done |
| The name or the picture, also in the cart and on Genie's cards | A window with everything about the dish, in words | It has its own address, so the back button closes it and a link can be shared | done |
| "Masala Dosa elsewhere" | The best one of every other kitchen, and what is different: "₹57 less, 24 min sooner, but rated lower" | Only open ones, and only what this person can have. Other sizes at the same place, too, if one is better in some way | done |
| "More from here" | Other dishes of the same restaurant, with "+" | Other kinds, not other sizes. They fit into one order | done |
| A dish that isn't allowed | The reason instead of "Add" | "Not for you: contains peanut" | done |

## Fill the cart and change it

| What people see | What it leads to | Fine points | State |
| --- | --- | --- | --- |
| Fewer, more, empty | The cart, on every page | One cart for the buttons, Genie and other assistants. After five quick taps only the newest number is sent | done |
| "Your cart is empty. Undo" | The cart as it was | Stays until something else is in the cart, so nobody has to hurry | done |
| A dish from another restaurant | "Start a new cart?" | An order comes from one restaurant | done |
| The usual budget | A line that fills up: "₹152 left of your usual ₹400", or by how much it is over | A note, never an obstacle | done |
| "More from Biryani Express 31" | Other dishes from the same kitchen, with "+" | Other kinds than those in the cart, and within what is left of the budget. Rice and bread first, next to a curry | done |
| On a phone: "2 portions, ₹248. View cart" | The cart | Stands above the page while choosing, so the total is always in sight | done |
| Add more | The menu of this restaurant | | done |

## Order

| What people see | What it leads to | Fine points | State |
| --- | --- | --- | --- |
| Review order | Everything read back: dishes, total, allergens, address, time | Made by the server at this moment | done |
| Place order | The order, and its live page | Works once for exactly this order. Pressed twice: one order | done |
| Above ₹2,000 | The same again, with "Are you sure?" | Two looks and two yes | done |
| "Change", next to the address | The profile, where the address is | Afterwards it takes a new look and a new yes | done |
| Something changed since | The order as it is now, and the question again | Price, closing time, cart, address, ten minutes | done |

## After ordering

| What people see | What it leads to | Fine points | State |
| --- | --- | --- | --- |
| The road from the kitchen to the door | A scooter that leaves when the food does, and moves by itself | The connection breaks: it goes on by itself | done |
| Cancel | One question, then it is cancelled | Until the food leaves the kitchen | done |
| Change it | One question, then the order is cancelled and its dishes are back in the cart | Both or neither. Until the food leaves the kitchen | done |
| Order again | The same dishes in the cart, and the last look | Today's prices. What can't be had any more is left out and named. Another cart: asks first | done |
| All orders | Each with its state | | done |

## Talk to Genie

| What people see | What it leads to | Fine points | State |
| --- | --- | --- | --- |
| "I feel like…" | An answer word by word, with every tool call in sight | Goes on while someone looks at a menu, and after a reload | done |
| Dishes as photo cards, different dishes first. With a wish, Genie puts the best one in the cart and asks | The others stay below the question, the chosen one marked "In your order", and "+" swaps to another | Only the newest cards. Ones that only come close say so. The yes never scrolls out of sight | done |
| A question with answers | Tap or type | At most one question at a time | done |
| The order as a card | "Yes" orders it. "Not now" keeps the cart | Only code reads the yes, never a model | done |
| Quick changes under the order: "Make it two", "Make it less spicy", "Something cheaper", "Something else" | The changed order. "Something else" shows other dishes, and the chosen one takes the place of the old one | Only those that make sense for it. A cheaper dish stays as mild as the last one | done |
| Ideas to start with | "My usual", and what suits the hour and the budget | Different for everyone. Each one finds something that this person can order now | done |
| Microphone | Speak instead of typing, in English or Hindi. The words appear while they are spoken, and a pause sends them | Chrome, Edge and Safari turn speech into words themselves. For others, such as Firefox, the page records it and Whisper on Groq writes it down; the page says so. A "yes" by voice counts like a typed one, and unsure words wait for a look | done |
| "Read answers aloud" | The answer, the dishes with their prices and the question at the end | On by itself for someone who speaks, off for someone who types | done |
| "For me and two friends", "with my wife and son" | Three portions each time | Also "hum do log" and "both of us" | done |
| "The same again", "reorder", "wahi dobara" | The last order in the cart, with the question | Right after an answer about an order, it means that one | done |
| "Take the rice out, make the dal large and add a raita" | All three, one after the other, and then the order once | If two dishes fit, one question. Each answer to tap holds the whole message | done |
| "Not the first one", "the second one is too spicy", "something cheaper", while cards are shown | The cards that are left, or others that are cheaper or milder | "Make it cheaper" is about the cart, and "remove the second one" too | done |
| "Does the masala dosa have nuts?", "how much is the large vada?" | The answer from the menus, with a card for each dish that suits them | A question never fills the cart. Also for dishes that they haven't seen yet | done |
| "You choose", "surprise me" | The best card. After a "no", something that they haven't seen yet | Within the limits they named. Nothing is ordered without a yes | done |
| "I'm allergic to it" | "What are you allergic to?", with what the menu lists for this dish | Holds for the rest of the chat. A dish in the cart that breaks it comes out after a yes | done |
| "Share my cart", "who wants what?", "everyone is done" | The link as a card, how many are done, the order | Names are only on the cards, as no model may read what a stranger has typed | done |
| Hindi and Hinglish | Understood and answered | | done |

## Order together

| What people see | What it leads to | Fine points | State |
| --- | --- | --- | --- |
| "Order together", in the cart, empty or not, and on a restaurant's page | A table with a free seat, and a link to send, to copy or to scan | Works for an hour, or until the order is placed. Asking again keeps the same link for another hour | done |
| The link, on a friend's phone | The menu of this restaurant, after a name and what they can't eat. No account | Shows no address, budget or email. The owner isn't told what a friend can't eat, and the other way round | done |
| A link from an empty cart, before anyone has picked | The restaurants of the owner's city with pictures, each with its menu. The first dish anyone adds picks one for everyone | Only places with something for this friend. With the last dish taken out, anyone can pick again | done |
| "+" on a dish | It lands in the one cart, with their name | It has to fit the friend and the owner. Two people who tap at the same moment both count | done |
| "For me, too", on what others take | The same dish once more | Only if it fits this friend | done |
| "I'm done" or "Nothing for me" | The owner sees who is still choosing | Can be taken back | done |
| The owner's cart | Who gets what, live | The owner can change every dish, take a friend off the list and close the link | done |
| The owner orders | Everyone sees that it is on its way, and follows it to the door | Whatever a friend changes after the last look needs a new look | done |

## The sky outside

| What people see | What it leads to | Fine points | State |
| --- | --- | --- | --- |
| The sky of their city behind the greeting and on the first page: sun or moon on its way, clouds, rain, stars, roofs | The whole app takes its colours from it, and turns dark after sunset | Sunrise and sunset are worked out for the city, the weather comes from MET Norway. Without it, a clear sky | done |
| A 3D city behind the greeting and at "Explore in 3D": their home, and the restaurants around it with their names, lit and rained on as it is outside | A tap on a building shows the place and leads to its menu | Without WebGL, the sky stays as before. Reduced motion draws it still | done |
| An order on its way, on its page, the home page and in the city | A rider on the road from the kitchen to their door | At the pace of the order's timeline | done |
| The same weather over the whole page: clouds and fog behind, rain, lightning, birds, evening dust and falling stars in front | | Nothing of it takes a tap. Whoever asks for less motion gets a still page | done |
| The switch in the header | Light or dark, whatever the sun does, with colours for every weather in both | The browser remembers it. "Auto" leaves it to the sun again | done |
| The weather sign in the header | The sky in words, and a look at sunrise, midday, golden hour, dusk, night, fog, rain or a storm | The browser remembers it. "As it is outside" goes back | done |
| A page, a dish, the cart | Pages glide, a dish's photo grows into its window, an added dish flies to the cart, which hops | Not for those who ask their system for less motion | done |
| A new order | Marigold petals fall once | Also for an order that Genie places | done |
| Genie at work | Smoke rises from the lamp | | done |

## Left out on purpose

| Feature | Why |
| --- | --- |
| Reviews, portion sizes, calories, health scores | The dataset has none, and we don't invent facts about food. Photos are the exception, and say what they are: see [PHOTOS.md](PHOTOS.md) |
| Coupons, tips, delivery fees, payment | Not in the brief. The price on the card is the price of the order |
| Notes to the kitchen, such as "no peanuts please" | Nobody would read them. Promising it could harm someone |
| One order from several restaurants, delivery for later | The contract of `/mcp` has one restaurant and one time |
| A map with a driver | There is no driver. The road shows what the server really knows |

## Order of building

1. **Come back:** order again, change an order, the order on its way. Done.
2. **Choose:** the window of a dish, the same dish elsewhere, reasons, suggestions while typing. Done.
3. **Cart:** the budget as a line, more from the same kitchen, undo. Done.
4. **Genie:** quick changes, personal ideas, voice. Done.
5. **Plan a meal,** the weather. Done.
6. **Order together.** Done.

Each one gets its tests, and then the same rounds of breaking and fixing as the base flows.
