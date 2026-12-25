import { useLayoutEffect } from "react";

import { remember } from "../store";
import { useSky } from "./sky";
import { useTheme } from "./theme";

/** Puts the hour, the weather and the theme on the page itself, where the stylesheet picks the
 * colours. What was shown is kept, so that the next visit starts in it (public/theme.js). */
export function SkyTheme() {
  const { phase, looks } = useSky();
  const theme = useTheme();
  useLayoutEffect(() => {
    Object.assign(document.documentElement.dataset, { phase, looks, theme });
    remember("twiggy-look", `${theme} ${phase} ${looks}`);
    const bar = document.querySelector('meta[name="theme-color"]');
    bar?.setAttribute("content", theme === "dark" ? "#08140f" : "#0b3a2a");
  }, [phase, looks, theme]);
  return null;
}
