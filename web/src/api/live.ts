/** Follows something on the server: how it is now, and again at every change. */

import { ApiError, readEvents, send } from "./client";

const LONGEST_START = 90_000; // a free server that fell asleep takes about a minute
const AGAIN_AFTER = 3000;
const LONGEST_PAUSE = 30_000;

interface How<T> {
  take: (now: T) => void;
  /** A friend's token instead of the login. */
  as?: string;
  /** The server will not say more, however often it is asked. */
  onRefused?: (why: ApiError) => void;
}

/** For as long as the page can be seen. A browser has few connections, and a phone in a pocket
 * needs none. Returns what ends it. */
export function follow<T>(path: string, { take, as, onRefused }: How<T>): () => void {
  let stop = new AbortController();

  function begin() {
    stop.abort();
    stop = new AbortController();
    if (document.visibilityState === "visible") void listen(stop.signal);
  }

  async function listen(stopped: AbortSignal) {
    let pause = AGAIN_AFTER;
    while (!stopped.aborted) {
      const line = new AbortController();
      const hangUp = () => line.abort();
      stopped.addEventListener("abort", hangUp);
      const isTooLong = setTimeout(hangUp, LONGEST_START);
      try {
        const reply = await send("GET", path, undefined, { signal: line.signal, as });
        clearTimeout(isTooLong);
        for await (const now of readEvents<T>(reply)) {
          if (stopped.aborted) return;
          take(now);
          pause = AGAIN_AFTER;
        }
      } catch (error) {
        if (stopped.aborted) return;
        if (error instanceof ApiError && !error.isTemporary) {
          onRefused?.(error);
          return;
        }
        // The connection broke, or the server restarted. Another try costs nothing.
      } finally {
        clearTimeout(isTooLong);
        stopped.removeEventListener("abort", hangUp);
        hangUp();
      }
      await new Promise((resolve) => setTimeout(resolve, pause));
      pause = Math.min(2 * pause, LONGEST_PAUSE);
    }
  }

  document.addEventListener("visibilitychange", begin);
  begin();
  return () => {
    document.removeEventListener("visibilitychange", begin);
    stop.abort();
  };
}
