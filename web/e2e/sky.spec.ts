/** The app follows the hour and the weather outside the window, and can be held at another. */

import type { Page } from "@playwright/test";

import type { SkyReport } from "../src/api/types";
import { findings } from "./findings";
import { expect, test } from "./user";

const theme = (page: Page) => page.locator("html");
const theSky = (page: Page) => page.getByRole("button", { name: /^The sky:/ });

// At 6:30 and 18:15 the sun rises and sets, a few minutes off what it does in Bengaluru.
const report = (weather: Partial<SkyReport> = {}): SkyReport => ({
  city: "Bengaluru",
  sunrise: "2026-12-24T01:00:00Z",
  sunset: "2026-12-24T12:45:00Z",
  looks: null,
  feels: null,
  degrees: null,
  ...weather,
});

test.describe("as it is outside", () => {
  test.use({ sky: "" });

  for (const [at, phase, sky, greeting] of [
    ["2026-12-24T01:05:00Z", "dawn", "clear morning", "Good morning"],
    ["2026-12-24T05:00:00Z", "day", "clear day", "Good morning"],
    ["2026-12-24T12:00:00Z", "golden", "clear evening", "Good evening"],
    ["2026-12-24T17:00:00Z", "night", "clear night", "Good evening"],
  ] as const)
    test(`by the clock of the city: ${phase}`, async ({ logIn, page }) => {
      await page.route("/api/sky**", (route) => route.fulfill({ json: report() }));
      await page.clock.setFixedTime(at);
      await logIn();
      await page.goto("/");
      await expect(theme(page)).toHaveAttribute("data-phase", phase);
      await expect(theme(page)).toHaveAttribute("data-theme", phase === "night" ? "dark" : "light");
      await expect(theSky(page)).toHaveAccessibleName(new RegExp(`^The sky: ${sky}\\.`));
      await expect(page.getByRole("heading", { level: 1 })).toContainText(greeting);
    });

  test("rain outside is rain on the page", async ({ logIn, page }) => {
    const wet = report({ looks: "rain", feels: "rain", degrees: 22 });
    await page.route("/api/sky**", (route) => route.fulfill({ json: wet }));
    await page.clock.setFixedTime("2026-12-24T05:00:00Z");
    await logIn();
    await page.goto("/");
    await expect(theme(page)).toHaveAttribute("data-looks", "rain");
    await expect(page.locator(".sky-rain")).toBeVisible();
    await expect(page.locator("[data-weather=front] canvas")).toBeVisible(); // and on the page
    await theSky(page).click();
    const menu = page.getByRole("dialog", { name: "The sky" });
    await expect(menu).toContainText("The sky in Bengaluru");
    await expect(menu).toContainText("Rainy day, 22°");
    await expect(menu.getByRole("link", { name: "Weather: MET Norway" })).toBeVisible();
    expect(await findings(page)).toEqual([]);
  });
});

test.describe("held at another hour", () => {
  test.use({ sky: "" });

  test("anyone can look at the night, and come back", async ({ logIn, page }) => {
    await page.route("/api/sky**", (route) => route.fulfill({ json: report() }));
    await page.clock.setFixedTime("2026-12-24T05:00:00Z");
    await logIn();
    await page.goto("/");
    await expect(theme(page)).toHaveAttribute("data-theme", "light");
    await theSky(page).click();
    await page.getByText("Night", { exact: true }).click();
    await expect(theme(page)).toHaveAttribute("data-theme", "dark");
    await page.reload(); // this browser remembers it
    await expect(theme(page)).toHaveAttribute("data-theme", "dark");
    await theSky(page).click();
    await page.getByText("As it is outside", { exact: true }).click();
    await expect(theme(page)).toHaveAttribute("data-theme", "light");
  });

  test("the switch turns the lights off, and Auto gives them back to the sun", async ({
    logIn,
    page,
  }) => {
    await page.route("/api/sky**", (route) => route.fulfill({ json: report() }));
    await page.clock.setFixedTime("2026-12-24T05:00:00Z");
    await logIn();
    await page.goto("/");
    const lights = page.getByRole("switch", { name: "Dark theme" });
    await expect(lights).not.toBeChecked();
    await lights.click();
    await expect(lights).toBeChecked();
    await expect(theme(page)).toHaveAttribute("data-theme", "dark");
    await expect(theme(page)).toHaveAttribute("data-phase", "day"); // the sky is as it was
    await page.reload();
    await expect(theme(page)).toHaveAttribute("data-theme", "dark");
    await theSky(page).click();
    await page.getByText("Auto", { exact: true }).click();
    await expect(theme(page)).toHaveAttribute("data-theme", "light");
  });
});

test.describe("every mood, in either theme", () => {
  test.use({ sky: "" });

  for (const lights of ["light", "dark"])
    test(`can be read in the ${lights} theme`, async ({ logIn, page }) => {
      test.slow();
      await logIn();
      for (const mood of ["dawn", "day", "golden", "dusk", "night", "fog", "rain", "storm"]) {
        await page.goto("/icon.svg");
        await page.evaluate(
          ([held, chosen]) => {
            localStorage.setItem("twiggy-sky", held!);
            localStorage.setItem("twiggy-theme", chosen!);
          },
          [mood, lights],
        );
        await page.goto("/");
        await expect(theme(page)).toHaveAttribute("data-theme", lights);
        await expect(page.getByRole("article").first()).toBeVisible();
        expect(await findings(page), mood).toEqual([]);
      }
    });
});

test.describe("at night", () => {
  test.use({ sky: "night" });

  for (const path of ["/", "/?show=restaurants", "/restaurants/R001", "/plan?nonveg=2&jain=1"])
    test(`everyone can use ${path} in the dark`, async ({ logIn, page }) => {
      const user = await logIn();
      const [dish] = await user.dishes();
      await user.post("/api/cart", { dish_id: dish!.dish_id });
      await page.goto(path);
      await expect(page.locator("[aria-busy=true]")).toHaveCount(0);
      await expect(theme(page)).toHaveAttribute("data-theme", "dark");
      expect(await findings(page)).toEqual([]);
    });

  test("the cart, an order and the profile in the dark", async ({ logIn, page }) => {
    const user = await logIn();
    const [dish] = await user.dishes();
    await user.post("/api/cart", { dish_id: dish!.dish_id });
    await page.goto("/cart");
    await user.cartPanel.getByRole("button", { name: "Review order" }).click();
    const dialog = page.getByRole("dialog");
    await expect(dialog).toContainText(dish!.name);
    expect(await findings(page)).toEqual([]);
    await dialog.getByRole("button", { name: /^Place order/ }).click();
    await expect(page).toHaveURL(/\/orders\/ORD-/);
    await expect(page.locator("[data-petals]")).toHaveCount(1); // marigolds, once
    await expect(page.locator("[data-petals]")).toHaveCount(0, { timeout: 8000 });
    expect(await findings(page)).toEqual([]);
    for (const path of ["/orders", "/profile", "/genie", "/no/such/page"]) {
      await page.goto(path);
      await expect(page.locator("[aria-busy=true]")).toHaveCount(0);
      expect(await findings(page), path).toEqual([]);
    }
  });

  test("the cards in the chat in the dark", async ({ logIn, page }) => {
    const user = await logIn();
    await page.goto("/genie");
    await user.say("show me some dosas");
    await expect(await user.answer()).toContainText("Which one shall I add?");
    expect(await findings(page)).toEqual([]);
  });

  for (const path of ["/", "/login", "/signup"])
    test(`everyone can use ${path} before logging in, in the dark`, async ({ page }) => {
      await page.goto(path);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      await expect(theme(page)).toHaveAttribute("data-theme", "dark");
      expect(await findings(page)).toEqual([]);
    });
});

test.describe("less motion", () => {
  test.use({ sky: "rain", contextOptions: { reducedMotion: "reduce" } });

  test("a still sky, and nothing flies or falls", async ({ logIn, page }) => {
    const user = await logIn();
    const [dish] = await user.dishes();
    await page.goto("/");
    await expect(page.locator(".sky-rain")).toBeAttached();
    await expect(page.locator(".sky-rain")).toBeHidden();
    await expect(page.locator("[data-weather=front] canvas")).toHaveCount(0);
    await page.goto(`/restaurants/${dish!.restaurant_id}`);
    await user.card(dish!).getByRole("button", { name: "Add" }).click();
    await expect(page.locator(".flyer")).toHaveCount(0);
    await user.open("Cart");
    await user.cartPanel.getByRole("button", { name: "Review order" }).click();
    await page.getByRole("button", { name: /^Place order/ }).click();
    await expect(page).toHaveURL(/\/orders\/ORD-/);
    await expect(page.locator("[data-petals]")).toHaveCount(0);
  });
});
