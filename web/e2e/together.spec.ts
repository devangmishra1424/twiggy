/** Planning a meal for several people by talking to Genie. */

import type { Locator } from "@playwright/test";

import type { CatalogueDish } from "../src/api/types";
import { expect, test } from "./user";

const mealsIn = (answer: Locator) =>
  answer
    .getByRole("listitem")
    .filter({ has: answer.page().getByRole("button", { name: /^Choose the meal/ }) });

test("a dinner for a mixed group, from the first message to the order", async ({ logIn, page }) => {
  const user = await logIn({ allergens: ["peanut"], city: "Chennai" });
  await page.goto("/");
  await user.open("Genie");
  await user.say("plan a dinner for 5 under 1500, one of us is Jain and two are vegetarian");
  const answer = await user.answer();
  await expect(answer).toContainText(
    "for 5 people (1 Jain, 2 vegetarian, 2 non-veg) within ₹1,500",
  );
  const meals = mealsIn(answer);
  await expect(meals).toHaveCount(3);
  await expect(meals.first()).toContainText("Best match");
  for (const meal of await meals.all()) {
    await expect(meal.getByText("Jain", { exact: true }).first()).toBeAttached();
    await expect(meal.getByText("Vegetarian", { exact: true }).first()).toBeAttached();
  }

  // What stands on the card is what they get.
  const second = meals.nth(1);
  const lines = await second.getByRole("listitem").allInnerTexts();
  const chosen = lines.map((line) => /^(\d+) x (.+)/.exec(line)!.slice(1, 3));
  const price = /₹([\d,]+)/.exec(await second.innerText())![1]!;
  await second.getByRole("button", { name: /^Choose the meal/ }).click();
  await expect(await user.answer()).toContainText("Shall I place this order?");
  const cart = await user.cart();
  expect(cart.items.map((line) => [`${line.quantity}`, line.name]).toSorted()).toEqual(
    chosen.toSorted(),
  );
  expect(cart.total).toBe(+price.replace(",", ""));
  expect(cart.total).toBeLessThanOrEqual(1500);

  const { dishes } = await user.get<{ dishes: CatalogueDish[] }>("/api/catalogue");
  const inCart = cart.items.map((line) => dishes.find(({ dish_id }) => dish_id === line.dish_id)!);
  expect(inCart.some((dish) => dish.jain_friendly)).toBe(true);
  expect(inCart.every((dish) => !dish.allergens.includes("peanut"))).toBe(true);
  await user.say("yes");
  await expect(await user.answer()).toContainText("is placed");
});

test("the meals change with what they say", async ({ logIn, page }) => {
  const user = await logIn({ city: "Mumbai" });
  await page.goto("/genie");
  await user.say("we are having friends over, plan something");
  await expect(await user.answer()).toContainText("How many of you eat?");
  await user.say("six");
  await expect(await user.answer()).toContainText("for 6 people");
  const totals = async () => {
    const texts = await mealsIn(await user.answer()).allInnerTexts();
    return texts.map((text) => +/₹([\d,]+)/.exec(text)![1]!.replace(",", ""));
  };
  const before = await totals();
  await (await user.answer()).getByRole("button", { name: "Something cheaper" }).click();
  await user.said("Something cheaper");
  await expect(await user.answer()).toContainText("for 6 people for less");
  for (const total of await totals()) expect(total).toBeLessThan(Math.min(...before));
  await user.say("two more are coming, and one of them is a vegetarian");
  await expect(await user.answer()).toContainText("for 8 people");
  expect((await user.cart()).items).toEqual([]); // nothing goes in before they choose
});

test("choices are read from their beginning, and stay where someone scrolls to", async ({
  logIn,
  page,
}) => {
  const user = await logIn();
  await page.goto("/genie");
  await user.say("plan a lunch for six");
  await expect(
    mealsIn(await user.answer())
      .first()
      .getByRole("button"),
  ).toBeInViewport();
  const last = (await user.answer()).getByRole("button", { name: "Something cheaper" });
  await expect(last).not.toBeInViewport();

  const place = () => user.chat.evaluate((log) => log.scrollTop);
  await last.scrollIntoViewIfNeeded();
  const chosen = await place();
  const { width, height } = page.viewportSize()!;
  await page.setViewportSize({ width, height: height - 40 });
  await page.waitForTimeout(200);
  expect(await place()).toBe(chosen);

  // The next answer is shown from its beginning again, and a question about an order to its end.
  await user.say("show me some dosas");
  await expect(
    (await user.answer()).getByRole("button", { name: /^Choose/ }).first(),
  ).toBeInViewport();
  await user.say("the first one");
  await expect((await user.answer()).getByRole("button", { name: /^Yes, order/ })).toBeInViewport();
});

test("a growing cart neither squeezes Genie nor hides its question", async ({
  logIn,
  page,
  isMobile,
}) => {
  test.skip(isMobile, "the cart has a page of its own there");
  await page.setViewportSize({ width: 1366, height: 768 });
  const user = await logIn();
  const [first] = await user.dishes();
  const menu = await user.dishes(({ restaurant_id }) => restaurant_id === first!.restaurant_id);
  await user.post("/api/cart", { dish_id: menu[0]!.dish_id });
  await page.goto(`/restaurants/${first!.restaurant_id}`);
  await user.say("place the order");
  const yes = (await user.answer()).getByRole("button", { name: /^Yes, order/ });
  await expect(yes).toBeInViewport({ ratio: 1 });
  const height = () => user.chat.evaluate((log) => log.clientHeight);
  const before = await height();
  for (const dish of menu.slice(1, 4)) {
    await user.card(dish).getByRole("button", { name: "Add" }).click();
    await expect(user.cartPanel).toContainText(dish.name);
  }
  expect(await height()).toBe(before);
  // The yes was for the cart as it was, so it makes way for another look at it.
  await expect(yes).toHaveCount(0);
  const card = await user.answer();
  await expect(card).toContainText("Your cart has changed since");
  await expect(card.getByRole("button", { name: /^Review order/ })).toBeInViewport({ ratio: 1 });
});

test("the question stays in view when the keyboard of a phone opens", async ({ logIn, page }) => {
  const user = await logIn();
  await page.goto("/genie");
  await user.say("a masala dosa");
  const yes = (await user.answer()).getByRole("button", { name: /^Yes, order/ });
  await expect(yes).toBeInViewport({ ratio: 1 });
  const { width, height } = page.viewportSize()!;
  await page.setViewportSize({ width, height: height - 260 });
  await expect(yes).toBeInViewport({ ratio: 1 });
});

test("opening the list of tool calls moves nothing", async ({ logIn, page }) => {
  const user = await logIn();
  await page.goto("/genie");
  await user.say("show me some dosas");
  await user.answer();
  await user.say("cancel my order"); // there is none, so this answer is short
  const calls = (await user.answer()).locator("summary");
  await calls.click(); // it was open, so now it is closed
  const place = async () => (await calls.boundingBox())!.y;
  const before = await place();
  await calls.click();
  await page.waitForTimeout(200);
  expect(await place()).toBeCloseTo(before, 0);
});
