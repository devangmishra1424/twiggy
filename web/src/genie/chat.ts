/** The conversation with Genie. It lives outside of the screens, so an answer goes on while someone
 * looks at a menu. The server keeps it as well, and finishes an answer that nobody is reading. */

import { useQuery } from "@tanstack/react-query";

import { ApiError, call, readEvents, send } from "../api/client";
import { queries, show, showCart, showOrder, showTogether } from "../api/queries";
import { token } from "../api/session";
import type { ChatEvent, ChatLine, Conversation } from "../api/types";
import { sayProblem } from "../ui/notice";
import { hush, read } from "./speak";
import { shower } from "../ui/motion";

const KEY = ["chat"];
const LONGEST_ANSWER = 120_000;

/** Who is reading an answer that comes in. What is on their screen is newer than the server's. */
let reader: string | null = null;
const isReading = () => reader !== null && reader === token.get();

const known = () => queries.getQueryData<Conversation>(KEY);
const fromServer = () => call<Conversation>("GET", "/api/chat");

export const useChat = () =>
  useQuery({
    queryKey: KEY,
    queryFn: async () => (isReading() ? known()! : await fromServer()),
    // After a reload or a broken connection: look again until the server has finished the answer.
    refetchInterval: ({ state }) => (state.data?.answering && !isReading() ? 1000 : false),
  });

/** False if the message did not get through. Then it belongs back into the box. */
export async function ask(message: string): Promise<boolean> {
  if (isReading() || known()?.answering) return false;
  hush();
  const mine = token.get();
  reader = mine;

  let before = known(); // nothing yet if someone is quicker than the first look at the server
  const question: ChatLine = { role: "user", text: message, events: [] };
  const answer: ChatLine = { role: "genie", text: "", events: [] };
  const draw = (answering: boolean) => {
    const lines = [...(before?.lines ?? []), question, { ...answer }];
    show<Conversation>(KEY, { lines, answering });
  };

  draw(true);
  let isTaken = false;
  try {
    before ??= await fromServer();
    const signal = AbortSignal.timeout(LONGEST_ANSWER);
    const reply = await send("POST", "/api/chat", { message }, { signal });
    isTaken = true;
    for await (const event of readEvents<ChatEvent>(reply)) {
      if (token.get() !== mine) return true; // logged out, and maybe in again as someone else
      take(answer, event);
      draw(event.type !== "done");
      if (event.type === "done") read(answer);
    }
  } catch (error) {
    if (!isTaken && token.get() === mine) {
      if (before) show(KEY, before);
      else void queries.resetQueries({ queryKey: KEY });
      sayProblem(error as ApiError);
    }
  } finally {
    if (reader === mine) reader = null;
  }
  // If the end is missing, this fetches it, and `useChat` goes on until it is there.
  if (!isTaken || known()?.answering) void queries.invalidateQueries({ queryKey: KEY });
  return isTaken;
}

function take(answer: ChatLine, event: ChatEvent) {
  switch (event.type) {
    case "text":
      answer.text += event.text;
      return;
    case "tool": {
      // Each call comes twice: when it starts, and when it ends.
      const others = answer.events.filter((e) => e.type !== "tool" || e.id !== event.id);
      answer.events = [...others, event];
      return;
    }
    case "cart":
      showCart(event);
      break;
    case "order":
      // One that was placed just now, not one that Genie is asked about later.
      if (event.status === "PLACED" && event.eta_minutes - event.minutes_left <= 1)
        shower(event.order_id);
      showOrder(event);
      break;
    case "together":
      showTogether(event);
      break;
  }
  answer.events = [...answer.events, event];
}

export async function startNewChat() {
  hush();
  try {
    await call("DELETE", "/api/chat");
    show<Conversation>(KEY, { lines: [], answering: false });
  } catch (error) {
    sayProblem(error as ApiError);
  }
}
