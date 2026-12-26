/** Finding something to eat. */

import { expect, test } from "./user";

test("search in own words", async ({ logIn, page }) => {
  const user = await logIn({ allergens: ["peanut"] });
  await page.goto("/");
  await page.getByLabel(/Search for food/).fill("spicy dosa under 300");
  await page.getByLabel(/Search for food/).press("Enter");
  const main = page.getByRole("main");
  await expect(main).toContainText(/I understood: .*dosa.*₹300/);
  const cards = page.getByRole("article");
  await expect(cards.first()).toContainText("Dosa");
  for (const price of await cards.locator(".font-display.text-xl").allInnerTexts())
    expect(Number(price.replace(/\D/g, ""))).toBeLessThanOrEqual(300);

  await page.reload(); // the search lives in the address
  await expect(cards.first()).toContainText("Dosa");
  await page.getByRole("button", { name: "Clear the search" }).click();
  const all = await user.dishes();
  await expect(main).toContainText(`${all.length} dishes that you can have`);
});

test("a search that finds nothing shows the closest", async ({ logIn, page }) => {
  await logIn();
  await page.goto("/?q=dosa+under+20");
  await expect(page.getByRole("main")).toContainText("This is the closest that you can have");
  await expect(page.getByRole("article").first()).toContainText("Dosa");
});

test("filters and sorting work together and survive the back button", async ({ logIn, page }) => {
  const user = await logIn();
  await page.goto("/");
  const fits = await user.dishes((dish) => dish.eta_minutes <= 30 && dish.rating >= 4);
  await page.getByRole("button", { name: "In 30 min", exact: true }).click();
  await page.getByRole("button", { name: "Rated 4+", exact: true }).click();
  await page.getByLabel("Sort by").selectOption("Cheapest");
  const main = page.getByRole("main");
  await expect(main).toContainText(`${fits.length} dishes that you can have`);
  const first = page.getByRole("article").first();
  await expect(first).toContainText(`₹${fits[0]!.price}`);

  await first.getByRole("link").last().click();
  await expect(page).toHaveURL(/\/restaurants\//);
  await page.goBack();
  await expect(main).toContainText(`${fits.length} dishes that you can have`);

  await page.getByRole("button", { name: /^Filters/ }).click();
  await page.getByRole("button", { name: "Hot", exact: true }).click();
  await page.getByLabel("Highest price").fill("200");
  const hot = fits.filter((dish) => dish.spice_level >= 4 && dish.price <= 200);
  await expect(main).toContainText(
    `${hot.length} ${hot.length === 1 ? "dish" : "dishes"} that you can have`,
  );
  await page.getByRole("button", { name: "Clear", exact: true }).click();
  await expect(main).toContainText(`${(await user.dishes()).length} dishes`);
});

test("too many filters offer a way out", async ({ logIn, page }) => {
  await logIn();
  await page.goto("/?under=100&within=20&rating=4.5&spice=hot");
  await expect(page.getByRole("heading", { name: "No dish fits all these filters" })).toBeVisible();
  await page.getByRole("button", { name: "Clear the filters" }).click();
  await expect(page.getByRole("article").first()).toBeVisible();
});

test("what is hidden is said, with the reason", async ({ logIn, page }) => {
  await logIn({ diet: "jain", allergens: ["dairy"] });
  await page.goto("/");
  await page.getByText(/dishes hidden, because of what you eat/).click();
  const hidden = page.locator("details", { hasText: "dishes hidden" });
  await expect(hidden).toContainText(/does not fit your Jain diet \(\d+\): .*Vada Pav/);
  await expect(hidden).toContainText(/contains dairy, which is on your allergy list \(\d+\): /);
});

test("a closed restaurant shows its menu but takes no order", async ({ logIn, page }) => {
  await logIn();
  await page.goto("/restaurants/R013");
  const main = page.getByRole("main");
  await expect(main).toContainText("Closed now. You can read the menu, but not order.");
  await expect(page.getByRole("article").first()).toBeVisible();
  await expect(main.getByRole("button", { name: /^Add / })).toHaveCount(0);
});

test("restaurants side by side", async ({ logIn, page }) => {
  await logIn();
  await page.goto("/");
  await page.getByRole("button", { name: "By restaurant" }).click();
  const main = page.getByRole("main");
  await expect(main).toContainText(/dishes that you can have, in \d+ restaurants/);
  await main
    .getByRole("link", { name: /dishes for you, from ₹/ })
    .first()
    .click();
  await expect(page).toHaveURL(/\/restaurants\/R\d+/);
  await expect(page.getByRole("heading", { level: 2, name: /dishes for you/ })).toBeVisible();
});

test("addresses that lead nowhere", async ({ logIn, page }) => {
  await logIn();
  await page.goto("/restaurants/R999");
  await expect(page.getByRole("main")).toContainText("We can't find this restaurant");
  await page.goto("/no/such/page");
  await expect(page.getByRole("main")).toContainText("There is nothing here");
  await page.getByRole("link", { name: "To the food" }).click();
  await expect(page.getByRole("article").first()).toBeVisible();
});

test.describe("from abroad", () => {
  test.use({ timezoneId: "America/New_York", sky: "" });

  test("the time is that of the city", async ({ logIn, page }) => {
    await page.clock.setFixedTime("2026-12-24T03:30:00Z"); // still the evening before in New York
    const user = await logIn({ city: "Pune" });
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toContainText("Good morning");
    const dish = (await user.dishes())[0]!;
    await user.post("/api/cart", { dish_id: dish.dish_id });
    const { confirmation_id } = await user.post("/api/orders/preview");
    const { order } = await user.post("/api/orders", { confirmation_id });
    order.placed_at = "2026-12-23T19:42:00Z";
    await page.route("/api/orders", (route) => route.fulfill({ json: [order] }));
    await page.goto("/orders");
    await expect(page.getByRole("main")).toContainText("Today, 1:12 am");
  });
});
