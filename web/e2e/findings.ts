import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";

/** What the axe rules find: contrast, names of buttons and fields, headings, landmarks and more. */
export async function findings(page: Page) {
  // Something that is still fading in has no colour of its own yet. What comes late from the
  // server starts to fade in late, so we wait for the animations, and not for a length of time.
  await page.waitForTimeout(400);
  await page.waitForFunction(() =>
    document.getAnimations().every((a) => {
      return a.playState !== "running" || a.effect?.getTiming().iterations === Infinity;
    }),
  );
  const { violations } = await new AxeBuilder({ page }).analyze();
  return violations.map(({ id, nodes }) => [id, ...nodes.map((node) => node.html)].join("\n"));
}
