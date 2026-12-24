/** Calls to the server. Whatever goes wrong becomes an ApiError with a text for people. */

import { setToken, token } from "./session";

const LONGEST_WAIT = 90_000; // a free server that fell asleep takes about a minute to start
const LONGEST_SILENCE = 25_000; // in a stream. The server says something every ten seconds.

export class ApiError extends Error {
  constructor(
    readonly code: string,
    message: string,
    /** The order that a used confirmation id belongs to. */
    readonly orderId?: string,
  ) {
    super(message);
  }

  /** Worth trying again without changing anything. */
  get isTemporary() {
    return ["NO_CONNECTION", "SERVER_ERROR", "TRY_AGAIN"].includes(this.code);
  }
}

interface How {
  signal?: AbortSignal;
  /** Another token than that of the login, such as a friend's. Null for none at all. */
  as?: string | null;
}

/** The reply as it is, also for the streams. */
export async function send(
  method: string,
  path: string,
  body?: unknown,
  { signal = AbortSignal.timeout(LONGEST_WAIT), as = token.get() }: How = {},
): Promise<Response> {
  const headers: Record<string, string> = {};
  if (as) headers.Authorization = `Bearer ${as}`;
  const isRecording = body instanceof Blob;
  if (body !== undefined) headers["Content-Type"] = isRecording ? body.type : "application/json";
  const sent = isRecording ? body : JSON.stringify(body);

  let reply: Response;
  try {
    reply = await fetch(path, { method, headers, body: sent, signal });
  } catch {
    throw new ApiError("NO_CONNECTION", "I can't reach Twiggy. Check your connection.");
  }
  if (reply.ok) return reply;

  const refusal = (await reply.json().catch(() => null))?.error;
  if (reply.status === 401 && as && as === token.get()) {
    setToken(null, "Your login is no longer valid. Please log in again.");
  }
  throw new ApiError(
    refusal?.code ?? "SERVER_ERROR",
    refusal?.message ?? "Something went wrong on our side. Please try again.",
    refusal?.order_id,
  );
}

export async function call<T>(method: string, path: string, body?: unknown, how?: How): Promise<T> {
  const reply = await send(method, path, body, how);
  return reply.status === 204 ? (undefined as T) : reply.json();
}

/** For a connection that broke without a sign, as when a phone changes its network. */
async function inTime<T>(work: Promise<T>): Promise<T> {
  let timer = 0;
  const silence = new Promise<never>((_, reject) => {
    timer = window.setTimeout(() => reject(new Error("The server went silent.")), LONGEST_SILENCE);
  });
  return Promise.race([work, silence]).finally(() => window.clearTimeout(timer));
}

const DATA = "data: "; // Everything else is only a sign that the connection still works.

/** Server-sent events, one JSON object each. `EventSource` can't send our token, so by hand. */
export async function* readEvents<T>(reply: Response): AsyncGenerator<T> {
  const reader = reply.body!.pipeThrough(new TextDecoderStream()).getReader();
  let waiting = "";
  try {
    for (;;) {
      const { done, value } = await inTime(reader.read());
      if (done) return;
      const events = (waiting + value).split("\n\n");
      waiting = events.pop()!;
      for (const event of events)
        if (event.startsWith(DATA)) yield JSON.parse(event.slice(DATA.length));
    }
  } finally {
    reader.cancel().catch(() => {}); // when nobody reads on
  }
}
