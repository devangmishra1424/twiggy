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

test("a Hinglish request in the bar goes to Genie with Enter", async ({ logIn, page }) => {
  const user = await logIn();
  await page.goto("/");
  const bar = page.getByLabel("Search for food, or ask Genie");
  await bar.fill("koi masala dosa bhejo");
  await bar.press("Enter");
  await user.said("koi masala dosa bhejo");
  await expect(await user.answer()).toContainText("Masala Dosa");
  expect(page.url()).not.toContain("q=");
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
  await expect.poll(async () => (await user.answer()).innerText()).toBe(offer);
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

test("the ideas in an empty chat all lead to food", async ({ logIn, page }) => {
  const user = await logIn({ diet: "veg", allergens: ["peanut"], budget: 400 });
  await page.goto("/genie");
  const ideas = user.chat.getByRole("button");
  await expect(ideas.last()).toHaveText("Surprise me");
  for (const idea of await ideas.allInnerTexts()) {
    await ideas.getByText(idea, { exact: true }).click();
    await user.said(idea);
    const answer = await user.answer();
    await expect(answer.getByRole("button").first()).toBeVisible(); // to order or to choose
    await expect(answer).toContainText("₹");
    await page.getByRole("button", { name: "New chat" }).click();
    await expect(ideas.last()).toHaveText("Surprise me");
  }
});

test("after the first order there is a usual one", async ({ logIn, page }) => {
  const user = await logIn();
  await page.goto("/genie");
  await expect(user.chat.getByRole("button", { name: "Surprise me" })).toBeVisible();
  await expect(user.chat.getByRole("button", { name: "My usual" })).toHaveCount(0);
  await user.say("idli please");
  await user.answer();
  await user.say("yes");
  await expect(await user.answer()).toContainText("is placed");
  await page.getByRole("button", { name: "New chat" }).click();
  await user.chat.getByRole("button", { name: "My usual" }).click();
  await user.said("My usual");
  await expect(await user.answer()).toContainText("Idli Sambar");
});

test("the quick changes follow the cart", async ({ logIn, page }) => {
  const user = await logIn();
  await page.goto("/genie");
  const change = async (name: string) => {
    await (await user.answer()).getByRole("button", { name, exact: true }).click();
    await user.said(name);
    await user.answer();
    return (await user.cart()).items;
  };
  const changes = async () =>
    (await user.answer()).getByRole("group", { name: "Change the order" }).getByRole("button");

  const [chilli] = await user.dishes(
    (dish) => dish.name.startsWith("Chilli Paneer (") && dish.spice_level === 5,
  );
  await user.say(`a ${chilli!.name}`);
  await user.answer();
  const [first] = (await user.cart()).items;
  await expect(await changes()).toHaveText([
    "Make it two",
    ...(first!.spice_level > 1 ? ["Make it less spicy"] : []),
    "Something cheaper",
    "Something else",
  ]);

  const [two] = await change("Make it two");
  expect(two).toMatchObject({ dish_id: first!.dish_id, quantity: 2 });
  await expect((await changes()).filter({ hasText: "Make it two" })).toHaveCount(0);

  const [milder, ...rest] = await change("Make it less spicy");
  expect(rest).toEqual([]);
  expect(milder!.quantity).toBe(2);
  expect(milder!.spice_level).toBeLessThan(first!.spice_level);

  await change("Something else"); // shows other dishes, and the cart waits for the choice
  expect((await user.cart()).items).toEqual([milder]);
  await (
    await user.answer()
  )
    .getByRole("button", { name: /^Choose/ })
    .nth(1)
    .click();
  await expect(await user.answer()).toContainText("Shall I place this order?");
  const [other, ...more] = (await user.cart()).items;
  expect(more).toEqual([]);
  expect(other).toMatchObject({ quantity: 2 });
  expect(other!.dish_id).not.toBe(milder!.dish_id);
});

test("the second question above ₹2,000 offers a yes and a no only", async ({ logIn, page }) => {
  const user = await logIn({ budget: 5000 });
  const [dish] = await user.dishes((one) => one.price >= 300);
  await user.post("/api/cart", { dish_id: dish!.dish_id, quantity: 7 });
  await page.goto("/genie");
  await user.say("place the order");
  await (await user.answer()).getByRole("button", { name: /^Yes/ }).click();
  await user.said("Yes");
  const second = await user.answer();
  await expect(second.getByRole("button", { name: /^Yes/ })).toBeVisible();
  await expect(second.getByRole("group", { name: "Change the order" })).toHaveCount(0);
  expect(await user.orders()).toEqual([]);
});
