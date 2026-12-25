import { useSyncExternalStore } from "react";

const calm = window.matchMedia("(prefers-reduced-motion: reduce)");

function subscribe(listener: () => void) {
  calm.addEventListener("change", listener);
  return () => calm.removeEventListener("change", listener);
}

/** Whether less motion was asked for. */
export const useCalm = () => useSyncExternalStore(subscribe, () => calm.matches);
