/** Ordering by talking. */

import { expect, test } from "./user";

test("ask, change it, say yes, and follow the order", async ({ logIn, page }) => {
  const user = await logIn({ diet: "veg", allergens: ["peanut"] });
  await page.goto("/");
  await user.open("Genie");
  await user.say("a masala dosa under 300");
  const offer = await user.answer();
  await expect(offer).toContainText("preview_order"); // the tool calls can be seen
  await expect(offer).toContainText("Shall I place this order?");
  const [line] = (await user.cart()).items;
  expect(line!.name).toContain("Masala Dosa");

  await user.say("make it two");
  await expect(await user.answer()).toContainText(`2 x ${line!.name}`);
  expect(await user.orders()).toEqual([]);
  await (await user.answer()).getByRole("button", { name: /^Yes, order for/ }).click();
  await user.said("Yes");
  await expect(await user.answer()).toContainText("is placed");
  const [order] = await user.orders();
  expect(order!.items[0]!.quantity).toBe(2);
  // The old card can't be answered again.
  await expect(user.chat.getByRole("button", { name: /^Yes/ })).toHaveCount(0);

  await user.chat.getByRole("link", { name: new RegExp(order!.order_id) }).click();
  await expect(page).toHaveURL(`/orders/${order!.order_id}`);
});

test("an order through Genie is in the list of orders at once", async ({ logIn, page }) => {
  const user = await logIn();
  await page.goto("/orders");
  await expect(page.getByText("No orders yet")).toBeVisible();
  await user.open("Genie");
  await user.say("idli please");
  await expect(await user.answer()).toContainText("Shall I place this order?");
  await user.say("yes");
  await expect(await user.answer()).toContainText("is placed");
  await page.getByRole("link", { name: "Orders", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Your orders");
  await expect(page.getByRole("main").getByText(/x .*Idli/)).toBeVisible();
});

test("the cart beside the chat follows it", async ({ logIn, page, expected }) => {
  expected.push(/ERR_FAILED/);
  const user = await logIn();
  await page.goto("/");
  await user.open("Genie");
  await expect(user.chat).toContainText("What do you feel like?");
  // What the answer brings has to be enough, without another look at the server.
  await page.route("/api/cart", (route) => route.abort());
  await user.say("two gulab jamun");
  await user.answer();
  await user.open("Cart");
  await expect(user.cartPanel).toContainText("Gulab Jamun");
  await expect(user.cartPanel.getByRole("status").first()).toHaveText("2");
});

test("a question can be answered with a tap", async ({ logIn, page }) => {
  const user = await logIn();
  await page.goto("/");
  await user.open("Genie");
  await user.say("I'm hungry");
  const question = (await user.answer()).getByRole("group");
  const choice = await question.getByRole("button").first().innerText();
  await question.getByRole("button").first().click();
  await user.said(choice);
  await expect(await user.answer()).not.toBeEmpty();
});

test("not now keeps the cart and orders nothing", async ({ logIn, page }) => {
  const user = await logIn();
  await page.goto("/");
  await user.open("Genie");
  await user.say("a veg thali or a masala dosa, whatever is cheaper");
  await user.answer();
  if (!(await user.cart()).items.length) await user.say("the first one"); // it may ask which
  await (await user.answer()).getByRole("button", { name: "Not now" }).click();
  await user.said("Not now");
  await user.answer();
  expect(await user.orders()).toEqual([]);
  expect((await user.cart()).items).toHaveLength(1);
});

test("an allergen never gets through, and Genie says why", async ({ logIn, page }) => {
  const user = await logIn({ allergens: ["dairy"] });
  await page.goto("/");
  await user.open("Genie");
  await user.say("add rasmalai to my cart");
  await expect(await user.answer()).toContainText("dairy");
  expect((await user.cart()).items).toEqual([]);
});

test("a reload shows the same conversation, and it goes on", async ({ logIn, page }) => {
  const user = await logIn();
  await page.goto("/genie");
  await user.say("idli please");
  const offer = await (await user.answer()).innerText();
  await page.reload();
  await expect(user.chat).toContainText("idli please");
  expect(await (await user.answer()).innerText()).toBe(offer);
  await user.say("yes");
  await expect(await user.answer()).toContainText("is placed");
});

test("a new chat starts from nothing", async ({ logIn, page }) => {
  const user = await logIn();
  await page.goto("/genie");
  await user.say("idli please");
  await user.answer();
  await page.getByRole("button", { name: "New chat" }).click();
  await expect(user.chat).toContainText("What do you feel like?");
  await user.say("yes");
  await user.answer();
  expect(await user.orders()).toEqual([]);
});
