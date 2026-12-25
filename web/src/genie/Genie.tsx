import { SquarePen, Volume2, VolumeX } from "lucide-react";
import { useEffect, useEffectEvent, useRef } from "react";

import { queries, useIdeas, useMe } from "../api/queries";
import type { ChatEvent, ChatLine } from "../api/types";
import lamp from "../assets/3d/lamp.webp";
import { AskBar } from "../ask/AskBar";
import { DIETS, listed } from "../ui/format";
import { Problem } from "../ui/States";
import { ask, startNewChat, useChat } from "./chat";
import { Lamp, Smoke } from "./Lamp";
import { Message } from "./Message";
import { aloud, canSpeak, hush, read, whileOnScreen } from "./speak";

interface Props {
  heading?: "h1" | "h2";
  /** On its own page. Elsewhere the one bar of the page talks to Genie. */
  withInput?: boolean;
}

export function Genie({ heading: Heading = "h2", withInput = false }: Props) {
  const { data: chat, error, refetch } = useChat();
  const isAnswering = chat?.answering ?? false;
  const messages = chat?.lines.length ?? 0;
  const hasChoice = offersChoice(chat?.lines.at(-1));
  const asksOverChoices = asksWithChoices(chat?.lines.at(-1));
  const choosable = isAnswering ? -1 : newestCards(chat?.lines ?? []);
  const log = useRef<HTMLDivElement>(null);
  const lines = useRef<HTMLDivElement>(null);
  const follows = useRef(true);
  const place = useRef(0);
  const known = useRef(0);

  // Follows the answer while it grows, unless someone has scrolled away to read. If there is
  // something to choose, it stays at the first words, because the best comes right below them.
  // Where an order waits for a yes, with other dishes under it, the yes is never out of sight.
  const follow = useEffectEvent((at: HTMLElement, all: HTMLElement) => {
    if (known.current !== messages) follows.current = true; // they have said something
    known.current = messages;
    if (!follows.current) return;
    const answer = all.querySelector(":scope > :last-child");
    const words = (hasChoice || asksOverChoices) && answer?.querySelector(":scope > p");
    const card = asksOverChoices && answer?.querySelector("[data-preview]");
    const view = at.getBoundingClientRect();
    const from = (element: Element) =>
      at.scrollTop + element.getBoundingClientRect().top - view.top - 12;
    let top = words ? from(words) : Infinity;
    if (card) {
      const foot = at.scrollTop + card.getBoundingClientRect().bottom - view.bottom + 12;
      top = Math.max(words ? top : from(card), foot);
    }
    place.current = Math.min(top, at.scrollHeight - at.clientHeight);
    at.scrollTo({ top: place.current });
  });
  useEffect(() => {
    const [at, all] = [log.current!, lines.current!];
    // The place for it changes as well: the cart above it grows, or a keyboard opens.
    const sizes = new ResizeObserver(() => follow(at, all));
    sizes.observe(at);
    sizes.observe(all);
    const stay = ({ target }: Event) => {
      // Whoever opens the list of tool calls wants to read it.
      if ((target as Element).closest("summary")) follows.current = false;
    };
    at.addEventListener("click", stay);
    return () => {
      sizes.disconnect();
      at.removeEventListener("click", stay);
    };
  }, []);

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
        <span className="relative shrink-0">
          <Lamp className="size-9" />
          {isAnswering && <Smoke />}
        </span>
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
        ref={log}
        role="log"
        aria-label="Conversation with Genie"
        aria-busy={isAnswering}
        onScroll={({ currentTarget: at }) => {
          const isAtEnd = at.scrollHeight - at.scrollTop - at.clientHeight < 40;
          const isWhereWeLeftIt = Math.abs(at.scrollTop - place.current) < 2;
          follows.current = isWhereWeLeftIt || (isAtEnd && !hasChoice && !asksOverChoices);
        }}
        // Without "overflow-anchor: none" the browser sometimes moves it as well.
        className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-4 py-4 [overflow-anchor:none] [scrollbar-color:var(--color-leaf-700)_transparent]"
      >
        <div ref={lines} className="space-y-5">
          {error && !chat && <Problem error={error} onRetry={refetch} />}
          {chat?.lines.length === 0 && <Welcome />}
          {chat?.lines.map((line, i) => {
            const isNewest = i === chat.lines.length - 1;
            return (
              <Message
                key={i}
                line={line}
                isNewest={isNewest}
                isWriting={isNewest && isAnswering}
                canChoose={i === choosable}
              />
            );
          })}
        </div>
      </div>

      {withInput && <AskBar place="chat" />}
    </section>
  );
}

/** Cards can be chosen from until an order is placed, or newer cards take their place. Genie
 * keeps them in mind that long, so a changed mind needs one tap. */
function newestCards(lines: ChatLine[]) {
  for (let i = lines.length - 1; i >= 0; i--) {
    const types = lines[i]!.events.map(({ type }) => type);
    if (types.includes("order")) return -1;
    if (types.includes("dishes") || types.includes("meals")) return i;
  }
  return -1;
}

function offersChoice(line: ChatLine | undefined) {
  const has = (...types: ChatEvent["type"][]) =>
    line?.events.some(({ type }) => types.includes(type)) ?? false;
  return has("dishes", "meals") && !has("preview", "order");
}

function asksWithChoices(line: ChatLine | undefined) {
  const types = line?.events.map(({ type }) => type) ?? [];
  return (
    types.includes("preview") &&
    !types.includes("order") &&
    types.some((type) => type === "dishes" || type === "meals")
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
  const { data: ideas } = useIdeas();
  return (
    <div className="space-y-4 py-2">
      <img src={lamp} alt="" className="mx-auto w-52 animate-float lg:hidden" />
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
        {ideas?.messages.map((idea) => (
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
