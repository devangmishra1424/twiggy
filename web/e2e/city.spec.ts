/** The city in 3D: behind the greeting, full screen, and on an order's own page. */

import { findings } from "./findings";
import { expect, test } from "./user";

test.use({ city: true });

test.describe("standing still, as for someone who asked for less motion", () => {
  test.use({ contextOptions: { reducedMotion: "reduce" } });

  test("stands behind the greeting, and opens full screen", async ({ logIn, page }) => {
    await logIn();
    await page.goto("/?q=dosa");
    await expect(page.getByRole("article").first()).toBeVisible();
    await expect(page.locator("[data-city]")).toHaveCount(0); // a search needs the room
    await page.goto("/");
    await expect(page.locator("[data-city=hero] canvas")).toBeVisible();
    expect(await findings(page)).toEqual([]);
    await page.getByRole("link", { name: "Explore in 3D" }).click();
    await expect(page).toHaveURL(/\/city$/);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Bengaluru");
    await expect(page.locator("[data-city=full] canvas")).toBeVisible();
    await expect(page.getByRole("button", { name: "Your home" })).toBeVisible();
    expect(await findings(page)).toEqual([]);
  });

  test("a place says what it is, and leads to its menu", async ({ logIn, page }) => {
    await logIn();
    await page.goto("/city");
    const tag = page.locator("button.city-name:not(.city-name-home):not([data-tucked])").first();
    const name = (await tag.textContent())!;
    await tag.click();
    await expect(page).toHaveURL(/\/city\?place=R\d+$/);
    const card = page.getByRole("region", { name });
    await expect(card).toContainText(/Open|Closed now/);
    expect(await findings(page)).toEqual([]);
    await card.getByRole("link", { name: "See the menu" }).click();
    await expect(page).toHaveURL(/\/restaurants\/R\d+$/);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(name);
  });

  test("home is there too, and Escape puts its card away", async ({ logIn, page }) => {
    await logIn();
    await page.goto("/city");
    await page.getByRole("button", { name: "Your home" }).click();
    const card = page.getByRole("region", { name: "Your home" });
    await expect(card).toContainText("Food comes to");
    await page.keyboard.press("Escape");
    await expect(card).toHaveCount(0);
  });

  test("can be seen at any hour and in any weather", async ({ logIn, page }) => {
    await logIn();
    await page.goto("/city");
    await page.getByRole("button", { name: "Night", exact: true }).click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
    await expect(page.getByText("Clear night")).toBeVisible();
    expect(await findings(page)).toEqual([]);
    await page.getByRole("button", { name: "Rainy day" }).click();
    await expect(page.locator("html")).toHaveAttribute("data-looks", "rain");
    await page.getByRole("button", { name: "Right now" }).click();
    await expect(page.getByRole("button", { name: "Right now" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
  });

  test("an order on its way is followed through the town", async ({ logIn, page }) => {
    test.slow(); // the whole of an order, a minute in every second
    const user = await logIn();
    const [dish] = await user.dishes();
    await user.post("/api/cart", { dish_id: dish!.dish_id });
    const { confirmation_id } = await user.post("/api/orders/preview");
    const { order_id } = await user.post("/api/orders", { confirmation_id });
    await page.goto(`/orders/${order_id}`);
    const town = page.locator("[data-city=order]");
    await expect(town.locator("canvas")).toBeVisible();
    await expect(town.getByText("Your home")).toBeVisible();
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Enjoy your meal!", {
      timeout: 90_000,
    });
    await expect(town.locator("canvas")).toBeVisible(); // it stays while it is watched
    expect(await findings(page)).toEqual([]);
    await page.reload(); // an order long done has the simple road
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Enjoy your meal!");
    await expect(page.locator("[data-city]")).toHaveCount(0);
  });
});

test("moves by itself where motion is welcome, and can be turned", async ({ logIn, page }) => {
  test.slow(); // drawn by the processor on a test machine
  await logIn();
  await page.goto("/city");
  await expect(page.getByRole("button", { name: "Your home" })).toBeVisible({ timeout: 30_000 });
  await page.keyboard.press("ArrowLeft");
  await page.keyboard.press("+");
  await page.getByRole("link", { name: "Back to Explore" }).click();
  await expect(page.locator("[data-city=hero] canvas")).toBeVisible();
});

test("where 3D can't be drawn, the sky stays as it was", async ({ logIn, page }) => {
  await page.addInitScript(() => {
    const own = HTMLCanvasElement.prototype.getContext;
    Object.assign(HTMLCanvasElement.prototype, {
      getContext(this: HTMLCanvasElement, kind: "2d", options?: CanvasRenderingContext2DSettings) {
        return String(kind) === "webgl2" ? null : own.call(this, kind, options);
      },
    });
  });
  await logIn();
  await page.goto("/");
  await expect(page.getByRole("article").first()).toBeVisible();
  await expect(page.locator("[data-city]")).toHaveCount(0);
  await page.goto("/city");
  await expect(
    page.getByRole("heading", { name: "This browser can't draw the city" }),
  ).toBeVisible();
});
