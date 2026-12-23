import { useSyncExternalStore } from "react";

const wide = window.matchMedia("(min-width: 64rem)"); // the same as `lg:` in Tailwind

function subscribe(listener: () => void) {
  wide.addEventListener("change", listener);
  return () => wide.removeEventListener("change", listener);
}

/** Whether the cart and Genie fit next to the page. */
export const useWide = () => useSyncExternalStore(subscribe, () => wide.matches);
