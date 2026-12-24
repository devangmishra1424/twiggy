/** Talking to Genie, with a microphone and a voice that the test controls. */

import type { Page } from "@playwright/test";

import { expect, test, type User } from "./user";

/** The page's own view of them, as a browser offers it. */
interface Device extends Window {
  ear?: { lang: string; hears: (...parts: string[]) => void; ends: (error?: string) => void };
  voice: string[];
}

test.beforeEach(({ page }) =>
  page.addInitScript(() => {
    const device = window as unknown as Device;
    device.voice = [];
    const speechSynthesis = {
      speak: ({ text, lang }: SpeechSynthesisUtterance) =>
        text.trim() && device.voice.push(`${lang}: ${text}`),
      cancel: () => device.voice.push("silence"),
    };
    Object.defineProperty(window, "speechSynthesis", {
      value: speechSynthesis,
      configurable: true,
    });

    class Ear extends EventTarget {
      lang = "";
      start = () => (device.ear = this);
      stop = () => this.ends();
      abort = () => this.ends("aborted");
      hears(...parts: string[]) {
        const results = parts.map((transcript) => [{ transcript }]);
        this.dispatchEvent(Object.assign(new Event("result"), { results }));
      }
      ends(error?: string) {
        delete device.ear;
        if (error) this.dispatchEvent(Object.assign(new Event("error"), { error }));
        this.dispatchEvent(new Event("end"));
      }
    }
    Object.assign(window, { SpeechRecognition: Ear, webkitSpeechRecognition: Ear });
  }),
);

const hear = (page: Page, ...parts: string[]) =>
  page.evaluate((words) => (window as unknown as Device).ear!.hears(...words), parts);
const endWith = (page: Page, error?: string) =>
  page.evaluate((why) => (window as unknown as Device).ear!.ends(why), error);
const language = (page: Page) => page.evaluate(() => (window as unknown as Device).ear?.lang);
/** What was read aloud since it was last silent. */
const voice = async (page: Page) => {
  const all = await page.evaluate(() => (window as unknown as Device).voice);
  return all.slice(all.lastIndexOf("silence") + 1).join(" ");
};

const microphone = (page: Page) => page.getByRole("button", { name: "Talk to Genie" });
const send = (page: Page) => page.getByRole("button", { name: "Send" });

async function sayAloud(user: User, words: string) {
  await microphone(user.page).click();
  await hear(user.page, words);
  await endWith(user.page); // the pause after it
  await user.said(words);
}

test("a whole order by voice, and the answers are read aloud", async ({ logIn, page }) => {
  const user = await logIn({ diet: "veg" });
  await page.goto("/genie");
  await microphone(page).click();
  await expect(page.getByText("Listening…")).toBeVisible();
  await expect(send(page)).toBeDisabled();
  await hear(page, "kadai paneer ");
  await expect(page.getByText("kadai paneer", { exact: true })).toBeVisible();
  await hear(page, "kadai paneer", "for me and my friend");
  await send(page).click(); // without waiting for the pause
  await user.said("kadai paneer for me and my friend");

  await user.answer();
  const [line] = (await user.cart()).items;
  expect(line).toMatchObject({ quantity: 2 });
  await expect.poll(() => voice(page)).toContain("Shall I place this order?");
  const said = await voice(page);
  expect(said).toContain(`2 ${line!.name}`);
  expect(said).toContain(`${line!.unit_price * 2} rupees`);
  expect(said).not.toMatch(/₹|\d min\b|_|search/); // nothing that nobody says

  await sayAloud(user, "yes");
  await expect(await user.answer()).toContainText("is placed");
  await expect.poll(() => voice(page)).toContain("Your order is placed");
  expect(await user.orders()).toHaveLength(1);
});

test("the dishes are read before the question about them", async ({ logIn, page }) => {
  const user = await logIn();
  await page.goto("/genie");
  await sayAloud(user, "show me dosas");
  await user.answer();
  await expect
    .poll(() => voice(page))
    .toMatch(/Number 1: .*Dosa.* from .*, \d+ rupees\..*Number 2: .*Number 3: .*\?/);
  await sayAloud(user, "number two");
  await expect(await user.answer()).toContainText("Shall I place this order?");
});

test("whole meals are read too, with what is in them", async ({ logIn, page }) => {
  const user = await logIn();
  await page.goto("/genie");
  await sayAloud(user, "plan a dinner for four");
  await user.answer();
  await expect
    .poll(() => voice(page))
    .toMatch(
      /Number 1: From .*, for \d+ rupees: \d .* and \d .*Number 3: From .*Which one shall I take\?/,
    );
  await sayAloud(user, "the last one");
  await expect(await user.answer()).toContainText("Shall I place this order?");
  const { items } = await user.cart();
  expect(items.reduce((sum, line) => sum + line.quantity, 0)).toBe(4);
});

test("changing one's mind sends nothing", async ({ logIn, page }) => {
  const user = await logIn();
  await page.goto("/genie");
  await microphone(page).click();
  await hear(page, "two biryanis");
  await page.getByRole("button", { name: "Stop listening" }).click();
  await expect(page.getByLabel("Message to Genie")).toHaveValue("");
  await expect(microphone(page)).toBeFocused();
  expect(await language(page)).toBeUndefined(); // the microphone is off
  expect((await user.get<{ lines: [] }>("/api/chat")).lines).toEqual([]);
});

test("why it didn't hear anything", async ({ logIn, page }) => {
  await logIn();
  await page.goto("/genie");
  for (const [error, text] of [
    [undefined, "I didn't hear anything."],
    ["not-allowed", "Allow it in your browser"],
    ["audio-capture", "I can't find a microphone."],
    ["network", "can't turn speech into words right now"],
  ] as const) {
    await microphone(page).click();
    await endWith(page, error);
    await expect(page.getByText(text)).toBeVisible();
    await expect(page.getByLabel("Message to Genie")).toBeVisible();
  }
  await microphone(page).click();
  await expect(page.getByRole("button", { name: "Close this message" })).toHaveCount(0);
  await endWith(page, "aborted"); // by the browser, for example for another page
  await expect(microphone(page)).toBeVisible();
  await expect(page.getByRole("button", { name: "Close this message" })).toHaveCount(0);
});

test("if the browser's own service fails, the server does it", async ({ logIn, page }) => {
  await page.route("**/api/meta", async (route) => {
    const reply = await route.fetch();
    await route.fulfill({ json: { ...(await reply.json()), can_hear: true } });
  });
  await page.addInitScript(() => {
    navigator.mediaDevices.getUserMedia = async () =>
      new AudioContext().createMediaStreamDestination().stream;
  });
  await logIn();
  await page.goto("/genie");
  const recorder = page.getByText("Your recording goes to Groq");
  await microphone(page).click();
  await endWith(page); // They said nothing, which is no reason.
  await microphone(page).click();
  await expect(recorder).toHaveCount(0);
  await endWith(page, "service-not-allowed");
  // Never on its own: the first words are lost, and "don't order" would become "order".
  await expect(page.getByText("Tap the microphone to try again")).toBeVisible();
  await expect(recorder).toHaveCount(0);
  await microphone(page).click();
  await expect(recorder).toBeVisible();
  expect(await language(page)).toBeUndefined();
});

test("half a sentence can be completed by hand", async ({ logIn, page }) => {
  await logIn();
  await page.goto("/genie");
  await microphone(page).click();
  await hear(page, "a masala dosa under");
  await endWith(page, "network");
  await expect(page.getByLabel("Message to Genie")).toHaveValue("a masala dosa under");
});

test("in Hindi, and the browser remembers it", async ({ logIn, page }) => {
  const user = await logIn({ diet: "veg" });
  await page.goto("/genie");
  await microphone(page).click();
  expect(await language(page)).toBe("en-IN");
  await page.getByRole("button", { name: "Speak Hindi" }).click();
  expect(await language(page)).toBe("hi-IN");
  await hear(page, "एक मसाला डोसा");
  await endWith(page);
  await user.said("एक मसाला डोसा");
  await user.answer();
  expect((await user.cart()).items[0]!.name).toContain("Masala Dosa");

  await page.reload();
  await microphone(page).click();
  expect(await language(page)).toBe("hi-IN");
  await expect(page.getByRole("button", { name: "Speak English" })).toBeVisible();
});

test("who types hears nothing, until they want to", async ({ logIn, page }) => {
  const user = await logIn();
  await page.goto("/genie");
  await user.say("idli please");
  await user.answer();
  expect(await voice(page)).toBe("");

  const toggle = page.getByRole("button", { name: "Read answers aloud" });
  await expect(toggle).toHaveAttribute("aria-pressed", "false");
  await toggle.click(); // it begins with the answer on the screen
  await expect(toggle).toHaveAttribute("aria-pressed", "true");
  expect(await voice(page)).toContain("Shall I place this order?");
  await toggle.click();
  expect(await voice(page)).toBe("");

  // Their choice also counts when they use the microphone later.
  await sayAloud(user, "make it two");
  await user.answer();
  expect(await voice(page)).toBe("");
});

test("it is silent while someone talks, and after they left", async ({ logIn, page }, {
  project,
}) => {
  const user = await logIn();
  await page.goto("/genie");
  await sayAloud(user, "idli please");
  await user.answer();
  await expect.poll(() => voice(page)).toContain("Shall I place this order?");
  await microphone(page).click();
  expect(await voice(page)).toBe("");
  await page.getByRole("button", { name: "Stop listening" }).click();

  test.skip(project.name !== "phone", "Genie stands beside every other page there");
  await page.route("/api/chat", async (route) => {
    await new Promise((later) => setTimeout(later, 700));
    await route.continue();
  });
  await sayAloud(user, "make it two");
  await page.getByRole("link", { name: "Cart" }).click();
  await expect(page.getByRole("status").first()).toHaveText("2"); // the answer has come
  expect(await voice(page)).toBe("");
});

test("a browser without either shows no button for it", async ({ logIn, page }) => {
  await page.addInitScript(() => {
    for (const name of ["SpeechRecognition", "webkitSpeechRecognition", "speechSynthesis"])
      Reflect.deleteProperty(window, name);
  });
  await logIn();
  await page.goto("/genie");
  await expect(page.getByLabel("Message to Genie")).toBeVisible();
  await expect(microphone(page)).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Read answers aloud" })).toHaveCount(0);
});
