import { flushSync } from "react-dom";

import { isCalm } from "../ui/motion";

/** A new sky or theme opens out in a circle from whatever was tapped. */
export function reveal(apply: () => void, from: Element) {
  if (!document.startViewTransition || isCalm()) return apply();
  const { left, top, width, height } = from.getBoundingClientRect();
  const root = document.documentElement;
  root.style.setProperty("--reveal-x", `${left + width / 2}px`);
  root.style.setProperty("--reveal-y", `${top + height / 2}px`);
  root.dataset.reveal = "";
  const done = () => delete root.dataset.reveal;
  void document.startViewTransition(() => flushSync(apply)).finished.then(done, done);
}
