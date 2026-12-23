import { SquarePen, Volume2, VolumeX } from "lucide-react";
import { useEffect, useRef } from "react";

import { queries, useIdeas, useMe } from "../api/queries";
import type { ChatLine } from "../api/types";
import { DIETS, listed } from "../ui/format";
import { Problem } from "../ui/States";
import { ask, startNewChat, useChat } from "./chat";
import { Lamp } from "./Lamp";
import { Message } from "./Message";
import { Say } from "./Say";
import { aloud, canSpeak, hush, read, whileOnScreen } from "./speak";

export function Genie({ heading: Heading = "h2" }: { heading?: "h1" | "h2" }) {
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

  useEffect(whileOnScreen, []);

  return (
    <section
      aria-label="Genie"
      className="flex min-h-0 flex-1 flex-col overflow-hidden rounded-3xl bg-leaf-950 text-white max-lg:rounded-t-4xl max-lg:rounded-b-none"
    >
      <header className="flex items-center gap-3 border-b border-leaf-800 px-4 py-2.5">
        <Lamp className="size-9" />
        <div className="min-w-0 flex-1 leading-tight">
          <Heading className="text-lg font-bold">Genie</Heading>
          <p className="truncate text-sm text-leaf-300">Orders only on your yes</p>
        </div>
        <div className="-mr-2 flex shrink-0 items-center">
          {canSpeak && <Voice last={isAnswering ? undefined : chat?.lines.at(-1)} />}
          {chat && chat.lines.length > 0 && (
            <button
              type="button"
              disabled={isAnswering}
              onClick={startNewChat}
              className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-2 text-sm text-leaf-200 hover:bg-leaf-800 disabled:opacity-40"
            >
              <SquarePen className="size-4" aria-hidden />
              New chat
            </button>
          )}
        </div>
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
        isAnswering={isAnswering}
        onSend={() => {
          follows.current = true;
        }}
      />
    </section>
  );
}

/** Whether answers are read aloud. Switched on, it starts with the one on the screen. */
function Voice({ last }: { last: ChatLine | undefined }) {
  const isOn = aloud.use() === "on";
  const Icon = isOn ? Volume2 : VolumeX;
  return (
    <button
      type="button"
      aria-label="Read answers aloud"
      aria-pressed={isOn}
      title={isOn ? "Answers are read aloud" : "Read answers aloud"}
      onClick={() => {
        aloud.set(isOn ? "off" : "on");
        if (isOn) hush();
        else if (last?.role === "genie") read(last);
      }}
      className="flex size-10 shrink-0 items-center justify-center rounded-full text-leaf-200 hover:bg-leaf-800 aria-pressed:text-turmeric-400"
    >
      <Icon className="size-5" aria-hidden />
    </button>
  );
}

function Welcome() {
  const { data: me } = useMe();
  const { data: ideas = [] } = useIdeas();
  return (
    <div className="space-y-4 py-2">
      <p className="text-lg leading-snug">
        Namaste{me && ` ${me.name.split(" ")[0]}`}! What do you feel like?
      </p>
      {me && (
        <p className="text-leaf-200">
          You eat {DIETS[me.diet].food}
          {me.allergens.length > 0 && `, without ${listed(me.allergens, "or")}`}. I keep to that.
          Say a dish, a price, a time or just a mood.
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        {ideas.map((idea) => (
          <button
            key={idea}
            type="button"
            onClick={() => ask(idea)}
            className="min-h-10 animate-rise rounded-full border border-leaf-700 px-4 py-1.5 text-left transition hover:border-turmeric-400 hover:text-turmeric-400"
          >
            {idea}
          </button>
        ))}
      </div>
    </div>
  );
}
