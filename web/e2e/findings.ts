import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";

/** What the axe rules find: contrast, names of buttons and fields, headings, landmarks and more. */
export async function findings(page: Page) {
  await page.waitForTimeout(400); // until everything has faded in
  const { violations } = await new AxeBuilder({ page }).analyze();
  return violations.map(({ id, nodes }) => [id, ...nodes.map((node) => node.html)].join("\n"));
}
