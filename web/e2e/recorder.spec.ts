/** Talking to Genie in a browser that can't turn speech into words: the page records it, and the
 * server has it written down. The microphone gets a hum in syllables, which the test turns on and
 * off. */

import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";

import { expect, test } from "./user";

interface Device extends Window {
  mouth: GainNode;
  microphone: MediaStream;
  room: number; // how loud it is
  refusal?: string;
}

const inPage = <T>(page: Page, look: (device: Device) => T) =>
  page.evaluate(`(${look})(window)`) as Promise<T>;
const speak = (page: Page) => inPage(page, ({ mouth }) => void (mouth.gain.value = 0.3));
const pause = (page: Page) => inPage(page, ({ mouth }) => void (mouth.gain.value = 0));
const isMicrophoneOn = (page: Page) =>
  inPage(page, ({ microphone }) => microphone.getTracks().some((t) => t.readyState === "live"));

const microphone = (page: Page) => page.getByRole("button", { name: "Talk to Genie" });
const send = (page: Page) => page.getByRole("button", { name: "Send" });
const field = (page: Page) => page.getByLabel("Message to Genie");
const whoWritesItDown = (page: Page) => page.getByText("Your recording goes to Groq");

/** What the server gets, and what it answers. */
interface Heard {
  text: string;
  is_sure: boolean;
}
async function serverHears(page: Page, ...answers: (Heard | string)[]) {
  const recordings: { language: string | null; type: string }[] = [];
  await page.route("**/api/chat/speech?*", async (route) => {
    const url = new URL(route.request().url());
    recordings.push({
      language: url.searchParams.get("language"),
      type: route.request().headers()["content-type"]!,
    });
    const answer = answers.shift()!;
    await new Promise((later) => setTimeout(later, 1200)); // long enough to see it
    if (typeof answer === "string")
      await route.fulfill({ status: 503, json: { error: { code: "CANT_HEAR", message: answer } } });
    else await route.fulfill({ json: answer });
  });
  return recordings;
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    for (const name of ["SpeechRecognition", "webkitSpeechRecognition"])
      Reflect.deleteProperty(window, name);
    const device = window as unknown as Device;
    device.room = 0.003;
    navigator.mediaDevices.getUserMedia = async () => {
      if (device.refusal) throw new DOMException("", device.refusal);
      const sound = new AudioContext();
      const [hum, beat] = [sound.createOscillator(), sound.createOscillator()];
      const [syllables, mouth, room] = [sound.createGain(), sound.createGain(), sound.createGain()];
      const out = sound.createMediaStreamDestination();
      beat.type = "square"; // from -1 to 1, so the syllables go from 0 to 1
      beat.frequency.value = 4;
      const half = sound.createGain();
      half.gain.value = syllables.gain.value = 0.5;
      beat.connect(half).connect(syllables.gain);
      mouth.gain.value = 0;
      room.gain.value = device.room;
      hum.connect(syllables).connect(mouth).connect(out);
      hum.connect(room).connect(out);
      hum.start();
      beat.start();
      device.mouth = mouth;
      device.microphone = out.stream;
      return out.stream;
    };
  });
  await page.route("**/api/meta", async (route) => {
    const reply = await route.fetch();
    await route.fulfill({ json: { ...(await reply.json()), can_hear: true } });
  });
});

test("it hears when they are done, and sends their words", async ({ logIn, page }) => {
  const user = await logIn({ diet: "veg" });
  const recordings = await serverHears(page, { text: "Two masala dosas, please.", is_sure: true });
  await page.goto("/genie");
  await microphone(page).click();
  await expect(page.getByText("Listening…")).toBeVisible();
  await expect(whoWritesItDown(page)).toBeVisible();
  await expect(send(page)).toBeDisabled();
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);

  await speak(page);
  await expect(page.getByText("I hear you…")).toBeVisible();
  await pause(page);
  await page.waitForTimeout(500); // between two words
  await speak(page);
  await page.waitForTimeout(300);
  expect(recordings).toEqual([]);
  await pause(page);
  await expect(page.getByText("Writing it down…")).toBeVisible();
  expect(await isMicrophoneOn(page)).toBe(false);

  await user.said("Two masala dosas, please.");
  await user.answer();
  expect((await user.cart()).items[0]).toMatchObject({ quantity: 2 });
  expect(recordings).toEqual([{ language: "en", type: "audio/webm;codecs=opus" }]);
  await expect(field(page)).toBeVisible();
  await expect(whoWritesItDown(page)).toHaveCount(0);
});

test("without waiting for the pause, and in Hindi", async ({ logIn, page }) => {
  const user = await logIn({ diet: "veg" });
  const recordings = await serverHears(page, { text: "एक मसाला डोसा", is_sure: true });
  await page.goto("/genie");
  await microphone(page).click();
  await page.getByRole("button", { name: "Speak Hindi" }).click();
  await speak(page);
  await send(page).click();
  await user.said("एक मसाला डोसा");
  await user.answer();
  expect((await user.cart()).items[0]!.name).toContain("Masala Dosa");
  expect(recordings.map((one) => one.language)).toEqual(["hi"]);
});

test("what it isn't sure of waits for a look", async ({ logIn, page }) => {
  const user = await logIn();
  await serverHears(page, { text: "Yes.", is_sure: false });
  await page.goto("/genie");
  await user.say("idli please");
  await expect(await user.answer()).toContainText("Shall I place this order?");
  await microphone(page).click();
  await speak(page);
  await send(page).click();
  await expect(field(page)).toHaveValue("Yes.");
  await expect(page.getByText("Did I hear that right? Then send it.")).toBeVisible();
  expect(await user.orders()).toEqual([]);
  await send(page).click();
  await expect(await user.answer()).toContainText("is placed");
});

test("a short yes, in a silent room and in a loud one", async ({ logIn, page }) => {
  const user = await logIn();
  const yes = { text: "Yes.", is_sure: true };
  const recordings = await serverHears(page, yes, yes);
  await page.goto("/genie");
  for (const [n, room] of [0, 0.05].entries()) {
    await page.evaluate((loudness) => {
      (window as unknown as Device).room = loudness;
    }, room);
    await microphone(page).click();
    await expect(page.getByText("Listening…")).toBeVisible();
    await page.evaluate(() => {
      const { mouth } = window as unknown as Device;
      mouth.gain.setValueAtTime(0.4, mouth.context.currentTime);
      mouth.gain.setValueAtTime(0, mouth.context.currentTime + 0.4);
    });
    await expect.poll(() => recordings.length).toBe(n + 1);
    await expect(user.chat.getByText("Yes.", { exact: true })).toHaveCount(n + 1);
    await user.answer();
  }
});

test("a silent room and a click are nothing to send", async ({ logIn, page }) => {
  await logIn();
  const recordings = await serverHears(page);
  await page.goto("/genie");
  await microphone(page).click();
  await expect(page.getByText("Listening…")).toBeVisible();
  await page.evaluate(() => {
    const { mouth } = window as unknown as Device;
    mouth.gain.setValueAtTime(0.3, mouth.context.currentTime);
    mouth.gain.setValueAtTime(0, mouth.context.currentTime + 0.03);
  });
  await expect(page.getByText("I didn't hear anything.")).toBeVisible({ timeout: 12_000 });
  expect(recordings).toEqual([]);
  expect(await isMicrophoneOn(page)).toBe(false);
});

test("changing one's mind at any moment", async ({ logIn, page }) => {
  const user = await logIn();
  const words = { text: "two biryanis", is_sure: true };
  const recordings = await serverHears(page, words, words);
  await page.goto("/genie");
  await microphone(page).click();
  await speak(page);
  await expect(page.getByText("I hear you…")).toBeVisible();
  await page.getByRole("button", { name: "Stop listening" }).click();
  await expect(field(page)).toHaveValue("");
  await expect.poll(() => isMicrophoneOn(page)).toBe(false);
  expect(recordings).toEqual([]);

  await microphone(page).click();
  await speak(page);
  await send(page).click();
  await page.getByRole("button", { name: "Cancel" }).click();
  await page.waitForTimeout(1500); // The words come back meanwhile.
  await expect(field(page)).toHaveValue("");
  expect((await user.get<{ lines: [] }>("/api/chat")).lines).toEqual([]);
});

test("why it didn't work", async ({ logIn, page, expected }) => {
  expected.push(/503/);
  await logIn();
  const sorry = "I can't turn speech into words right now. Please type it.";
  await serverHears(page, sorry, { text: "", is_sure: true });
  await page.goto("/genie");
  await microphone(page).click();
  await speak(page);
  await send(page).click();
  await expect(page.getByText(sorry)).toBeVisible();

  await microphone(page).click();
  await speak(page);
  await send(page).click(); // only a noise, says the server
  await expect(page.getByText("I didn't hear anything.")).toBeVisible();

  for (const [refusal, text] of [
    ["NotAllowedError", "Allow it in your browser"],
    ["NotFoundError", "I can't find a microphone."],
    ["NotReadableError", "can't turn speech into words right now"],
  ] as const) {
    await page.evaluate((why) => {
      (window as unknown as Device).refusal = why;
    }, refusal);
    await microphone(page).click();
    await expect(page.getByText(text)).toBeVisible();
    await expect(field(page)).toBeVisible();
  }
});
