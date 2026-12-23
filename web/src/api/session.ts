/** Who is logged in: a token, kept in the browser's storage. */

import { store } from "../store";

const KEY = "twiggy-token";

function stored(): string | null {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return null; // a browser that forbids storage. The login then lasts until a reload.
  }
}

export const token = store(stored());
/** Why someone is on the start page again. */
export const reason = store("");

export function setToken(next: string | null, why = "") {
  try {
    if (next) localStorage.setItem(KEY, next);
    else localStorage.removeItem(KEY);
  } catch {
    // See above.
  }
  reason.set(why);
  token.set(next);
}

// Logged in or out in another tab: this one must not go on with the old account.
window.addEventListener("storage", (event) => {
  if (event.key === KEY && event.newValue !== token.get()) window.location.reload();
});
