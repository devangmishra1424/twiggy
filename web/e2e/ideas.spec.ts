/** Ideas while typing into the search box. */

import AxeBuilder from "@axe-core/playwright";

import { expect, test } from "./user";

test("ideas while typing", async ({ logIn, page }) => {
  await logIn({ diet: "veg" });
  await page.goto("/");
  await expect(page.getByRole("article").first()).toBeVisible();
  const box = page.getByLabel(/Search for food/);
  const ideas = page.getByRole("listbox", { name: "Suggestions" }).getByRole("option");

  await box.fill("masala d");
  await expect(ideas.first()).toContainText("Masala Dosa");
  await page.waitForTimeout(400);
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  await box.press("Escape");
  await expect(ideas).toHaveCount(0);
  await expect(box).toHaveValue("masala d");
  await box.press("ArrowDown");
  await expect(ideas.first()).toBeVisible();
  await page.getByRole("heading", { level: 1 }).click(); // anywhere else
  await expect(ideas).toHaveCount(0);
  await expect(box).toHaveValue("masala d");

  await box.fill("dosa");
  await box.press("ArrowDown");
  await expect(ideas.first()).toHaveAttribute("aria-selected", "true");
  await box.press("Enter");
  await expect(page).toHaveURL(/q=\w*\+?Masala\+Dosa$/);
  await expect(page.getByRole("article").first()).toContainText("Masala Dosa");

  await box.fill("south");
  await ideas.filter({ hasText: "South Indian" }).first().click();
  await expect(page).toHaveURL(/\?cuisines=South\+Indian$/);
  await expect(box).toHaveValue("");

  await box.fill("chaat hub");
  await ideas.filter({ hasText: "Chaat Hub 1" }).first().click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Chaat Hub 1");
  await page.goBack();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Good");

  // Words that begin nothing on a menu are still something that Genie understands.
  await box.fill("surprise me");
  await expect(ideas).toHaveCount(1);
  await ideas.click();
  await expect(page.getByRole("log").getByText("surprise me", { exact: true })).toBeVisible();
});

test("no ideas for what this person can't have", async ({ logIn, page }) => {
  await logIn({ diet: "veg" });
  await page.goto("/");
  await expect(page.getByRole("article").first()).toBeVisible();
  await page.getByLabel(/Search for food/).fill("chick");
  const ideas = page.getByRole("listbox", { name: "Suggestions" }).getByRole("option");
  await expect(ideas).toHaveCount(1);
  await expect(ideas).toContainText("Ask Genie");
});

test("a mild day has its weather and a search too", async ({ logIn, page }) => {
  await logIn();
  await page.route("**/api/ideas", (route) =>
    route.fulfill({
      json: {
        weather: { kind: null, says: "It's 26° in Bengaluru" },
        searches: ["Street food for this weather"],
        messages: ["Surprise me"],
      },
    }),
  );
  await page.goto("/");
  const food = page.getByRole("main");
  await expect(food.getByText("It's 26° in Bengaluru")).toBeVisible();
  await expect(food.getByRole("link", { name: "Weather data from MET Norway" })).toBeVisible();
  await food.getByRole("button", { name: "Street food for this weather" }).click();
  await expect(page.getByText("I understood: street food")).toBeVisible();
  await expect(page.getByRole("article").first()).toContainText(/Bhel|Dabeli|Pav|Puri|Roll|Vada/);
});

test("searches for the weather", async ({ logIn, page }) => {
  await logIn({ diet: "veg" });
  const forTheRain = "Hot and crispy for the rain";
  await page.route("**/api/ideas", (route) =>
    route.fulfill({
      json: {
        weather: { kind: "rain", says: "It's raining in Bengaluru, 21°" },
        searches: [forTheRain, "Spicy under ₹300"],
        messages: [forTheRain, "Surprise me"],
      },
    }),
  );
  await page.goto("/");
  const food = page.getByRole("main");
  await expect(food.getByText("It's raining in Bengaluru, 21°")).toBeVisible();
  await expect(food.getByRole("link", { name: "Weather data from MET Norway" })).toHaveAttribute(
    "href",
    "https://api.met.no/",
  );
  await page.waitForTimeout(400);
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);

  await food.getByRole("button", { name: forTheRain }).first().click();
  await expect(page.getByText("I understood: crispy, good in the rain")).toBeVisible();
  await expect(page.getByLabel(/Search for food/)).toHaveValue(forTheRain);
  await expect(page.getByRole("article").first()).toContainText(/Vada|Dosa|Manchurian|Paneer|Pav/);

  await page.goto("/genie");
  await page.getByRole("log").getByRole("button", { name: forTheRain }).click();
  await expect(page.getByText(/good in the rain/)).toBeVisible();
});

test("searches for this hour", async ({ logIn, page }) => {
  await logIn({ city: "Mumbai" });
  await page.goto("/");
  const row = page.getByText(/^Try/);
  await expect(row.getByRole("button")).toHaveCount(4);
  const idea = await row.getByRole("button").first().innerText();
  await row.getByRole("button").first().click();
  await expect(page.getByLabel(/Search for food/)).toHaveValue(idea);
  await expect(page.getByRole("article").first()).toBeVisible();
  await expect(row).toHaveCount(0);
});
