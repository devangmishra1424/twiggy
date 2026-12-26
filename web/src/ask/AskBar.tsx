/** The one bar of Twiggy. It searches the dishes and it talks to Genie, typed or spoken, and before
 * anything is sent its buttons show where the words will go. */

import { Mic, Search, SendHorizontal, Sparkles, X } from "lucide-react";
import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { useNavigate } from "react-router";

import { ask, useChat } from "../genie/chat";
import {
  finishListening,
  heard,
  listen,
  spokenLanguage,
  stopListening,
  useEar,
} from "../genie/hear";
import { Lamp, Smoke } from "../genie/Lamp";
import { recorderIs } from "../genie/recorder";
import { useWide } from "../ui/useWide";
import { asksGenie } from "./route";
import { typedToFind, useSearch } from "./search";
import { useSuggestions, type Suggestion } from "./suggestions";
import { leftTheBar } from "./where";

const LONGEST = 500; // characters, as on the server
const UNTIL_THE_WORDS = {
  waiting: "Listening…",
  hearing: "I hear you…",
  writing: "Writing it down…",
};

interface Props {
  /** What is searched for now. */
  words?: string;
  /** On the sky of the explore page, in the header, or at the foot of Genie's own page. */
  place: "sky" | "header" | "chat";
}

export function AskBar({ words = "", place }: Props) {
  const isChat = place === "chat";
  const [typedToChat, setTypedToChat] = useState("");
  const typedOnPage = typedToFind.use();
  const text = isChat ? typedToChat : typedOnPage;
  const show = isChat ? setTypedToChat : typedToFind.set;

  const [chosen, choose] = useState<number | null>(null); // -1 is the box, null a closed list
  const [isPicked, setPicked] = useState(false); // the lamp was tapped while the bar was empty
  const box = useRef<HTMLInputElement>(null);
  const isWide = useWide();
  const goTo = useNavigate();
  const { search: find, cuisine } = useSearch();

  const { data: chat } = useChat();
  const isAnswering = chat?.answering ?? false;
  const isAsked =
    !isAnswering && Boolean(chat?.lines.at(-1)?.events.some((e) => e.type === "question"));
  const toGenie = isChat || isPicked || isAsked || asksGenie(text);

  const ear = useEar();
  const spoken = heard.use();
  const isListening = spoken !== null;
  const recorder = recorderIs.use();
  const isMicOn = isListening && recorder !== "writing";
  useStopWithTheLastBar();

  function search(next: string) {
    choose(null);
    setPicked(false);
    find(next);
    box.current?.blur(); // a phone's keyboard would cover what was found
  }

  async function tell(message: string) {
    choose(null);
    if (!message || isAnswering) return;
    setPicked(false);
    show(isChat ? "" : words);
    if (!isChat) {
      box.current?.blur();
      if (!isWide) void goTo("/genie");
    }
    // What didn't get through goes back into the bar, unless something new stands there.
    if (!(await ask(message)) && !box.current?.value) show(message);
  }

  const startListening = () =>
    ear &&
    listen(ear, (said, isWhole) => {
      if (isWhole) return void tell(said.slice(0, LONGEST));
      setPicked(true); // it broke off, so they can complete it
      show(said);
    });

  const ideas = useSuggestions(isChat || chosen === null ? "" : text, {
    search,
    cuisine,
    tell: (said) => void tell(said),
  });
  const isOpen = ideas.length > 0;
  function pick(idea: Suggestion) {
    show(words);
    choose(null);
    idea.go();
  }

  function onKeyDown(event: KeyboardEvent) {
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (step) {
      event.preventDefault();
      const places = ideas.length + 1;
      choose((now) => (now === null ? -1 : ((now + 1 + step + places) % places) - 1));
    } else if (event.key === "Escape" && (isOpen || isPicked)) {
      event.preventDefault(); // which would also empty the box
      choose(null);
      setPicked(false);
    }
  }

  const looks = LOOKS[place];
  return (
    <div data-ask={!isChat || undefined} onBlur={leftTheBar} className="relative z-20">
      <form
        data-say={isChat || undefined} // a notice then stands above it
        onSubmit={(event) => {
          event.preventDefault();
          const idea = ideas[chosen ?? -1];
          if (isListening) finishListening();
          else if (idea) pick(idea);
          else if (toGenie) void tell(text.trim());
          else search(text.trim());
        }}
        className={looks.form}
      >
        {place === "sky" &&
          (toGenie ? (
            <Sparkles className="size-5 shrink-0 text-turmeric-800 max-sm:hidden" aria-hidden />
          ) : (
            <Search className="size-5 shrink-0 text-leaf-600 max-sm:hidden" aria-hidden />
          ))}
        {isListening ? (
          <p className="min-w-0 flex-1 truncate py-2 text-left [direction:rtl]">
            {/* The newest words are at the end, so a long sentence is cut off at its start. */}
            <bdi dir="ltr">{spoken || UNTIL_THE_WORDS[recorder]}</bdi>
          </p>
        ) : (
          <input
            ref={box}
            type={isChat ? "text" : "search"}
            role={isChat ? undefined : "combobox"}
            aria-expanded={isChat ? undefined : isOpen}
            aria-controls={isOpen ? "ideas" : undefined}
            aria-autocomplete={isChat ? undefined : "list"}
            aria-activedescendant={ideas[chosen ?? -1] && `idea-${chosen}`}
            autoComplete="off"
            enterKeyHint={toGenie ? "send" : "search"}
            aria-label={isChat ? "Message to Genie" : "Search for food, or ask Genie"}
            placeholder={
              isChat
                ? isAnswering
                  ? "Genie is answering…"
                  : "I feel like…"
                : isAsked
                  ? "Reply to Genie…"
                  : isPicked
                    ? "Ask Genie anything…"
                    : "Search, or ask Genie…"
            }
            maxLength={isChat ? LONGEST : 200}
            value={text}
            onChange={(event) => {
              show(event.target.value);
              choose(-1);
            }}
            onKeyDown={onKeyDown}
            onBlur={() => choose(null)}
            className={looks.input}
          />
        )}
        {text && !isListening && !isChat && (
          <button
            type="button"
            aria-label="Clear the search"
            onClick={() => {
              search("");
              box.current?.focus();
            }}
            className={looks.quiet}
          >
            <X className="size-5" aria-hidden />
          </button>
        )}
        {isMicOn && <Language onChange={startListening} isDark={isChat} />}
        {/* On a phone the microphone gives way to typed words. */}
        {ear && (isChat || isWide || isListening || !text) && (
          <button
            type="button"
            aria-label={isMicOn ? "Stop listening" : isListening ? "Cancel" : "Talk to Genie"}
            aria-disabled={isAnswering}
            onClick={() => {
              if (isListening) stopListening();
              else if (!isAnswering) void startListening();
            }}
            className={`relative ${looks.quiet} aria-disabled:opacity-40 ${isMicOn ? "!bg-chilli-600 !text-white" : ""}`}
          >
            {isMicOn && (
              <span className="absolute inset-0 animate-ping rounded-full bg-chilli-600 opacity-40" />
            )}
            {isListening && !isMicOn ? (
              <X className="size-5" aria-hidden />
            ) : (
              <Mic className="relative size-5" aria-hidden />
            )}
          </button>
        )}
        {isChat ? (
          <button
            type="submit"
            aria-label="Send"
            disabled={isListening ? !spoken && recorder !== "hearing" : isAnswering || !text.trim()}
            className="flex size-10 shrink-0 items-center justify-center rounded-full bg-turmeric-400 text-on-accent transition hover:bg-turmeric-300 active:scale-95 disabled:bg-leaf-700 disabled:text-leaf-300"
          >
            <SendHorizontal className="size-5" aria-hidden />
          </button>
        ) : (
          <>
            {!isListening && text && (
              <button
                type="button"
                aria-label="Search"
                onClick={() => search(text.trim())}
                className={toGenie ? looks.other : looks.main}
              >
                <Search className={`size-5 ${looks.searchIcon}`} aria-hidden />
                <span className={looks.searchWord}>Search</span>
              </button>
            )}
            <button
              type="button"
              aria-label={isListening ? "Send" : "Ask Genie"}
              title={isListening ? "Send" : "Ask Genie"}
              onClick={() => {
                if (isListening) return finishListening();
                if (text.trim()) return void tell(text.trim());
                if (!isWide) return void goTo("/genie", { viewTransition: true });
                setPicked((now) => !now);
                box.current?.focus();
              }}
              className={`relative flex shrink-0 items-center gap-1.5 rounded-full font-semibold transition active:scale-95 ${
                toGenie && (text.trim() || isPicked)
                  ? "bg-turmeric-400 text-on-accent sm:pr-4"
                  : "hover:scale-105"
              }`}
            >
              <Lamp className={looks.lamp} />
              {isAnswering && <Smoke />}
              {toGenie && (text.trim() || isPicked) && place === "sky" && (
                <span className="max-sm:hidden">Ask Genie</span>
              )}
            </button>
          </>
        )}
      </form>
      {isListening && ear === "server" && (
        <p
          className={`absolute right-0 z-10 max-w-sm rounded-2xl bg-surface px-4 py-2 text-sm text-muted shadow-lift ${isChat ? "bottom-full mb-2" : "top-full mt-2"}`}
        >
          Your recording goes to Groq, an AI service that writes it down. Twiggy doesn't keep it.
        </p>
      )}
      {isOpen && (
        <div
          id="ideas"
          role="listbox"
          aria-label="Suggestions"
          className="absolute inset-x-0 top-full z-10 mt-2 animate-rise overflow-hidden rounded-3xl bg-surface py-2 text-ink shadow-lift"
        >
          {ideas.map((idea, i) => (
            <button
              key={idea.name}
              id={`idea-${i}`}
              type="button"
              role="option"
              aria-selected={i === chosen}
              tabIndex={-1} // the arrow keys lead here
              onMouseDown={(event) => event.preventDefault()} // the box keeps the focus
              onClick={() => pick(idea)}
              className={`flex w-full items-center gap-3 px-5 py-1.5 text-left ${i === chosen ? "bg-tint" : "hover:bg-wash"}`}
            >
              {idea.picture}
              <span className="min-w-0 leading-tight">
                <span className="block truncate font-semibold">{idea.name}</span>
                <span className="block truncate text-sm text-muted">{idea.hint}</span>
              </span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

const QUIET =
  "flex shrink-0 items-center justify-center rounded-full transition active:scale-95 size-10";

const LOOKS = {
  sky: {
    form: "flex items-center gap-1.5 rounded-full bg-surface p-1.5 pl-5 text-ink shadow-lift focus-within:ring-3 focus-within:ring-turmeric-400 sm:gap-2",
    input:
      "min-w-0 flex-1 bg-transparent py-2 text-lg outline-none [&::-webkit-search-cancel-button]:hidden",
    quiet: `${QUIET} text-muted hover:bg-tint`,
    main: "flex h-11 shrink-0 items-center justify-center gap-2 rounded-full bg-turmeric-400 px-4 font-semibold text-on-accent transition hover:bg-turmeric-300 active:scale-95 sm:px-5",
    other:
      "flex h-10 shrink-0 items-center justify-center rounded-full px-3 font-semibold text-muted transition hover:bg-tint active:scale-95 max-sm:size-10 max-sm:px-0",
    searchIcon: "sm:hidden",
    searchWord: "max-sm:sr-only",
    lamp: "size-11",
  },
  header: {
    form: "flex h-11 items-center gap-1 rounded-full border border-line bg-wash pr-1 pl-4 text-ink focus-within:ring-2 focus-within:ring-turmeric-400",
    input: "min-w-0 flex-1 bg-transparent outline-none [&::-webkit-search-cancel-button]:hidden",
    quiet: `${QUIET} !size-9 text-muted hover:bg-tint`,
    main: `${QUIET} !size-9 bg-turmeric-400 text-on-accent hover:bg-turmeric-300`,
    other: `${QUIET} !size-9 text-muted hover:bg-tint`,
    searchIcon: "",
    searchWord: "sr-only",
    lamp: "size-9",
  },
  chat: {
    form: "m-3 mt-0 flex items-center gap-1.5 rounded-full bg-leaf-800 p-1.5 pl-5 text-white focus-within:ring-2 focus-within:ring-turmeric-400",
    input: "min-w-0 flex-1 bg-transparent py-2 outline-none placeholder:text-leaf-300",
    quiet: `${QUIET} text-leaf-200 hover:bg-leaf-700`,
    main: "",
    other: "",
    searchIcon: "",
    searchWord: "",
    lamp: "",
  },
};

/** A browser listens for one language at a time. */
function Language({ onChange, isDark }: { onChange: () => void; isDark: boolean }) {
  const isHindi = spokenLanguage.use() === "hi-IN";
  return (
    <button
      type="button"
      onClick={() => {
        spokenLanguage.set(isHindi ? "en-IN" : "hi-IN");
        onChange();
      }}
      className={`min-h-9 shrink-0 rounded-full border px-3 text-sm hover:border-turmeric-400 ${isDark ? "border-leaf-600 text-leaf-200 hover:text-turmeric-400" : "border-line text-muted hover:text-ink"}`}
    >
      <span className="sr-only">Speak {!isHindi && "Hindi, "}</span>
      {isHindi ? "English" : <span lang="hi">हिन्दी</span>}
    </button>
  );
}

let bars = 0;

/** Nobody listens once no bar is left on the screen. On the way to the next page, one may be. */
function useStopWithTheLastBar() {
  useEffect(() => {
    bars++;
    return () => {
      bars--;
      setTimeout(() => {
        if (!bars) stopListening();
      });
    };
  }, []);
}
