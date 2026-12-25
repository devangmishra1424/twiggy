import { useLayoutEffect } from "react";

import { useSky } from "./sky";

/** Puts the hour and the weather on the page itself, where the stylesheet picks the colours. */
export function SkyTheme() {
  const { phase, looks } = useSky();
  useLayoutEffect(() => {
    const isNight = phase === "night";
    Object.assign(document.documentElement.dataset, {
      phase,
      looks,
      theme: isNight ? "night" : "day",
    });
    const bar = document.querySelector('meta[name="theme-color"]');
    bar?.setAttribute("content", isNight ? "#08140f" : "#0b3a2a");
  }, [phase, looks]);
  return null;
}
