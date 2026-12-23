/** Getting in, the profile, and getting out. */

import type { Catalogue, Order } from "../src/api/types";
import { expect, test } from "./user";

test("the sample people have had a few meals, all within their rules", async ({ request }) => {
  const { people } = await (await request.get("/api/meta")).json();
  for (const { key, budget } of people) {
    const { token } = await (await request.post("/api/auth/guest", { data: { like: key } })).json();
    const headers = { Authorization: `Bearer ${token}` };
    const orders: Order[] = await (await request.get("/api/orders", { headers })).json();
    const { dishes }: Catalogue = await (await request.get("/api/catalogue", { headers })).json();
    expect(orders).toHaveLength(4);
    for (const { total, items } of orders) {
      expect(total).toBeLessThanOrEqual(budget);
      for (const { dish_id } of items)
        expect(dishes.find((dish) => dish.dish_id === dish_id)?.blocked).toBeFalsy();
    }
  }
});

test("one tap on a sample person, and everything fits them", async ({ page }) => {
  await page.goto("/orders");
  await page.getByRole("button", { name: "Start as Asha" }).click();
  await expect(page.getByRole("heading", { name: "Your orders" })).toBeVisible(); // as asked for
  await page.getByRole("link", { name: "Explore" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Asha");
  await expect(page.getByRole("main")).toContainText("Vegetarian, no peanut, usually up to ₹400");
  await expect(page.getByRole("article").first()).toBeVisible();
  await expect(page.getByRole("img", { name: "Non-vegetarian" })).toHaveCount(0);
  await expect(page.getByRole("article").filter({ hasText: "peanut" })).toHaveCount(0);
});

test("sign up, log out and log in again", async ({ page, expected }) => {
  expected.push(/401/, /409/); // the wrong password, and the email that is taken
  const email = `e2e-${Date.now()}-${Math.random().toString(36).slice(2)}@example.com`;
  async function signUp() {
    await page.goto("/signup");
    await page.getByRole("radio", { name: "Jain" }).check();
    await page.getByRole("button", { name: "Tree nut" }).click();
    await page.getByRole("combobox", { name: "City", exact: true }).selectOption("Pune");
    await page.getByRole("combobox", { name: "Area", exact: true }).selectOption({ index: 1 });
    await page.getByLabel("Address").fill("5 Hill Road");
    await page.getByLabel("Usual budget").fill("450");
    await page.getByLabel("Name").fill("Test Person");
    await page.getByLabel("Email").fill(email);
    await page.getByLabel("Password").fill("a long password");
    await page.getByRole("button", { name: "Create my account" }).click();
  }
  await signUp();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Test");
  await expect(page.getByRole("main")).toContainText("Jain, no tree nut, usually up to ₹450");

  await page.getByRole("link", { name: /Your profile/ }).click();
  await expect(page.getByPlaceholder("House, street, landmark")).toHaveValue("5 Hill Road");
  await page.getByRole("button", { name: "Log out" }).click();
  await expect(page.getByRole("button", { name: "Start as Asha" })).toBeVisible();

  await signUp();
  await expect(page.getByRole("alert")).toContainText("already");

  await page.getByRole("link", { name: "Log in" }).click();
  await expect(page).toHaveTitle("Log in | Twiggy"); // the old page has a field for the email, too
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("a wrong password");
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.getByRole("alert")).toBeVisible();
  await page.getByLabel("Password").fill("a long password");
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Test");
});

test("a new allergy counts at once, also for the cart", async ({ logIn, page }) => {
  const user = await logIn();
  const [dish] = await user.dishes((one) => one.allergens.includes("dairy"));
  await user.post("/api/cart", { dish_id: dish!.dish_id });
  await page.goto("/profile");
  const save = page.getByRole("button", { name: "Save changes" });
  await expect(save).toHaveCount(0);
  await page.getByRole("button", { name: "Dairy" }).click();
  await save.click();
  await expect(page.getByRole("status").filter({ hasText: "Saved." })).toBeVisible();

  await user.open("Cart");
  await expect(user.cartPanel).toContainText("dairy, which is on your allergy list");
  await page.goto(`/restaurants/${dish!.restaurant_id}`);
  await page.getByText(/not for you$/).click();
  await expect(user.card(dish!)).toContainText("Not for you: contains dairy");
  await expect(user.card(dish!).getByRole("button")).toHaveCount(0);
});

test("a login that is no longer valid leads to the start page, and says why", async ({
  logIn,
  page,
  expected,
}) => {
  expected.push(/401/);
  const user = await logIn();
  await page.goto("/orders", { waitUntil: "networkidle" });
  await user.post("/api/auth/logout").catch(() => {}); // on another device, say
  await page.reload();
  await expect(page.getByRole("alert")).toContainText("log in again");
});

test("logging out in one tab logs out the other", async ({ logIn, page, context }) => {
  await logIn();
  await page.goto("/");
  const other = await context.newPage();
  await other.goto("/profile");
  await other.getByRole("button", { name: "Log out" }).click();
  await expect(page.getByRole("button", { name: "Start as Asha" })).toBeVisible();
});

test("a token for another assistant works", async ({ logIn, page, request }) => {
  await logIn();
  await page.goto("/profile");
  await page.getByRole("button", { name: "Make a token" }).click();
  await page.getByRole("button", { name: /^Copy: .*Cursor/ }).click(); // this browser forbids it
  await expect(page.getByText("The text is selected now")).toBeVisible();
  const settings = await page.evaluate(() => window.getSelection()!.toString());
  const { url, headers } = JSON.parse(settings).mcpServers.twiggy;
  const reply = await request.post(url, {
    headers: { ...headers, Accept: "application/json, text/event-stream" },
    data: { jsonrpc: "2.0", id: 1, method: "tools/list" },
  });
  expect(await reply.text()).toContain("place_order");
});
