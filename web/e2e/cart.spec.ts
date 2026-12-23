/** The cart: how it stands with the budget, what else there is, and a way back after emptying it. */

import { kindOf, rupees } from "../src/ui/format";
import { expect, test } from "./user";

test("what is left of the budget, and what is beyond it", async ({ logIn, page }) => {
  const user = await logIn({ budget: 700 });
  const [dish] = await user.dishes((one) => one.price > 240);
  await user.post("/api/cart", { dish_id: dish!.dish_id, quantity: 2 });
  await page.goto("/cart");
  const { cartPanel } = user;
  await expect(cartPanel).toContainText(`${rupees(700 - 2 * dish!.price)} left of your usual ₹700`);
  await cartPanel.getByRole("button", { name: `One more ${dish!.name}` }).click();
  await expect(cartPanel).toContainText(`${rupees(3 * dish!.price - 700)} over your ₹700 budget`);
  await expect(cartPanel).not.toContainText("left of");
  await expect(cartPanel.getByRole("button", { name: "Review order" })).toBeEnabled();
});

test("no budget, no line", async ({ logIn, page }) => {
  const user = await logIn({ budget: 0 });
  const [dish] = await user.dishes();
  await user.post("/api/cart", { dish_id: dish!.dish_id });
  await page.goto("/cart");
  await expect(user.cartPanel).toContainText("1 portion");
  await expect(user.cartPanel).not.toContainText("your usual");
});

test("emptying the cart can be undone", async ({ logIn, page }) => {
  const user = await logIn();
  const [dish, ...others] = await user.dishes();
  const other = others.find((one) => one.restaurant_id === dish!.restaurant_id)!;
  await user.post("/api/cart", { dish_id: dish!.dish_id, quantity: 3 });
  const before = await user.post("/api/cart", { dish_id: other.dish_id });

  await page.goto("/cart");
  const undo = user.cartPanel.getByRole("button", { name: "Undo" });
  await expect(user.cartPanel).toContainText(rupees(before.total));
  await expect(undo).toHaveCount(0);
  await page.getByRole("button", { name: "Empty the cart" }).press("Enter");
  await expect(user.cartPanel).toContainText("Your cart is empty.");
  await expect(undo).toBeVisible();
  expect((await user.cart()).items).toEqual([]);
  await page.keyboard.press("Tab"); // the focus stayed in the cart
  await expect(undo).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(user.cartPanel).toContainText(rupees(before.total));
  expect((await user.cart()).items).toEqual(before.items);

  // Once there was something else in it, there is nothing to undo.
  await page.getByRole("button", { name: `Remove ${other.name}` }).click();
  for (const left of [2, 1]) {
    await page.getByRole("button", { name: `One less ${dish!.name}` }).click();
    await expect(user.cartPanel.getByRole("status")).toHaveText(String(left));
  }
  await page.getByRole("button", { name: `Remove ${dish!.name}` }).click();
  await expect(user.cartPanel).toContainText("Your cart is empty.");
  await expect(undo).toHaveCount(0);
});

test("more from the same kitchen, within what is left", async ({ logIn, page }) => {
  const user = await logIn({ budget: 500 });
  const [dish, ...others] = await user.dishes();
  await user.post("/api/cart", { dish_id: dish!.dish_id });
  const left = 500 - dish!.price;
  const fitting = others.filter(
    (one) =>
      one.restaurant_id === dish!.restaurant_id &&
      one.price <= left &&
      kindOf(one.name) !== kindOf(dish!.name),
  );
  const kinds = new Set(fitting.map((one) => kindOf(one.name)));

  await page.goto("/cart");
  const more = page.getByRole("region", { name: /^More from/ }).getByRole("listitem");
  await expect(more).toHaveCount(Math.min(6, kinds.size));
  for (const row of await more.all()) {
    const text = (await row.textContent())!;
    expect(fitting.some((one) => text.includes(one.name) && text.includes(rupees(one.price)))).toBe(
      true,
    );
  }
  const name = (await more.first().getByRole("link").textContent())!;
  await more
    .first()
    .getByRole("button", { name: `Add ${name}` })
    .click();
  await expect(user.cartPanel).toContainText(name);
  await expect(more.filter({ hasText: kindOf(name) })).toHaveCount(0);
});

test("a phone shows the total while choosing", async ({ logIn, page, isMobile }) => {
  test.skip(!isMobile, "the cart stands beside the page there");
  const user = await logIn();
  const [dish] = await user.dishes();
  await page.goto(`/restaurants/${dish!.restaurant_id}`);
  const strip = page.getByRole("link", { name: /View cart/ });
  await expect(user.card(dish!)).toBeVisible();
  await expect(strip).toHaveCount(0);
  await user
    .card(dish!)
    .getByRole("button", { name: `Add ${dish!.name}` })
    .click();
  await expect(strip).toContainText(`1 portion, ${rupees(dish!.price)}`);
  // It never covers the last dish of the page.
  await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
  const last = await page.getByRole("article").last().boundingBox();
  const cover = await strip.boundingBox();
  expect(last!.y + last!.height).toBeLessThan(cover!.y);
  await strip.click();
  await expect(page).toHaveURL(/\/cart$/);
  await expect(strip).toHaveCount(0);
});
