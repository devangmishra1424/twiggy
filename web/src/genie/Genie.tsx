import { SendHorizontal, SquarePen } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { queries, useMe } from "../api/queries";
import { DIETS, listed } from "../ui/format";
import { Problem } from "../ui/States";
import { ask, startNewChat, useChat } from "./chat";
import { Lamp } from "./Lamp";
import { Message } from "./Message";

const IDEAS = [
  "Something spicy under ₹300",
  "A light dinner that comes fast",
  "Dessert for four",
  "Surprise me",
];

export function Genie() {
  const { data: chat, error, refetch } = useChat();
  const isAnswering = chat?.answering ?? false;
  const list = useRef<HTMLDivElement>(null);
  const follows = useRef(true);
  const lastTop = useRef(0);

  // Follows the answer while it grows, unless someone has scrolled up to read.
  useEffect(() => {
    if (follows.current) list.current?.scrollTo({ top: list.current.scrollHeight });
  });

  // An answer can change the cart, also one that nobody watched.
  useEffect(() => {
    if (!isAnswering) void queries.invalidateQueries({ queryKey: ["cart"] });
  }, [isAnswering]);

  return (
    <section
      aria-label="Genie"
      className="flex min-h-0 flex-1 flex-col overflow-hidden rounded-3xl bg-leaf-950 text-white max-lg:rounded-t-4xl max-lg:rounded-b-none"
    >
      <header className="flex items-center gap-3 border-b border-leaf-800 px-4 py-2.5">
        <Lamp className="size-9" />
        <div className="min-w-0 flex-1 leading-tight">
          <h2 className="text-lg font-bold">Genie</h2>
          <p className="truncate text-sm text-leaf-300">Orders only on your yes</p>
        </div>
        {chat && chat.lines.length > 0 && (
          <button
            type="button"
            disabled={isAnswering}
            onClick={startNewChat}
            className="inline-flex items-center gap-1.5 rounded-full px-3 py-2 text-sm text-leaf-200 hover:bg-leaf-800 disabled:opacity-40"
          >
            <SquarePen className="size-4" aria-hidden />
            New chat
          </button>
        )}
      </header>

      <div
        ref={list}
        role="log"
        aria-label="Conversation with Genie"
        aria-busy={isAnswering}
        onScroll={({ currentTarget: at }) => {
          const isAtEnd = at.scrollHeight - at.scrollTop - at.clientHeight < 40;
          if (isAtEnd || at.scrollTop < lastTop.current) follows.current = isAtEnd;
          lastTop.current = at.scrollTop;
        }}
        className="min-h-0 flex-1 space-y-5 overflow-y-auto overscroll-contain px-4 py-4 [scrollbar-color:var(--color-leaf-700)_transparent]"
      >
        {error && !chat && <Problem error={error} onRetry={refetch} />}
        {chat?.lines.length === 0 && <Welcome />}
        {chat?.lines.map((line, i) => {
          const isNewest = i === chat.lines.length - 1;
          return (
            <Message key={i} line={line} isNewest={isNewest} isWriting={isNewest && isAnswering} />
          );
        })}
      </div>

      <Say
        isAnswering={isAnswering || !chat}
        onSend={() => {
          follows.current = true;
        }}
      />
    </section>
  );
}

function Welcome() {
  const { data: me } = useMe();
  return (
    <div className="space-y-4 py-2">
      <p className="text-lg leading-snug">
        Namaste{me && ` ${me.name.split(" ")[0]}`}! What do you feel like?
      </p>
      {me && (
        <p className="text-leaf-200">
          {me.diet === "nonveg"
            ? "You eat everything"
            : `You eat ${DIETS[me.diet].name.toLowerCase()}`}
          {me.allergens.length > 0 && `, without ${listed(me.allergens, "or")}`}. I keep to that.
          Say a dish, a price, a time or just a mood.
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        {IDEAS.map((idea) => (
          <button
            key={idea}
            type="button"
            onClick={() => ask(idea)}
            className="min-h-10 rounded-full border border-leaf-700 px-4 py-1.5 text-left transition hover:border-turmeric-400 hover:text-turmeric-400"
          >
            {idea}
          </button>
        ))}
      </div>
    </div>
  );
}

function Say({ isAnswering, onSend }: { isAnswering: boolean; onSend: () => void }) {
  const [text, setText] = useState("");
  return (
    <form
      onSubmit={async (event) => {
        event.preventDefault();
        const message = text.trim();
        if (!message || isAnswering) return;
        onSend();
        setText("");
        if (!(await ask(message))) setText((typed) => typed || message);
      }}
      className="m-3 mt-0 flex items-center gap-2 rounded-full bg-leaf-800 p-1.5 pl-5 focus-within:ring-2 focus-within:ring-turmeric-400"
    >
      <input
        aria-label="Message to Genie"
        placeholder={isAnswering ? "Genie is answering…" : "I feel like…"}
        enterKeyHint="send"
        autoComplete="off"
        maxLength={500}
        value={text}
        onChange={(event) => setText(event.target.value)}
        className="min-w-0 flex-1 bg-transparent py-2 outline-none placeholder:text-leaf-300"
      />
      <button
        type="submit"
        aria-label="Send"
        disabled={isAnswering || !text.trim()}
        className="flex size-10 items-center justify-center rounded-full bg-turmeric-400 text-ink transition hover:bg-turmeric-300 active:scale-95 disabled:bg-leaf-700 disabled:text-leaf-300"
      >
        <SendHorizontal className="size-5" aria-hidden />
      </button>
    </form>
  );
}
