import { Mic, SendHorizontal } from "lucide-react";
import { useEffect, useState } from "react";

import { ask } from "./chat";
import { canHear, finishListening, heard, listen, spokenLanguage, stopListening } from "./hear";

const LONGEST = 500; // characters, as on the server

interface Props {
  isAnswering: boolean;
  onSend: () => void;
}

/** Type it or say it. */
export function Say({ isAnswering, onSend }: Props) {
  const [text, setText] = useState("");
  const words = heard.use();
  const isListening = words !== null;
  useEffect(() => stopListening, []);

  const send = async (message: string) => {
    if (!message || isAnswering) return;
    onSend();
    setText("");
    if (!(await ask(message))) setText((typed) => typed || message);
  };
  const startListening = () =>
    listen((said, isWhole) => {
      if (isWhole) void send(said.slice(0, LONGEST));
      else setText(said); // it broke off, so they can complete it
    });

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        if (isListening) finishListening();
        else void send(text.trim());
      }}
      className="m-3 mt-0 flex items-center gap-1.5 rounded-full bg-leaf-800 p-1.5 pl-5 focus-within:ring-2 focus-within:ring-turmeric-400"
    >
      {isListening ? (
        <>
          <p className="min-w-0 flex-1 truncate py-2 text-left [direction:rtl]">
            {/* The newest words are at the end, so a long sentence is cut off at its start. */}
            <bdi dir="ltr">{words || "Listening…"}</bdi>
          </p>
          <Language onChange={startListening} />
        </>
      ) : (
        <input
          aria-label="Message to Genie"
          placeholder={isAnswering ? "Genie is answering…" : "I feel like…"}
          enterKeyHint="send"
          autoComplete="off"
          maxLength={LONGEST}
          value={text}
          onChange={(event) => setText(event.target.value)}
          className="min-w-0 flex-1 bg-transparent py-2 outline-none placeholder:text-leaf-300"
        />
      )}
      {canHear && (
        <button
          type="button"
          aria-label={isListening ? "Stop listening" : "Talk to Genie"}
          aria-disabled={isAnswering}
          onClick={() => {
            if (isListening) stopListening();
            else if (!isAnswering) startListening();
          }}
          className={`relative flex size-10 shrink-0 items-center justify-center rounded-full transition active:scale-95 aria-disabled:opacity-40 ${
            isListening ? "bg-chilli-600 text-white" : "text-leaf-200 hover:bg-leaf-700"
          }`}
        >
          {isListening && (
            <span className="absolute inset-0 animate-ping rounded-full bg-chilli-600 opacity-40" />
          )}
          <Mic className="relative size-5" aria-hidden />
        </button>
      )}
      <button
        type="submit"
        aria-label="Send"
        disabled={isListening ? !words : isAnswering || !text.trim()}
        className="flex size-10 shrink-0 items-center justify-center rounded-full bg-turmeric-400 text-ink transition hover:bg-turmeric-300 active:scale-95 disabled:bg-leaf-700 disabled:text-leaf-300"
      >
        <SendHorizontal className="size-5" aria-hidden />
      </button>
    </form>
  );
}

/** A browser listens for one language at a time. */
function Language({ onChange }: { onChange: () => void }) {
  const isHindi = spokenLanguage.use() === "hi-IN";
  return (
    <button
      type="button"
      aria-label={isHindi ? "Speak English" : "Speak Hindi (हिन्दी)"}
      onClick={() => {
        spokenLanguage.set(isHindi ? "en-IN" : "hi-IN");
        onChange();
      }}
      className="min-h-9 shrink-0 rounded-full border border-leaf-600 px-3 text-sm text-leaf-200 hover:border-turmeric-400 hover:text-turmeric-400"
    >
      {isHindi ? "English" : <span lang="hi">हिन्दी</span>}
    </button>
  );
}
