/** What can go wrong on the way: no connection, a lost reply, quick fingers, two tabs. */

import type { Page, Route } from "@playwright/test";

import type { User } from "./user";
import { expect, test } from "./user";

const LOST = /ERR_(FAILED|INTERNET_DISCONNECTED|CONNECTION)/; // what the browser logs

async function fillCart(user: User) {
  const [dish] = await user.dishes();
  await user.post("/api/cart", { dish_id: dish!.dish_id });
  return dish!;
}
const review = (page: Page) => page.getByRole("dialog", { name: "Your order" });

test("the reply to an order gets lost, and pressing again does not order twice", async ({
  logIn,
  page,
  expected,
}) => {
  expected.push(LOST, /409/);
  const user = await logIn();
  await fillCart(user);
  await page.goto("/cart");
  await page.getByRole("button", { name: "Review order" }).first().click();
  await page.route("/api/orders", async (route) => {
    await route.fetch(); // the server gets it
    await route.abort(); // and the browser never hears back
    await page.unroute("/api/orders");
  });
  const place = review(page).getByRole("button", { name: /^Place order/ });
  await place.click();
  await expect(review(page).getByRole("alert")).toContainText("It never orders twice.");
  await place.click();
  await expect(page).toHaveURL(/\/orders\/ORD-/);
  expect(await user.orders()).toHaveLength(1);
});

test("two quick taps on the order button make one order", async ({ logIn, page }) => {
  const user = await logIn();
  await fillCart(user);
  await page.goto("/cart");
  await page.getByRole("button", { name: "Review order" }).first().click();
  await review(page)
    .getByRole("button", { name: /^Place order/ })
    .dblclick();
  await expect(page).toHaveURL(/\/orders\/ORD-/);
  expect(await user.orders()).toHaveLength(1);
});

test("a review waits for what was tapped just before it", async ({ logIn, page, expected }) => {
  expected.push(/409/);
  const user = await logIn();
  const dish = await fillCart(user);
  const slowly = async (route: Route) => {
    if (route.request().method() === "POST") await page.waitForTimeout(800);
    await route.fallback();
  };
  await page.route("/api/cart", slowly);
  await page.goto("/cart");
  const main = page.getByRole("main");
  await main.getByRole("button", { name: `One more ${dish.name}` }).click();
  await main.getByRole("button", { name: "Review order" }).click();
  await expect(review(page)).toContainText(`2 x ${dish.name}`);
  await page.keyboard.press("Escape");

  test.skip(test.info().project.name === "phone", "the cart is not beside the menu there");
  const other = (await user.dishes((one) => one.restaurant_id !== dish.restaurant_id))[0]!;
  await page.goto(`/restaurants/${other.restaurant_id}`);
  await user.card(other).getByRole("button", { name: "Add" }).click();
  await user.cartPanel.getByRole("button", { name: "Review order" }).click();
  const start = page.getByRole("button", { name: "Empty it and add this" });
  await expect(start).toBeVisible(); // this question comes first, and alone
  await expect(page.getByRole("dialog")).toHaveCount(1);
  await start.click();
  await expect(review(page)).toContainText(`1 x ${other.name}`);
  await expect(page.getByRole("dialog")).toHaveCount(1);
});

test("a cart that changed elsewhere needs a new look", async ({ logIn, page, expected }) => {
  expected.push(/409/);
  const user = await logIn();
  const dish = await fillCart(user);
  await page.goto("/cart");
  await page.getByRole("button", { name: "Review order" }).first().click();
  await expect(review(page)).toContainText(`1 x ${dish.name}`);
  await user.post("/api/cart", { dish_id: dish.dish_id, quantity: 3, mode: "set" });
  await review(page)
    .getByRole("button", { name: /^Place order/ })
    .click();
  await expect(review(page).getByRole("alert")).toContainText("This is the order as it is now.");
  await expect(review(page)).toContainText(`3 x ${dish.name}`);
  expect(await user.orders()).toEqual([]);
});

test("without a connection it says so, and goes on when it is back", async ({
  logIn,
  page,
  expected,
}) => {
  expected.push(LOST);
  const user = await logIn();
  const dish = await fillCart(user);
  await page.goto(`/restaurants/${dish.restaurant_id}`);
  await expect(user.card(dish).getByRole("status")).toHaveText("1");

  await page.route("/api/**", (route) => route.abort());
  await user.card(dish).getByRole("button", { name: "One more" }).click();
  await expect(page.getByText("I can't reach Twiggy.")).toBeVisible();
  await expect(user.card(dish).getByRole("status")).toHaveText("1"); // as the server has it
  await page.getByRole("link", { name: "Orders" }).click();
  await expect(page.getByRole("heading", { name: "That didn't work" })).toBeVisible({
    timeout: 15_000,
  });

  await page.unroute("/api/**");
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByRole("heading", { name: "Your orders" })).toBeVisible();
});

test("a message that does not get through goes back into the box", async ({
  logIn,
  page,
  expected,
}) => {
  expected.push(LOST);
  const user = await logIn();
  await page.goto("/genie");
  await expect(user.chat).toContainText("What do you feel like?");
  await page.route("/api/chat", (route) => route.abort());
  const box = page.getByLabel("Message to Genie");
  await box.fill("idli please");
  await box.press("Enter");
  await expect(page.getByText("I can't reach Twiggy.")).toBeVisible();
  await expect(box).toHaveValue("idli please");

  await page.unroute("/api/chat");
  await box.press("Enter");
  await user.said("idli please");
  await expect(await user.answer()).toContainText("Shall I place this order?");
  await expect(user.chat.getByText("idli please", { exact: true })).toHaveCount(1);
});

test("an answer that breaks off is fetched again", async ({ logIn, page, expected }) => {
  expected.push(LOST, /ERR_/);
  const user = await logIn();
  await page.goto("/genie");
  await expect(user.chat).toContainText("What do you feel like?");
  await page.route("/api/chat", async (route) => {
    if (route.request().method() !== "POST") return route.fallback();
    const reply = await route.fetch();
    const all = await reply.text();
    await route.fulfill({ response: reply, body: all.slice(0, all.length / 3) });
  });
  await user.say("idli please");
  await expect(await user.answer()).toContainText("Shall I place this order?");
});

test("a message sent before the page has loaded everything", async ({ logIn, page }) => {
  const user = await logIn();
  await page.route("/api/chat", async (route) => {
    if (route.request().method() === "GET") await page.waitForTimeout(1500);
    await route.fallback();
  });
  await page.goto("/genie");
  await user.say("idli please");
  await expect(await user.answer()).toContainText("Shall I place this order?");
  await expect(user.chat.getByText("idli please", { exact: true })).toHaveCount(1);
});

test("a late reply does not undo what was tapped", async ({ logIn, page }) => {
  const user = await logIn();
  const dish = await fillCart(user);
  await page.goto(`/restaurants/${dish.restaurant_id}`);
  const quantity = user.card(dish).getByRole("status");
  await expect(quantity).toHaveText("1");
  await page.route("/api/cart", async (route) => {
    if (route.request().method() !== "GET") return route.fallback();
    const old = await route.fetch(); // read before the tap, and delivered after it
    await page.waitForTimeout(1500);
    await route.fulfill({ response: old });
  });
  await page.evaluate(() => document.dispatchEvent(new Event("visibilitychange"))); // looks again
  await page.waitForTimeout(300);
  await user.card(dish).getByRole("button", { name: "One more" }).click();
  await expect(quantity).toHaveText("2");
  await page.waitForTimeout(1800);
  await expect(quantity).toHaveText("2");
});

test("quick taps on several filters all count", async ({ logIn, page }) => {
  await logIn();
  await page.goto("/");
  await expect(page.getByRole("article").first()).toBeVisible();
  // All in one go, before the page can draw anything in between.
  await page.evaluate(() => {
    const buttons = [...document.querySelectorAll("button")];
    for (const name of ["In 30 min", "Rated 4+", "South Indian", "Desserts", "By restaurant"])
      buttons.find((button) => button.innerText.trim() === name)!.click();
  });
  await expect(page).toHaveURL(/within=30.*rating=4.*cuisines=South\+Indian.*cuisines=Desserts/);
  await expect(page).toHaveURL(/show=restaurants/);
});

test("someone else logs in while an answer comes in", async ({ logIn, page, expected }) => {
  expected.push(/401/); // the message comes too late for the login it was sent with
  const user = await logIn();
  await page.goto("/profile");
  await page.route("/api/chat", async (route) => {
    if (route.request().method() === "POST") await page.waitForTimeout(1500);
    await route.fallback();
  });
  await user.open("Genie");
  await user.say("idli please");
  await page.getByRole("link", { name: /Your profile/ }).click();
  await page.getByRole("button", { name: "Log out" }).click();
  await page.getByRole("button", { name: "Start as Rohan" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText(/Rohan|Your profile/);
  await page.waitForTimeout(2500);
  await user.open("Genie");
  await expect(user.chat).toContainText("Namaste Rohan!");
  await expect(user.chat).not.toContainText("idli please");
});
