/** Ordering together: one cart, its owner, and friends who come through a link on their own phones. */

import type { Locator, Page } from "@playwright/test";

import type { CatalogueDish } from "../src/api/types";
import { rupees } from "../src/ui/format";
import { findings } from "./findings";
import { expect, test as base, watch, type User } from "./user";

/** An open restaurant in Bengaluru whose dishes contain dairy, gluten, both, or nothing. */
const VARIED = "R049";

/** The screen of a friend, who has no account. */
const test = base.extend<{ friend: Page }>({
  friend: async ({ browser, expected }, use) => {
    const context = await browser.newContext();
    const page = await context.newPage();
    const check = watch(page, expected);
    await use(page);
    await check();
    await context.close();
  },
});

/** A menu can have two dishes with the same name and the same price. */
const looks = (dish: CatalogueDish) => `${dish.name} ${dish.price}`;

/** A cart with something in it, and the address of its link. Others on the same menu come along. */
async function share(user: User, where: (dish: CatalogueDish) => boolean = () => true) {
  const [dish] = await user.dishes(where);
  await user.post("/api/cart", { dish_id: dish!.dish_id });
  const { code } = await user.post("/api/together", {});
  const menu = await user.dishes((one) => one.restaurant_id === dish!.restaurant_id);
  const others = menu.filter(
    (one) =>
      one.name !== dish!.name && menu.filter((other) => looks(other) === looks(one)).length === 1,
  );
  return { link: `/together/${code}`, dish: dish!, others };
}

async function join(friend: Page, link: string, name: string) {
  await friend.goto(link);
  await friend.getByLabel("Your name").fill(name);
  await friend.getByRole("button", { name: "Join and see the menu" }).click();
  await expect(friend.getByRole("heading", { level: 1 })).toHaveText("Eating with Eval");
}

const card = (page: Page, dish: CatalogueDish) =>
  page.getByRole("article", { name: `${dish.name}, ${rupees(dish.price)}`, exact: true });
const add = (page: Page, dish: CatalogueDish) =>
  card(page, dish)
    .getByRole("button", { name: `Add ${dish.name}` })
    .click();
/** Someone's place at the long leaf. */
const place = (within: Page | Locator, name: string) =>
  within.getByRole("list", { name: "Who takes what" }).locator("> li").filter({ hasText: name });
const bar = (friend: Page) => friend.getByRole("region", { name: "Your part" });

test("friends add to one cart, and one of them orders", async ({ logIn, page, friend }) => {
  const user = await logIn();
  const [dish, ...more] = await user.dishes();
  const other = more.find(
    (one) => one.restaurant_id === dish!.restaurant_id && one.name !== dish!.name,
  )!;
  await user.post("/api/cart", { dish_id: dish!.dish_id });
  await page.goto("/cart");
  await user.cartPanel.getByRole("button", { name: "Order together" }).click();
  const window = page.getByRole("dialog", { name: "Order together" });
  const link = await window.getByText(/\/together\//).innerText();
  await expect(window.getByRole("img", { name: "QR code of the link" })).toBeVisible();

  await join(friend, link, "Priya");
  await expect(page.getByText("Priya has joined.")).toBeVisible();
  await expect(place(window, "Priya")).toContainText("Nothing yet");
  await add(friend, other);
  await expect(bar(friend)).toContainText(`${rupees(other.price)}1 portion for you`);
  await expect(place(window, "Priya")).toContainText(other.name);
  await window.getByRole("button", { name: "Close", exact: true }).click();

  // The cart itself says for whom something is.
  await expect(user.cartPanel).toContainText("Priya is choosing");
  await expect(user.cartPanel).toContainText(`${other.name}For Priya`);
  await bar(friend).getByRole("button", { name: "I'm done" }).click();
  await expect(bar(friend)).toContainText("done");
  await expect(user.cartPanel).toContainText("Everyone is done");
  await expect(page.getByText("Everyone is done. You can order now.")).toBeVisible();

  await user.cartPanel.getByRole("button", { name: "Review order" }).click();
  const order = page.getByRole("dialog", { name: "Your order" });
  await expect(order).toContainText(`1 x ${other.name}For Priya`);
  const total = rupees(dish!.price + other.price);
  await order.getByRole("button", { name: `Place order for ${total}` }).click();

  await expect(friend.getByText("Eval has ordered from")).toBeVisible();
  await expect(friend.getByRole("heading", { level: 1 })).toHaveText(/to go|Any moment now/);
  await expect(friend.getByRole("region", { name: "Your part" })).toHaveCount(0); // too late
  await expect(friend.getByText(`Of ${total} in all`)).toBeVisible();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(/to go|Any moment now/);
  await expect(place(page, "Priya")).toContainText(other.name);
  await expect(place(page, "You")).toContainText(dish!.name);
});

test("what a friend adds in the last moment is seen before it is ordered", async ({
  logIn,
  page,
  friend,
}) => {
  const user = await logIn();
  const { link, dish, others } = await share(user);
  const [other] = others;
  await join(friend, link, "Priya");
  await expect(card(friend, other!)).toBeVisible();
  await page.goto("/cart");
  await user.cartPanel.getByRole("button", { name: "Review order" }).click();
  const order = page.getByRole("dialog", { name: "Your order" });
  await expect(order.getByRole("button", { name: /Place order/ })).toContainText(
    rupees(dish.price),
  );
  await expect(order).not.toContainText("has just changed");

  await add(friend, other!);
  await expect(order).toContainText("Your cart has just changed.");
  const total = dish.price + other!.price;
  await order.getByRole("button", { name: `Place order for ${rupees(total)}` }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(/to go|Any moment now/);
  expect((await user.orders())[0]!.total).toBe(total);
});

test("two people tap at the same time, and nothing is lost", async ({ logIn, page, friend }) => {
  const user = await logIn();
  const { link, dish } = await share(user);
  await join(friend, link, "Priya");
  await expect(card(friend, dish)).toBeVisible();
  await page.goto("/cart");
  const more = (screen: Page | Locator) =>
    screen.getByRole("button", { name: `One more ${dish.name}` });

  await place(friend, "Eval")
    .getByRole("button", { name: `${dish.name} for me, too` })
    .click();
  await expect(user.cartPanel).toContainText("1 for you and 1 for Priya");
  await Promise.all([
    more(user.cartPanel).click({ clickCount: 3, delay: 40 }),
    more(card(friend, dish)).click({ clickCount: 2, delay: 40 }),
  ]);
  await expect(user.cartPanel).toContainText("4 for you and 3 for Priya");
  await expect(place(friend, "Eval")).toContainText(`4 x ${dish.name}`);
  await expect(place(friend, "You")).toContainText(`3 x ${dish.name}`);
  expect((await user.cart()).items[0]!.quantity).toBe(7);
});

test("nobody learns what someone else can't eat", async ({ logIn, page, friend }) => {
  const user = await logIn({ allergens: ["dairy"] });
  const { link } = await share(user, (dish) => dish.restaurant_id === VARIED);
  const { dishes } = await user.get<{ dishes: CatalogueDish[] }>("/api/catalogue");
  const menu = dishes.filter((dish) => dish.restaurant_id === VARIED);
  const withDairy = menu.find((dish) => dish.allergens.includes("dairy"))!;
  const withGluten = menu.find(
    (dish) => dish.allergens.includes("gluten") && !dish.allergens.includes("dairy"),
  )!;

  await friend.goto(link);
  await friend.getByLabel("Your name").fill("Priya");
  await friend.getByRole("button", { name: "Gluten" }).click();
  await friend.getByRole("button", { name: "Join and see the menu" }).click();
  await friend.getByText(/dishes not for you/).click();
  await expect(card(friend, withDairy)).toContainText("it can't be part of Eval's order");
  await expect(card(friend, withDairy)).not.toContainText("dairy");
  await expect(card(friend, withGluten)).toContainText("contains gluten");
  await expect(card(friend, withGluten).getByRole("button")).toHaveCount(0);

  await page.goto("/cart");
  await user.cartPanel.getByRole("button", { name: /Priya is choosing/ }).click();
  await expect(page.getByRole("dialog", { name: "Order together" })).not.toContainText(/gluten/i);
});

test("an allergy that comes to mind late", async ({ logIn, friend }) => {
  const user = await logIn();
  const { link, others } = await share(user, (dish) => dish.restaurant_id === VARIED);
  const [safe, unsafe] = ["", "dairy"].map((allergen) =>
    others.find((dish) => (allergen ? dish.allergens.includes(allergen) : !dish.allergens.length)),
  );
  await join(friend, link, "Priya");
  await add(friend, safe!);
  await add(friend, unsafe!);
  await expect(bar(friend)).toContainText("2 portions for you");
  await friend.getByRole("button", { name: /^Priya Change/ }).click();
  const about = friend.getByRole("dialog", { name: "About you" });
  await about.getByRole("button", { name: "Dairy" }).click();
  await about.getByRole("button", { name: "Save" }).click();
  await expect(about).toHaveCount(0);
  await expect(friend.getByText(`Taken out, because you can't have it: `)).toContainText(
    unsafe!.name,
  );
  await expect(bar(friend)).toContainText("1 portion for you");
  await expect(card(friend, unsafe!)).toHaveCount(0);
  await friend.getByText(/dishes not for you/).click();
  await expect(card(friend, unsafe!)).toContainText("contains dairy");
  expect((await user.cart()).items.map((line) => line.dish_id)).not.toContain(unsafe!.dish_id);
});

test("closing the link, and opening it again", async ({ logIn, page, friend }) => {
  const user = await logIn();
  const { link, others } = await share(user);
  await join(friend, link, "Priya");
  await add(friend, others[0]!);
  await expect(bar(friend)).toContainText("1 portion for you");
  await page.goto("/cart");
  await user.cartPanel.getByRole("button", { name: /Priya is choosing/ }).click();
  const window = page.getByRole("dialog", { name: "Order together" });
  await window.getByRole("button", { name: "Close the link now" }).click();
  await expect(window).toContainText("What your friends have chosen is still in the cart.");

  await expect(friend.getByText("The link is closed. Eval can open it again")).toBeVisible();
  await expect(friend.getByRole("button", { name: /^(Add|One more)/ })).toHaveCount(0);
  await expect(friend.getByRole("heading", { name: "Your part" })).toBeVisible();
  const another = await friend.context().browser()!.newContext();
  const late = await another.newPage();
  await late.goto(link);
  await expect(late.getByRole("heading", { name: "The link is closed" })).toBeVisible();

  await window.getByRole("button", { name: "Open it for another hour" }).click();
  await expect(window.getByRole("button", { name: "Copy the link" })).toBeVisible();
  await expect(bar(friend)).toContainText("1 portion for you");
  await late.getByRole("button", { name: "Look again" }).click();
  await expect(late.getByLabel("Your name")).toBeVisible();
  await another.close();
});

test("someone is taken off the list, and joins again", async ({
  logIn,
  page,
  friend,
  expected,
}) => {
  expected.push(/401/); // the friend's token has ended
  const user = await logIn();
  const { link, dish, others } = await share(user);
  await join(friend, link, "Priya");
  await add(friend, others[0]!);
  await expect(bar(friend)).toContainText("1 portion for you");
  await page.goto("/cart");
  await user.cartPanel.getByRole("button", { name: /Priya is choosing/ }).click();
  const window = page.getByRole("dialog", { name: "Order together" });
  await window.getByRole("button", { name: "Take Priya off the list" }).click();
  await expect(window).toContainText("1 portion will leave the cart, too.");
  await window.getByRole("button", { name: "Yes, take off" }).click();
  await expect(place(window, "Priya")).toHaveCount(0);

  await expect(friend.getByText("You are not on the list any more.")).toBeVisible();
  expect((await user.cart()).items.map((line) => line.dish_id)).toEqual([dish.dish_id]);
  await expect(friend.getByLabel("Your name")).toHaveValue("Priya"); // still known here
  await friend.getByRole("button", { name: "Join and see the menu" }).click();
  await expect(bar(friend)).toContainText("Nothing chosen yet");
});

test("leaving takes one's dishes along", async ({ logIn, friend }) => {
  const user = await logIn();
  const { link, dish, others } = await share(user);
  await join(friend, link, "Priya");
  await add(friend, others[0]!);
  await expect(bar(friend)).toContainText("1 portion for you");
  await friend.reload(); // the browser knows who they are
  await expect(bar(friend)).toContainText("1 portion for you");
  await friend.getByRole("button", { name: "Leave this order" }).click();
  await friend.getByRole("button", { name: "Yes, leave" }).click();
  await expect(friend.getByRole("button", { name: "Join and see the menu" })).toBeVisible();
  await expect(friend.getByText("You are not on the list any more.")).toHaveCount(0);
  expect((await user.cart()).items.map((line) => line.dish_id)).toEqual([dish.dish_id]);
});

test("friends first, and then the food", async ({ logIn, page, friend }) => {
  const user = await logIn();
  const [dish] = await user.dishes((one) => one.restaurant_id === "R001");
  await page.goto("/restaurants/R001");
  await page.getByRole("button", { name: "Order together" }).click();
  const window = page.getByRole("dialog", { name: "Order together" });
  const link = await window.getByText(/\/together\//).innerText();
  await window.getByRole("button", { name: "Close", exact: true }).click();
  await join(friend, link, "Priya");
  await add(friend, dish!);
  await expect(bar(friend)).toContainText("1 portion for you"); // the server has it
  await user.open("Cart");
  await expect(user.cartPanel).toContainText(`${dish!.name}For Priya`);
});

test("the owner changes to another restaurant", async ({ logIn, friend }) => {
  const user = await logIn();
  const { link, dish } = await share(user);
  const [elsewhere] = await user.dishes((one) => one.restaurant_id !== dish.restaurant_id);
  await join(friend, link, "Priya");
  await add(friend, dish);
  await expect(bar(friend)).toContainText("1 portion for you");
  await user.post("/api/cart", { dish_id: elsewhere!.dish_id, start_new_cart: true });
  await expect(
    friend.getByText(/^Eval is ordering from .* now\. Please choose again\.$/),
  ).toBeVisible();
  await expect(card(friend, elsewhere!)).toBeVisible();
  await expect(bar(friend)).toContainText("Nothing chosen yet");
});

test("links and names that don't work", async ({ logIn, friend, expected }) => {
  expected.push(/404/, /409/);
  await friend.goto("/together/not-a-link");
  await expect(friend.getByRole("heading", { name: "This link doesn't work" })).toBeVisible();

  const { link } = await share(await logIn());
  await friend.goto(link);
  await friend.getByLabel("Your name").fill("eval");
  await friend.getByRole("button", { name: "Join and see the menu" }).click();
  await expect(friend.getByRole("alert")).toContainText("There is a eval here already.");
});

test("a tap that doesn't reach the server is taken back", async ({ logIn, friend, expected }) => {
  expected.push(/ERR_FAILED/);
  const { link, others } = await share(await logIn());
  await join(friend, link, "Priya");
  await expect(card(friend, others[0]!)).toBeVisible();
  await friend.route("/api/friend/cart", (route) => route.abort());
  await add(friend, others[0]!);
  await expect(friend.getByText("I can't reach Twiggy.")).toBeVisible();
  await expect(card(friend, others[0]!).getByRole("button", { name: /^Add/ })).toBeVisible();
  await expect(bar(friend)).toContainText("Nothing chosen yet");
});

test("everyone can use what friends see, and what the owner sees of them", async ({
  logIn,
  page,
  friend,
}) => {
  const user = await logIn();
  const { link, others } = await share(user, (dish) => dish.restaurant_id === VARIED);
  await friend.goto(link);
  await expect(friend.getByLabel("Your name")).toBeVisible();
  expect(await findings(friend)).toEqual([]);

  await join(friend, link, "Priya");
  await add(friend, others[0]!);
  await add(friend, others[1]!);
  await expect(bar(friend)).toContainText("2 portions for you");
  expect(await findings(friend)).toEqual([]);
  await bar(friend).getByRole("button", { name: "Show what you have chosen" }).click();
  await expect(friend.getByRole("dialog", { name: "What you have chosen" })).toBeVisible();
  expect(await findings(friend)).toEqual([]);
  await friend.keyboard.press("Escape");
  await friend.getByRole("button", { name: /^Priya Change/ }).click();
  await expect(friend.getByRole("dialog", { name: "About you" })).toBeVisible();
  expect(await findings(friend)).toEqual([]);
  await friend.keyboard.press("Escape");

  await page.goto("/cart");
  await user.cartPanel.getByRole("button", { name: /Priya is choosing/ }).click();
  await expect(page.getByRole("img", { name: "QR code of the link" })).toBeVisible();
  expect(await findings(page)).toEqual([]);

  const { confirmation_id } = await user.post("/api/orders/preview");
  const { order } = await user.post("/api/orders", { confirmation_id });
  await expect(friend.getByRole("heading", { name: "Your part" })).toBeVisible();
  expect(await findings(friend)).toEqual([]);
  await page.goto(`/orders/${order.order_id}`);
  await expect(page.getByRole("heading", { name: "Who gets what" })).toBeVisible();
  expect(await findings(page)).toEqual([]);
});

test("Genie makes the link, and knows who wants what", async ({ logIn, page, friend }) => {
  const user = await logIn();
  const [dish, ...more] = await user.dishes();
  const other = more.find(
    (one) => one.restaurant_id === dish!.restaurant_id && one.name !== dish!.name,
  )!;
  await user.post("/api/cart", { dish_id: dish!.dish_id });
  await page.goto("/genie");
  await user.say("share my cart with my friends");
  const link = await user.chat.getByText(/\/together\//).innerText();
  await expect(user.chat).toContainText("Nobody has joined yet");
  expect(await findings(page)).toEqual([]);

  await join(friend, link, "Priya");
  await expect(user.chat).toContainText("Priya is choosing"); // on the card that is there already
  await add(friend, other);
  await expect(user.chat.getByRole("list", { name: "Who takes what" })).toContainText(
    `Priya 1 x ${other.name}`,
  );
  await bar(friend).getByRole("button", { name: "I'm done" }).click();
  await user.say("is everyone done?");
  await expect(user.chat).toContainText("Your friend is done.");
  await expect(user.chat).toContainText(`1 x ${other.name}For Priya`);
  await expect(user.chat.getByText(/\/together\//)).toHaveCount(0); // that card has done its work
  await user.chat.getByRole("button", { name: /^Yes, order for/ }).click();
  await expect(friend.getByText("Eval has ordered from")).toBeVisible();
});

test("an order can start before anyone has picked a restaurant", async ({
  logIn,
  page,
  friend,
}) => {
  const user = await logIn();
  await page.goto("/cart");
  await user.cartPanel.getByRole("button", { name: "Order together" }).click();
  const window = page.getByRole("dialog", { name: "Order together" });
  await expect(window).toContainText("Any restaurant");
  await expect(window.getByRole("button", { name: "Choose your food" })).toBeVisible();
  await expect(window.getByRole("button", { name: "Invite a friend" })).toBeVisible();
  expect(await findings(page)).toEqual([]);
  const link = await window.getByText(/\/together\//).innerText();

  await friend.goto(link);
  await friend.getByLabel("Your name").fill("Priya");
  await friend.getByRole("button", { name: "Join and see restaurants" }).click();
  await expect(friend.getByRole("heading", { name: "Where shall we eat?" })).toBeVisible();
  expect(await findings(friend)).toEqual([]);
  const places = friend.getByRole("region", { name: "Restaurants" }).getByRole("button");
  const name = await places.first().locator("strong").innerText();
  await places.first().click();
  await expect(friend.getByRole("button", { name: "All restaurants" })).toBeVisible();
  const first = friend.getByRole("article").first();
  await first.getByRole("button", { name: /^Add / }).click();

  // The first dish picks the restaurant, for everyone.
  await expect(friend.getByText(`You picked ${name} for everyone.`)).toBeVisible();
  await expect(friend.getByRole("button", { name: "All restaurants" })).toHaveCount(0);
  await expect(page.getByText(`Priya picked ${name}.`)).toBeVisible();
  await expect(window).toContainText(name);
  await expect(window.getByRole("button", { name: /^Review order/ })).toBeVisible();
  await window.getByRole("button", { name: "Close", exact: true }).click();
  await expect(user.cartPanel).toContainText(name);
  await expect(user.cartPanel).toContainText("For Priya");

  // With nothing left, anyone can pick again.
  await first.getByRole("button", { name: /^Remove / }).click();
  await expect(friend.getByText("anyone can pick the restaurant again")).toBeVisible();
  await expect(friend.getByRole("button", { name: "All restaurants" })).toBeVisible();
  await friend.getByRole("button", { name: "All restaurants" }).click();
  await expect(places.nth(1)).toBeVisible();
});

test("a restaurant's page has the one button for ordering together", async ({ logIn, page }) => {
  await logIn();
  await page.goto("/restaurants/R001");
  await expect(page.getByRole("button", { name: "Order together" })).toHaveCount(1);
  await page.getByRole("button", { name: "Order together" }).click();
  const window = page.getByRole("dialog", { name: "Order together" });
  await expect(window).not.toContainText("Any restaurant");
});
