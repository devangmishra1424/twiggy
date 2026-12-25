/** Choosing: the window of a dish, what else there is, and why. */

import AxeBuilder from "@axe-core/playwright";

import { kindOf } from "../src/ui/format";
import { expect, test } from "./user";

test("a dish has a window, and the window has an address", async ({ logIn, page }) => {
  const user = await logIn();
  const [dish] = await user.dishes((one) => one.allergens.length > 0);
  await page.goto(`/restaurants/${dish!.restaurant_id}?sort=price`);
  const name = user.card(dish!).getByRole("link", { name: dish!.name });
  await name.click();
  const about = page.getByRole("dialog", { name: dish!.name });
  await expect(about).toContainText(`${dish!.prep_minutes} to cook`);
  await expect(about).toContainText(`Contains ${dish!.allergens[0]!.replace("_", " ")}`);
  await expect(page).toHaveURL(new RegExp(`sort=price&dish=${dish!.dish_id}`));
  await expect(page).toHaveTitle(`${dish!.name} | Twiggy`);
  await page.waitForTimeout(400); // until it has faded in
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);

  await page.goBack();
  await expect(about).toHaveCount(0);
  await expect(name).toBeFocused();
  await expect(page).toHaveURL(/sort=price$/);
  await expect(page).not.toHaveTitle(`${dish!.name} | Twiggy`);

  await page.goForward();
  await page.reload();
  await expect(about).toBeVisible();
  await about.getByRole("button", { name: "Close" }).dblclick(); // goes back once, not twice
  await expect(about).toHaveCount(0);
  await expect(page).toHaveURL(/sort=price$/);
});

test("the same dish elsewhere, and what is better there", async ({ logIn, page }) => {
  const user = await logIn();
  const all = await user.dishes();
  // The cheapest one that another kitchen has as well, but for more.
  const dish = all.find((one) =>
    all.some(
      (other) =>
        kindOf(other.name) === kindOf(one.name) && other.restaurant_id !== one.restaurant_id,
    ),
  )!;
  await page.goto(`/?dish=${dish.dish_id}`);
  const elsewhere = page.getByRole("region", { name: `${kindOf(dish.name)} elsewhere` });
  const other = elsewhere.getByRole("link").first();
  const place = await other.textContent();
  await other.click();
  const about = page.getByRole("dialog");
  await expect(about.getByRole("link", { name: place! }).first()).toBeVisible();
  // Seen from there, the first one costs less, or at least not more.
  await expect(about).not.toContainText(`${kindOf(dish.name)} elsewhere${place}`);
  await about.getByRole("button", { name: "Close" }).click();
  await expect(about).toHaveCount(0); // not back to the first one
  await expect(page).toHaveURL(/\/$/); // and not to the site before this one either
});

test("add from the window, and more from the same kitchen", async ({ logIn, page, expected }) => {
  expected.push(/409/);
  const user = await logIn();
  const [dish, ...others] = await user.dishes();
  const elsewhere = others.find((one) => one.restaurant_id !== dish!.restaurant_id)!;
  await user.post("/api/cart", { dish_id: elsewhere.dish_id });

  await page.goto(`/?dish=${dish!.dish_id}`);
  const about = page.getByRole("dialog", { name: dish!.name });
  await about.getByRole("button", { name: `Add to cart ${dish!.name}` }).click();
  await page.getByRole("button", { name: "Empty it and add this" }).click();
  await expect(about.getByRole("status").first()).toHaveText("1");
  const more = about.getByRole("region", { name: /^More from/ }).getByRole("listitem");
  await more.first().getByRole("button", { name: /^Add/ }).click();
  await expect(more.first().getByRole("status")).toHaveText("1");
  const kinds = async () => new Set((await user.cart()).items.map((line) => kindOf(line.name)));
  await expect.poll(async () => (await kinds()).size).toBe(2);
});

test("a dish that can't be had says why", async ({ logIn, page }) => {
  const nobody = await logIn();
  const [dish] = await nobody.dishes((one) => one.allergens.includes("dairy"));
  await logIn({ allergens: ["dairy"] });
  await page.goto(`/?dish=${dish!.dish_id}`);
  const about = page.getByRole("dialog", { name: dish!.name });
  await expect(about).toContainText("Not for you: contains dairy");
  await expect(about.getByRole("button", { name: /^Add to cart/ })).toHaveCount(0);

  await page.goto("/?dish=D9999");
  await page.getByRole("button", { name: "See what there is" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page.getByRole("article").first()).toBeVisible();
});

test("a card says why it is there", async ({ logIn, page }) => {
  const user = await logIn();
  const [dish] = await user.dishes();
  await user.post("/api/cart", { dish_id: dish!.dish_id });
  const { confirmation_id } = await user.post("/api/orders/preview");
  await user.post("/api/orders", { confirmation_id });
  await page.goto("/");
  await expect(page.getByRole("article").first()).toContainText("Ordered before");
  await expect(page.getByRole("article").first()).toContainText(kindOf(dish!.name));

  // What is true of the whole menu isn't repeated on every card of it.
  await page.goto(`/restaurants/${dish!.restaurant_id}`);
  await expect(user.card(dish!)).toContainText("Ordered before");
  await expect(page.getByRole("article").filter({ hasText: /You order|Good for/ })).toHaveCount(0);
});

test("an open window scrolls by itself, and the page behind it stands still", async ({
  logIn,
  page,
}) => {
  const user = await logIn();
  const [dish] = await user.dishes();
  await page.setViewportSize({ width: page.viewportSize()!.width, height: 560 });
  await page.goto(`/?dish=${dish!.dish_id}`);
  const about = page.getByRole("dialog", { name: dish!.name });
  await expect(about.getByRole("region", { name: /^More from/ })).toBeVisible();
  await expect(page.getByRole("article").first()).toBeAttached();
  const where = () => page.evaluate(() => window.scrollY);
  const inWindow = () => about.locator("> div").evaluate((box) => box.scrollTop);
  await page.evaluate(() => window.scrollTo(0, 300));
  const before = await where();
  expect(before).toBeGreaterThan(0);

  // Over the photo, on past the end of the window, and back past its start.
  await about.locator("[data-photo]").first().hover();
  await page.mouse.wheel(0, 400);
  await expect.poll(inWindow).toBeGreaterThan(0);
  await page.mouse.wheel(0, 4000);
  await page.mouse.wheel(0, 4000);
  await page.waitForTimeout(300);
  expect(await where()).toBe(before);
  await expect(about.getByRole("button", { name: /^Add to cart/ })).toBeInViewport({ ratio: 1 });
  await page.mouse.wheel(0, -9000);
  await expect.poll(inWindow).toBe(0);
  await page.mouse.wheel(0, -4000);
  await page.waitForTimeout(300);
  expect(await where()).toBe(before);

  await about.getByRole("button", { name: "Close" }).click();
  await expect(about).toHaveCount(0);
  await page.mouse.wheel(0, 300);
  await expect.poll(where).toBeGreaterThan(before); // free again
});
