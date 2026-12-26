/** For everyone: with a screen reader, without a mouse, and on a small screen. */

import type { Response } from "@playwright/test";

import { findings } from "./findings";
import { expect, test } from "./user";

const INSIDE = {
  "/": "Explore",
  "/?show=restaurants": "Explore",
  "/restaurants/R001": "Chaat Hub 1",
  "/plan?nonveg=2&jain=1": "Plan a meal",
  "/genie": "Genie",
  "/cart": "Your cart",
  "/orders": "Your orders",
  "/profile": "Your profile",
  "/no/such/page": "Nothing here",
};
for (const [path, title] of Object.entries(INSIDE))
  test(`everyone can use ${path}`, async ({ logIn, page }) => {
    const user = await logIn();
    const [dish] = await user.dishes();
    await user.post("/api/cart", { dish_id: dish!.dish_id });
    await page.goto(path);
    await expect(page).toHaveTitle(`${title} | Twiggy`);
    await expect(page.locator("[aria-busy=true]")).toHaveCount(0);
    expect(await findings(page)).toEqual([]);
  });

test("everyone can use the cards in the chat", async ({ logIn, page }) => {
  const user = await logIn();
  await page.goto("/genie");
  for (const [message, answer] of [
    ["plan a dinner for 5, one of us is Jain", "Which one shall I take?"],
    ["the first one", "Shall I place this order?"],
    ["show me some dosas", "Which one shall I add?"],
  ] as const) {
    await user.say(message);
    await expect(await user.answer()).toContainText(answer);
    expect(await findings(page)).toEqual([]);
  }
});

for (const path of ["/", "/login", "/signup"])
  test(`everyone can use ${path} before logging in`, async ({ page }) => {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    expect(await findings(page)).toEqual([]);
  });

/** The server's answer to it, which draws the cart anew. */
const cartChange = (reply: Response) =>
  reply.request().method() === "POST" && reply.url().endsWith("/api/cart");

test("ordering with the keyboard alone", async ({ logIn, page }) => {
  const user = await logIn();
  const enter = () => Promise.all([page.waitForResponse(cartChange), page.keyboard.press("Enter")]);
  const [dish] = await user.dishes();
  await page.goto(`/restaurants/${dish!.restaurant_id}`);
  await expect(user.card(dish!)).toBeVisible();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to the content" })).toBeFocused();

  await user.card(dish!).getByRole("button", { name: "Add" }).focus(); // beside "Why this?"
  await enter();
  await expect(user.card(dish!).getByRole("status")).toHaveText("1");
  await user.card(dish!).getByRole("button", { name: "Remove" }).focus();
  await enter();
  await expect(user.card(dish!).getByRole("button", { name: "Add" })).toBeFocused(); // not lost
  await enter();
  await expect(user.card(dish!).getByRole("status")).toHaveText("1");

  await user.open("Cart");
  const review = user.cartPanel.getByRole("button", { name: "Review order" });
  await review.press("Enter");
  const dialog = page.getByRole("dialog");
  await expect(dialog).toContainText(dish!.name);
  expect(await findings(page)).toEqual([]);
  for (let i = 0; i < 6; i++) {
    await page.keyboard.press("Tab"); // never to something behind the dialog
    expect(await page.evaluate(() => document.activeElement!.matches("body, dialog *"))).toBe(true);
  }
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
  await expect(review).toBeFocused();

  await page.keyboard.press("Enter");
  await dialog.getByRole("button", { name: /^Place order/ }).press("Enter");
  await expect(page).toHaveURL(/\/orders\/ORD-/);
  await expect(page).toHaveTitle(/minutes? to go \| Twiggy|Any moment now/);
  expect(await findings(page)).toEqual([]);
});

test("a small laptop shows what is in the cart, beside the page", async ({
  logIn,
  page,
  isMobile,
}) => {
  test.skip(isMobile, "the cart has a page of its own there");
  const user = await logIn({ budget: 200 });
  const [dish] = await user.dishes();
  await user.post("/api/cart", { dish_id: dish!.dish_id, quantity: 3 });
  await page.setViewportSize({ width: 1366, height: 625 });
  await page.goto("/");
  const panel = user.cartPanel;
  await expect(panel).toContainText("over your ₹200 budget");
  await expect(panel.getByText(dish!.name)).toBeInViewport();
  await expect(panel.getByRole("button", { name: "Review order" })).toBeInViewport({ ratio: 1 });
  await expect(page.getByLabel("Search for food, or ask Genie")).toBeInViewport({ ratio: 1 });
  // Genie keeps most of the column, and the whole cart opens over it.
  const genie = (await page.getByRole("region", { name: "Genie" }).boundingBox())!;
  expect(genie.height).toBeGreaterThan(350);
  await user.open("Cart");
  await expect(panel.getByRole("button", { name: "Empty the cart" })).toBeInViewport({ ratio: 1 });
  await expect(panel.getByRole("button", { name: "Review order" })).toBeInViewport({ ratio: 1 });
  await page.keyboard.press("Escape");
  await expect(panel.getByRole("button", { name: /Show your cart/ })).toBeVisible();
});

test("the longest name, address and order fit on the smallest phone", async ({
  logIn,
  page,
  request,
}) => {
  const user = await logIn();
  await request.patch("/api/me", {
    headers: { Authorization: `Bearer ${user.token}` },
    data: { name: "W".repeat(300), address: "X".repeat(300) },
  });
  const all = await user.dishes();
  const menuOf = (id: string) => all.filter((dish) => dish.restaurant_id === id);
  const menu = all.map((dish) => menuOf(dish.restaurant_id)).find((list) => list.length >= 15)!;
  for (const { dish_id } of menu.slice(0, 15)) {
    await user.post("/api/cart", { dish_id, quantity: 2 });
  }

  await page.setViewportSize({ width: 320, height: 568 });
  const fits = async () => {
    await expect(page.locator(".loading")).toHaveCount(0);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  };
  for (const path of ["/", "/cart", "/genie", "/profile"]) {
    await page.goto(path);
    await fits();
  }
  await page.goto("/cart");
  await page.getByRole("button", { name: "Review order" }).click();
  const place = page.getByRole("button", { name: /^Place order/ });
  await expect(place).toBeInViewport({ ratio: 1 }); // without scrolling past all the dishes
  await place.click();
  await page.getByRole("button", { name: /^Yes, order for/ }).click(); // it is above ₹2,000
  await expect(page).toHaveURL(/orders\/ORD-/);
  await fits();
  await page.goto("/orders");
  await fits();
});
