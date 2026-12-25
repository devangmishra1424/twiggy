/** Someone who uses the site. Every test has a new account, so none disturbs another. */

import { expect, test as base, type APIRequestContext, type Page } from "@playwright/test";

import type { Cart, Catalogue, CatalogueDish, Order } from "../src/api/types";

export { expect };

interface Profile {
  diet?: "veg" | "jain" | "eggetarian" | "nonveg";
  allergens?: string[];
  city?: string;
  budget?: number;
}

export class User {
  constructor(
    readonly page: Page,
    readonly token: string,
    private readonly request: APIRequestContext,
    private readonly isPhone: boolean,
  ) {}

  /** What the server says, without the web app in between. */
  async get<T>(path: string): Promise<T> {
    const headers = { Authorization: `Bearer ${this.token}` };
    return (await this.request.get(path, { headers })).json();
  }
  async post(path: string, data?: unknown) {
    const headers = { Authorization: `Bearer ${this.token}` };
    const reply = await this.request.post(path, { headers, data });
    expect(reply.ok(), await reply.text()).toBe(true);
    return reply.json();
  }
  cart = () => this.get<Cart>("/api/cart");
  orders = () => this.get<Order[]>("/api/orders");

  /** Dishes that this user can order now, the cheapest first. */
  async dishes(where: (dish: CatalogueDish) => boolean = () => true): Promise<CatalogueDish[]> {
    const { dishes, restaurants } = await this.get<Catalogue>("/api/catalogue");
    const open = new Set(restaurants.filter((r) => r.is_open).map((r) => r.restaurant_id));
    return dishes
      .filter((dish) => open.has(dish.restaurant_id) && !dish.blocked && where(dish))
      .toSorted((a, b) => a.price - b.price);
  }

  /** The cart and Genie stand beside every page, or have a tab of their own on a phone. Beside a
   * page, the cart is brief until it is opened. */
  async open(what: "Cart" | "Genie") {
    if (this.isPhone) {
      await this.page.getByRole("link", { name: what }).last().click();
      if (what === "Genie") await expect(this.page.getByLabel("Message to Genie")).toBeVisible();
    } else if (what === "Cart") {
      const panel = this.cartPanel;
      const brief = panel.getByRole("button", { name: /Show your cart/ });
      const whole = panel.getByRole("button", { name: "Empty the cart" });
      if (!(await this.cart()).items.length) return;
      await expect(brief.or(whole).first()).toBeVisible();
      if (await brief.count()) await brief.click();
    }
  }
  /** Into Genie's own box on its page, or elsewhere into the one bar, sent to Genie. */
  async say(text: string) {
    const own = this.page.getByLabel("Message to Genie");
    const bar = this.page.getByLabel("Search for food, or ask Genie");
    await expect(own.or(bar).first()).toBeVisible();
    if (await own.count()) {
      await own.fill(text);
      await own.press("Enter");
    } else {
      await bar.fill(text);
      await this.page.getByRole("search").getByRole("button", { name: "Ask Genie" }).click();
    }
    await this.said(text);
  }
  /** Waits until this stands in the chat as the user's own words, typed or from a button. */
  async said(text: string) {
    await expect(this.chat.getByText(text, { exact: true }).last()).toBeVisible();
  }

  card = (dish: CatalogueDish) =>
    this.page.getByRole("article", { name: `${dish.name}, ₹${dish.price}`, exact: true });
  get cartPanel() {
    return this.page.getByRole("region", { name: "Your cart" });
  }
  get chat() {
    return this.page.getByRole("log");
  }
  /** Genie's answer to what was said last, once it is complete. */
  async answer() {
    await expect(this.chat).toHaveAttribute("aria-busy", "false");
    return this.chat.locator("> div > *").last();
  }
}

interface Fixtures {
  logIn: (profile?: Profile) => Promise<User>;
  /** Errors in the browser that a test expects. All others fail it. */
  expected: RegExp[];
  staysWhole: void;
}

interface Options {
  /** The hour that the sky is held at, so that a test looks the same at any time of day. Empty to
   * follow the clock and the weather, as the app does by itself. */
  sky: string;
  /** The 3D city is left out, so that tests of other things stay quick. Its own tests ask for it. */
  city: boolean;
}

export const test = base.extend<Fixtures & Options>({
  sky: ["day", { option: true }],
  city: [false, { option: true }],
  page: async ({ page, sky, city }, use) => {
    if (!city) await page.addInitScript(() => localStorage.setItem("twiggy-city", "off"));
    if (sky) {
      await page.addInitScript((held) => {
        if (localStorage.getItem("twiggy-sky") === null) localStorage.setItem("twiggy-sky", held);
      }, sky);
    }
    await use(page);
  },

  logIn: async ({ page, request }, use, { project }) => {
    await use(async (profile) => {
      const everything = { diet: "nonveg", allergens: [], city: "Bengaluru", budget: 5000 };
      const reply = await request.post("/api/eval/token", { data: { ...everything, ...profile } });
      const { token } = await reply.json();
      await page.goto("/icon.svg"); // some file of the site, to reach its storage
      await page.evaluate((mine) => localStorage.setItem("twiggy-token", mine), token);
      return new User(page, token, request, project.name === "phone");
    });
  },

  // oxlint-disable-next-line no-empty-pattern -- Playwright reads the pattern itself
  expected: async ({}, use) => use([]),
  staysWhole: [
    async ({ page, expected }, use) => {
      const check = watch(page, expected);
      await use();
      await check();
    },
    { auto: true },
  ],
});

/** Returns what to do at the end: to see that the page had no errors and still fits the screen. */
export function watch(page: Page, expected: RegExp[]) {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => message.type() === "error" && errors.push(message.text()));
  return async () => {
    expect(errors.filter((error) => !expected.some((one) => one.test(error)))).toEqual([]);
    // If anything sticks out, a phone makes the whole page wider, and its dialogs too.
    if (!(await page.locator("#root").count())) return; // the test never opened the app
    const { width } = page.viewportSize()!;
    expect(await page.evaluate(() => window.innerWidth), "width of the page").toBe(width);
  };
}
