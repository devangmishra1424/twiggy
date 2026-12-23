/** The conversation with Genie. It lives outside of the screens, so an answer goes on while someone
 * looks at a menu. The server keeps it as well, and finishes an answer that nobody is reading. */

import { useQuery } from "@tanstack/react-query";

import { ApiError, call, readEvents, send } from "../api/client";
import { queries, showCart, showOrder } from "../api/queries";
import type { ChatEvent, ChatLine, Conversation } from "../api/types";
import { sayProblem } from "../ui/notice";

const KEY = ["chat"];
const LONGEST_ANSWER = 120_000;
let isReading = false; // while an answer comes in, what is on the screen is newer than the server's

const known = () => queries.getQueryData<Conversation>(KEY);

export const useChat = () =>
  useQuery({
    queryKey: KEY,
    queryFn: async () => (isReading ? known()! : await call<Conversation>("GET", "/api/chat")),
    // After a reload or a broken connection: look again until the server has finished the answer.
    refetchInterval: ({ state }) => (state.data?.answering && !isReading ? 1000 : false),
  });

/** False if the message did not get through. Then it belongs back into the box. */
export async function ask(message: string): Promise<boolean> {
  const before = known();
  if (!before || before.answering) return false;

  const answer: ChatLine = { role: "genie", text: "", events: [] };
  const lines = [...before.lines, { role: "user" as const, text: message, events: [] }];
  const show = (answering: boolean) =>
    queries.setQueryData<Conversation>(KEY, { lines: [...lines, { ...answer }], answering });

  isReading = true;
  show(true);
  let isTaken = false;
  try {
    const reply = await send("POST", "/api/chat", { message }, AbortSignal.timeout(LONGEST_ANSWER));
    isTaken = true;
    for await (const event of readEvents<ChatEvent>(reply)) {
      take(answer, event);
      show(event.type !== "done");
    }
  } catch (error) {
    if (!isTaken) {
      queries.setQueryData(KEY, before);
      sayProblem(error as ApiError);
    }
  } finally {
    isReading = false;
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
      showOrder(event);
      break;
  }
  answer.events = [...answer.events, event];
}

export async function startNewChat() {
  try {
    await call("DELETE", "/api/chat");
    queries.setQueryData<Conversation>(KEY, { lines: [], answering: false });
  } catch (error) {
    sayProblem(error as ApiError);
  }
}
