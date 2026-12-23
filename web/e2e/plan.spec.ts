/** A meal for several people, who don't all eat the same. */

import type { Locator, Page } from "@playwright/test";

import type { CatalogueDish, Meal } from "../src/api/types";
import { expect, test } from "./user";

const mealCards = (page: Page) => page.getByRole("article", { name: /^Meal from/ });
const rupeesIn = (text: string) =>
  [...text.matchAll(/₹([\d,]+)/g)].map(([, n]) => +n!.replace(",", ""));

/** What stands on the card of a meal: portions and price of each dish, and the sum. */
async function read(card: Locator) {
  await expect(card).toBeVisible();
  const lines = await card.getByRole("listitem").allInnerTexts();
  const dishes = lines.map((line) => ({
    portions: +/^\d+/.exec(line.trim())![0],
    name: /x (.+)/.exec(line)![1]!.trim(),
    price: rupeesIn(line)[0]!,
  }));
  const [total] = rupeesIn(await card.locator("header").innerText());
  return { dishes, total };
}
const sum = (numbers: number[]) => numbers.reduce((a, b) => a + b, 0);

test("a meal for four, straight from the first page into the cart", async ({ logIn, page }) => {
  const user = await logIn();
  await page.goto("/");
  await page.getByRole("link", { name: /^Eating together/ }).click();
  await expect(page.getByRole("heading", { name: "For 4 people" })).toBeVisible();
  await expect(mealCards(page)).toHaveCount(3);

  const card = mealCards(page).first();
  await expect(card).toContainText("Best match");
  const { dishes, total } = await read(card);
  expect(sum(dishes.map((dish) => dish.portions))).toBe(4);
  expect(sum(dishes.map((dish) => dish.price))).toBe(total);
  expect(new Set(dishes.map((dish) => dish.name)).size).toBe(dishes.length);

  await card.getByRole("button", { name: "Put it in the cart" }).click();
  await expect(user.cartPanel).toContainText("4 portions"); // on a phone this is the next page
  const cart = await user.cart();
  expect(cart.total).toBe(total);
  expect(cart.items.map((line) => line.name).toSorted()).toEqual(
    dishes.map((dish) => dish.name).toSorted(),
  );
});

test("everyone at the table gets something that they eat", async ({ logIn, page }) => {
  const user = await logIn({ allergens: ["dairy"], city: "Chennai" });
  await page.goto("/plan");
  const { dishes: menu } = await user.get<{ dishes: CatalogueDish[] }>("/api/catalogue");
  const more = (diet: string) => page.getByRole("button", { name: `One more: ${diet}` });
  await more("Jain").click();
  await more("Vegetarian").click();
  await more("Vegetarian").click();
  await expect(page.getByRole("heading", { name: "For 7 people" })).toBeVisible();
  await expect(page).toHaveURL(/nonveg=4&eggetarian=0&veg=2&jain=1/);

  await page.getByRole("button", { name: /^Show \d+ more$/ }).click();
  for (const card of await mealCards(page).all()) {
    const { dishes } = await read(card);
    expect(sum(dishes.map((dish) => dish.portions))).toBe(7);
    let [jain, veg] = [0, 0];
    for (const { name, portions } of dishes) {
      const dish = menu.find((one) => one.name === name)!;
      expect(dish.allergens).not.toContain("dairy");
      if (dish.veg_type === "veg") veg += portions;
      if (dish.veg_type === "veg" && dish.jain_friendly) jain += portions;
    }
    expect(jain).toBeGreaterThanOrEqual(1);
    expect(veg).toBeGreaterThanOrEqual(3);
    await expect(card.getByText("Jain", { exact: true })).toHaveCount(1);
  }

  await page.reload(); // the plan is in the address
  await expect(page.getByRole("heading", { name: "For 7 people" })).toBeVisible();
  await page.getByRole("button", { name: "One less: Jain" }).click();
  await expect(page.getByRole("heading", { name: "For 6 people" })).toBeVisible();
  await expect(page.getByRole("button", { name: "One less: Jain" })).toBeFocused();
});

test("someone who keeps a diet plans for nobody who eats more", async ({ logIn, page }) => {
  await logIn({ diet: "veg" });
  await page.goto("/plan?nonveg=3&veg=2");
  await expect(page.getByRole("heading", { name: "For 2 people" })).toBeVisible();
  await expect(page.getByRole("group", { name: "Vegetarian" })).toHaveText("2");
  await expect(page.getByRole("group", { name: "Everything" })).toHaveCount(0);
});

test("one budget for all, a time, and nothing hot", async ({ logIn, page }) => {
  const user = await logIn({ city: "Mumbai" });
  await page.goto("/plan?nonveg=3");
  const slider = page.getByRole("slider", { name: "Budget for all of you" });
  await slider.fill("900");
  await expect(page.getByText("₹300 for each of you")).toBeVisible();
  await expect(page).toHaveURL(/upto=900/);
  const wishes = page.getByRole("button", { name: "More wishes" });
  if (await wishes.isVisible()) await wishes.click();
  await page.getByRole("button", { name: "45 min", exact: true }).click();
  await page.getByRole("button", { name: "Hot food" }).click();
  await page.getByRole("button", { name: "soy", exact: true }).click();
  await expect(page).toHaveURL(/without=soy/);
  await expect(page.locator("[aria-busy=true]")).toHaveCount(0);
  const { meals } = await user.get<{ meals: Meal[] }>(
    "/api/meals?nonveg=3&max_total=900&max_eta=45&max_spice=2&without=soy",
  );
  await expect(mealCards(page).first()).toContainText(meals[0]!.restaurant_name);
  for (const card of await mealCards(page).all()) {
    expect((await read(card)).total).toBeLessThanOrEqual(900);
    expect(+/(\d+) min/.exec(await card.innerText())![1]!).toBeLessThanOrEqual(45);
  }
  for (const dish of meals.flatMap((meal) => meal.dishes)) {
    expect(dish.spice_level).toBeLessThanOrEqual(2);
    expect(dish.allergens).not.toContain("soy");
  }
});

test("a dish can be swapped before it goes into the cart", async ({ logIn, page }) => {
  const user = await logIn();
  await page.goto("/plan?nonveg=1&jain=2");
  const card = mealCards(page).first();
  const before = await read(card);
  const swap = card.getByRole("button", { name: /^Swap/ }).first();
  await swap.focus();
  await page.keyboard.press("Enter");
  await expect(card.getByRole("status")).toContainText(`instead of ${before.dishes[0]!.name}`);
  await expect(swap).toBeFocused();
  const after = await read(card);
  expect(after.dishes[0]!.name).not.toBe(before.dishes[0]!.name);
  expect(after.dishes.slice(1)).toEqual(before.dishes.slice(1));
  expect(after.total).toBe(sum(after.dishes.map((dish) => dish.price)));
  await expect(card).not.toContainText("Best match"); // which this is no more

  await card.getByRole("button", { name: "Put it in the cart" }).click();
  await expect(user.cartPanel).toContainText("3 portions");
  const cart = await user.cart();
  expect(cart.items.map((line) => line.name)).toContain(after.dishes[0]!.name);
  const { dishes: menu } = await user.get<{ dishes: CatalogueDish[] }>("/api/catalogue");
  const forJain = cart.items.filter(({ dish_id }) => {
    const dish = menu.find((one) => one.dish_id === dish_id)!;
    return dish.veg_type === "veg" && dish.jain_friendly;
  });
  expect(sum(forJain.map((line) => line.quantity))).toBeGreaterThanOrEqual(2);
});

test("a planned meal asks before it replaces a cart", async ({ logIn, page, expected }) => {
  expected.push(/409/);
  const user = await logIn();
  await page.goto("/plan");
  const card = mealCards(page).first();
  const name = (await card.getAttribute("aria-label"))!.replace("Meal from ", "");
  const other = (await user.dishes()).find((dish) => dish.name !== name)!;
  await user.post("/api/cart", { dish_id: other.dish_id });
  await page.reload();
  const put = card.getByRole("button", { name: "Put it in the cart" });
  await put.click();
  await page.getByRole("button", { name: "Keep my cart" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  expect((await user.cart()).items.map((line) => line.dish_id)).toEqual([other.dish_id]);
  await put.click();
  await expect(page.getByRole("dialog")).toContainText(`this meal from ${name}`);
  await page.getByRole("button", { name: "Replace my cart" }).click();
  await expect(user.cartPanel).toContainText("4 portions");
  expect((await user.cart()).restaurant_name).toBe(name);
});

test("when nothing fits, the closest comes, or a way on", async ({ logIn, page }) => {
  await logIn({ city: "Hyderabad" });
  await page.goto("/plan?nonveg=4&upto=200");
  await expect(page.getByText("These come closest")).toBeVisible();
  const totals = await mealCards(page).locator("header").allInnerTexts();
  const prices = totals.map((text) => rupeesIn(text)[0]!);
  expect(prices).toEqual(prices.toSorted((a, b) => a - b));

  await page.goto("/plan?nonveg=0&jain=0");
  await expect(page.getByText("Nobody eats yet")).toBeVisible();
  await page.goto("/plan?jain=2&cuisine=Chinese&without=soy");
  await expect(page.getByRole("heading", { name: "Nothing fits all of you" })).toBeVisible();
  await page.getByRole("button", { name: "Try any kitchen" }).click();
  await expect(mealCards(page).first()).toBeVisible();
});
