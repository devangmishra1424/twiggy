/** Who is logged in: a token, kept in the browser's storage. */

import { recall, remember, store } from "../store";

const KEY = "twiggy-token";

export const token = store(recall(KEY));
/** Why someone is on the start page again. */
export const reason = store("");

export function setToken(next: string | null, why = "") {
  remember(KEY, next);
  reason.set(why);
  token.set(next);
}

// Logged in or out in another tab: this one must not go on with the old account.
window.addEventListener("storage", (event) => {
  if (event.key === KEY && event.newValue !== token.get()) window.location.reload();
});
