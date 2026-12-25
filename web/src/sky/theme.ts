/** Light or dark. It follows the sun until someone chooses for themselves. */

import { kept } from "../store";
import { useSky, type Phase } from "./sky";

export type Theme = "light" | "dark";

/** Empty while it follows the sky. */
export const themeChoice = kept<"" | Theme>("twiggy-theme", "");

export const themeFor = (choice: "" | Theme, phase: Phase): Theme =>
  choice || (phase === "night" ? "dark" : "light");

export function useTheme(): Theme {
  const choice = themeChoice.use();
  const { phase } = useSky();
  return themeFor(choice, phase);
}
