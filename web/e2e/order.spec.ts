/** From an empty cart to food at the door. */

import { expect, test } from "./user";

test("fill the cart, order, and follow the order to the door", async ({ logIn, page }) => {
  const user = await logIn();
  const dish = (await user.dishes()).toSorted((a, b) => a.eta_minutes - b.eta_minutes)[0]!;
  await page.goto(`/restaurants/${dish.restaurant_id}`);
  await user
    .card(dish)
    .getByRole("button", { name: `Add ${dish.name}` })
    .click();
  await user
    .card(dish)
    .getByRole("button", { name: `One more ${dish.name}` })
    .click();
  await expect(user.card(dish).getByRole("status")).toHaveText("2");

  await user.open("Cart");
  await expect(user.cartPanel).toContainText(`₹${(2 * dish.price).toLocaleString("en-IN")}`);
  await page.getByRole("button", { name: "Review order" }).click();
  const review = page.getByRole("dialog", { name: "Your order" });
  await expect(review).toContainText(`2 x ${dish.name}`);
  await expect(review).toContainText("City centre, Bengaluru");
  expect(await user.orders()).toEqual([]); // a look orders nothing
  await review.getByRole("button", { name: /^Place order for/ }).click();

  await expect(page).toHaveURL(/\/orders\/ORD-/);
  await expect(page.getByRole("heading", { level: 1 })).toContainText("to go");
  await expect(page.getByText("Enjoy your meal!")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole("button", { name: "Cancel order" })).toHaveCount(0);

  await page.getByRole("link", { name: "All orders" }).click();
  await expect(page.getByRole("main")).toContainText("Delivered");
  await expect(page.getByRole("main")).toContainText(`2 x ${dish.name}`);
  expect(await user.orders()).toHaveLength(1);
  await user.open("Cart");
  await expect(user.cartPanel).toContainText("Your cart is empty.");
});

test("cancel an order", async ({ logIn, page }) => {
  const user = await logIn();
  const [dish] = await user.dishes((one) => one.eta_minutes > 40);
  await user.post("/api/cart", { dish_id: dish!.dish_id });
  const { confirmation_id } = await user.post("/api/orders/preview");
  const { order_id } = await user.post("/api/orders", { confirmation_id });

  await page.goto(`/orders/${order_id}`);
  await page.getByRole("button", { name: "Cancel order" }).click();
  await page.getByRole("button", { name: "Keep it" }).click();
  await page.getByRole("button", { name: "Cancel order" }).click();
  await page.getByRole("button", { name: "Yes, cancel it" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("This order was cancelled");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  expect((await user.orders())[0]!.status).toBe("CANCELLED");
});

test("an order above ₹2,000 takes two looks and two yes", async ({ logIn, page }) => {
  const user = await logIn({ budget: 1500 });
  const [dish] = await user.dishes((one) => one.price > 300);
  await user.post("/api/cart", { dish_id: dish!.dish_id, quantity: 7 });
  const total = `₹${(7 * dish!.price).toLocaleString("en-IN")}`;

  await page.goto("/cart");
  await expect(page.getByRole("main")).toContainText("over your ₹1,500 budget");
  await page.getByRole("button", { name: "Review order" }).first().click();
  await expect(page.getByRole("dialog")).toContainText("over your usual budget");
  await page.getByRole("button", { name: `Place order for ${total}` }).click();
  const sure = page.getByRole("dialog", { name: "Are you sure?" });
  await expect(sure).toContainText("Nothing is ordered yet.");
  expect(await user.orders()).toEqual([]);
  await sure.getByRole("button", { name: `Yes, order for ${total}` }).click();
  await expect(page).toHaveURL(/\/orders\/ORD-/);
  expect(await user.orders()).toHaveLength(1);
});

test("a dish from another restaurant asks before it empties the cart", async ({
  logIn,
  page,
  expected,
}) => {
  expected.push(/409/);
  const user = await logIn();
  const [first, ...others] = await user.dishes();
  const second = others.find((dish) => dish.restaurant_id !== first!.restaurant_id)!;
  await user.post("/api/cart", { dish_id: first!.dish_id });

  await page.goto(`/restaurants/${second.restaurant_id}`);
  const add = user.card(second).getByRole("button", { name: `Add ${second.name}` });
  await add.click();
  await page.getByRole("button", { name: "Keep my cart" }).click();
  expect((await user.cart()).items[0]!.dish_id).toBe(first!.dish_id);
  await add.click();
  await page.getByRole("button", { name: "Empty it and add this" }).click();
  await expect(user.card(second).getByRole("status")).toHaveText("1");
  const inCart = async () => (await user.cart()).items.map((line) => line.dish_id);
  await expect.poll(inCart).toEqual([second.dish_id]);
});

test("many quick taps end at the right number", async ({ logIn, page }) => {
  const user = await logIn();
  const [dish] = await user.dishes();
  let calls = 0;
  await page.route("/api/cart", async (route) => {
    if (route.request().method() === "POST") calls += 1;
    await page.waitForTimeout(300);
    await route.fallback();
  });
  await page.goto(`/restaurants/${dish!.restaurant_id}`);
  await user.card(dish!).getByRole("button", { name: "Add" }).click();
  const more = user.card(dish!).getByRole("button", { name: "One more" });
  for (let i = 0; i < 6; i++) await more.click({ delay: 0 });
  await user.card(dish!).getByRole("button", { name: "One less" }).click();
  const shown = user.card(dish!).getByRole("status");
  await expect(shown).toHaveText("6", { timeout: 300 }); // long before the server knows
  await expect.poll(async () => (await user.cart()).items[0]?.quantity).toBe(6);
  await page.waitForTimeout(500);
  await expect(shown).toHaveText("6");
  expect(calls).toBeLessThan(8); // a number that was already outdated is not even sent
});

test("change and empty the cart", async ({ logIn, page }) => {
  const user = await logIn();
  const [dish] = await user.dishes();
  await user.post("/api/cart", { dish_id: dish!.dish_id, quantity: 2 });
  await page.goto("/cart");
  const main = page.getByRole("main");
  await main.getByRole("button", { name: `One less ${dish!.name}` }).click();
  await main.getByRole("button", { name: `Remove ${dish!.name}` }).click();
  await expect(main).toContainText("Your cart is empty.");

  await user.post("/api/cart", { dish_id: dish!.dish_id, quantity: 2 });
  await page.reload();
  await main.getByRole("button", { name: "Empty the cart" }).click();
  await expect(main).toContainText("Your cart is empty.");
  await expect.poll(async () => (await user.cart()).items).toEqual([]);
});

test("someone else's order can't be seen", async ({ logIn, page, expected }) => {
  expected.push(/404/);
  await logIn();
  await page.goto("/orders/ORD-00000000");
  await expect(page.getByRole("main")).toContainText("You have no order with id 'ORD-00000000'.");
});
