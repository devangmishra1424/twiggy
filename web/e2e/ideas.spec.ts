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
