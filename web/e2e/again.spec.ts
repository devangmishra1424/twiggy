/** Coming back: the order on its way, the same again, and a change of mind. */

import type { CatalogueDish } from "../src/api/types";
import { kindOf } from "../src/ui/format";
import { expect, test, type User } from "./user";

/** An order from the past, or one that has just been placed. */
async function order(user: User, ...dishes: CatalogueDish[]): Promise<string> {
  for (const { dish_id } of dishes) await user.post("/api/cart", { dish_id });
  const { confirmation_id } = await user.post("/api/orders/preview");
  return (await user.post("/api/orders", { confirmation_id })).order_id;
}

test("what a sample person had before is two taps away", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Start as Asha" }).click();
  const before = page.getByRole("region", { name: "Order again" });
  await expect(before.getByRole("listitem")).toHaveCount(3); // four orders, two of them the same
  await before.getByRole("button", { name: "Order again: Masala Dosa" }).click();
  const review = page.getByRole("dialog", { name: "Your order" });
  await expect(review).toContainText("1 x Masala Dosa");
  await expect(review).toContainText("12 Lake View Road, Indiranagar");
  await review.getByRole("button", { name: /^Place order for/ }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("to go");
});

test("an order on its way is in sight on the first page", async ({ logIn, page }) => {
  const user = await logIn();
  const [quick] = (await user.dishes()).toSorted((a, b) => a.eta_minutes - b.eta_minutes);
  const id = await order(user, quick!);
  await page.goto("/");
  const strip = page.getByRole("main").getByRole("link", { name: /to go/ });
  await expect(strip).toHaveAttribute("href", `/orders/${id}`);
  // It follows the order to the door, and does not jump away under a finger.
  const there = page.getByRole("main").getByRole("link", { name: "Enjoy your meal!" });
  await expect(there).toBeVisible({ timeout: 30_000 });
  await page.getByRole("link", { name: "Orders", exact: true }).click();
  await page.getByRole("link", { name: "Explore" }).click();
  await expect(page.getByRole("region", { name: "Order again" })).toContainText(
    kindOf(quick!.name),
  );
  await expect(there).toHaveCount(0);
});

test("the same again asks before it replaces another cart", async ({ logIn, page, expected }) => {
  expected.push(/409/);
  const user = await logIn();
  const [dish, ...others] = await user.dishes();
  const other = others.find((one) => one.restaurant_id !== dish!.restaurant_id)!;
  const id = await order(user, dish!);
  await user.post(`/api/orders/${id}/cancel`);
  await user.post("/api/cart", { dish_id: other.dish_id });

  await page.goto("/orders");
  const again = page.getByRole("button", { name: "Order again" });
  await again.click();
  await page.getByRole("button", { name: "Keep my cart" }).click();
  expect((await user.cart()).items[0]!.dish_id).toBe(other.dish_id);
  await expect(page.getByRole("dialog")).toHaveCount(0);

  await again.click();
  await page.getByRole("button", { name: "Replace my cart" }).click();
  await expect(page.getByRole("dialog", { name: "Your order" })).toContainText(dish!.name);
  await page.getByRole("button", { name: "Not yet" }).click();
  await expect(again).toBeFocused();
  expect((await user.cart()).items.map((line) => line.dish_id)).toEqual([dish!.dish_id]);
  expect(await user.orders()).toHaveLength(1);
});

test("the same again names what can't be had any more", async ({ logIn, page, expected }) => {
  expected.push(/409|422/);
  const user = await logIn();
  const [milky] = await user.dishes((one) => one.allergens.includes("dairy"));
  const [other] = await user.dishes(
    (one) => one.restaurant_id === milky!.restaurant_id && !one.allergens.includes("dairy"),
  );
  const both = await order(user, milky!, ...(other ? [other] : []));
  await page.goto("/profile");
  await page.getByRole("button", { name: "Dairy" }).click();
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Saved." })).toBeVisible();

  await user.post(`/api/orders/${both}/cancel`);
  await page.goto(`/orders/${both}`);
  await page.getByRole("button", { name: "Order again" }).click();
  const why = `${milky!.name} contains dairy`;
  if (other) {
    const review = page.getByRole("dialog", { name: "Your order" });
    await expect(review).toContainText(why);
    await expect(review).toContainText(`1 x ${other.name}`);
  } else await expect(page.getByRole("status").filter({ hasText: why })).toBeVisible();
});

test("change an order that is still being cooked", async ({ logIn, page }) => {
  const user = await logIn();
  const [dish] = await user.dishes((one) => one.eta_minutes > 40);
  const id = await order(user, dish!);
  await page.goto(`/orders/${id}`);
  await page.getByRole("button", { name: "Change it" }).click();
  await page.getByRole("button", { name: "Leave it as it is" }).click();
  await page.getByRole("button", { name: "Change it" }).click();
  await page.getByRole("button", { name: "Yes, change it" }).click();

  await expect(page).toHaveURL(/\/cart$/);
  const main = page.getByRole("main");
  await main.getByRole("button", { name: `One more ${dish!.name}` }).click();
  await main.getByRole("button", { name: "Review order" }).click();
  await page.getByRole("button", { name: /^Place order for/ }).click();
  await expect(page).toHaveURL(/\/orders\/ORD-/);
  await expect(page.getByRole("main")).toContainText(`2 x ${dish!.name}`);
  const now = await user.orders();
  expect(now.map((one) => one.status === "CANCELLED")).toEqual([false, true]);
  expect(now[1]!.order_id).toBe(id);
});

test("another address, right before the order", async ({ logIn, page }) => {
  const user = await logIn();
  const [dish] = await user.dishes();
  await user.post("/api/cart", { dish_id: dish!.dish_id });
  await page.goto("/cart");
  await page.getByRole("button", { name: "Review order" }).first().click();
  await page.getByRole("link", { name: "Change the address" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await page.getByPlaceholder("House, street, landmark").fill("9 New Street");
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Saved." })).toBeVisible();
  await user.open("Cart");
  await page.getByRole("button", { name: "Review order" }).first().click();
  await expect(page.getByRole("dialog")).toContainText("9 New Street");
});
