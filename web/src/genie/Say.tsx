import { Mic, SendHorizontal, X } from "lucide-react";
import { useEffect, useState } from "react";

import { ask } from "./chat";
import { finishListening, heard, listen, spokenLanguage, stopListening, useEar } from "./hear";
import { recorderIs } from "./recorder";

const LONGEST = 500; // characters, as on the server
const UNTIL_THE_WORDS = {
  waiting: "Listening…",
  hearing: "I hear you…",
  writing: "Writing it down…",
};

/** Type it or say it. */
export function Say({ isAnswering }: { isAnswering: boolean }) {
  const [text, setText] = useState("");
  const ear = useEar();
  const words = heard.use();
  const isListening = words !== null;
  const recorder = recorderIs.use();
  const isMicOn = isListening && recorder !== "writing";
  useEffect(() => stopListening, []);

  const send = async (message: string) => {
    if (!message || isAnswering) return;
    setText("");
    if (!(await ask(message))) setText((typed) => typed || message);
  };
  const startListening = () =>
    ear &&
    listen(ear, (said, isWhole) => {
      if (isWhole) void send(said.slice(0, LONGEST));
      else setText(said); // it broke off, so they can complete it
    });

  const form = (
    <form
      data-say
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
            <bdi dir="ltr">{words || UNTIL_THE_WORDS[recorder]}</bdi>
          </p>
          {isMicOn && <Language onChange={startListening} />}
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
      {ear && (
        <button
          type="button"
          aria-label={isMicOn ? "Stop listening" : isListening ? "Cancel" : "Talk to Genie"}
          aria-disabled={isAnswering}
          onClick={() => {
            if (isListening) stopListening();
            else if (!isAnswering) startListening();
          }}
          className={`relative flex size-10 shrink-0 items-center justify-center rounded-full transition active:scale-95 aria-disabled:opacity-40 ${
            isMicOn ? "bg-chilli-600 text-white" : "text-leaf-200 hover:bg-leaf-700"
          }`}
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
      <button
        type="submit"
        aria-label="Send"
        disabled={isListening ? !words && recorder !== "hearing" : isAnswering || !text.trim()}
        className="flex size-10 shrink-0 items-center justify-center rounded-full bg-turmeric-400 text-on-accent transition hover:bg-turmeric-300 active:scale-95 disabled:bg-leaf-700 disabled:text-leaf-300"
      >
        <SendHorizontal className="size-5" aria-hidden />
      </button>
    </form>
  );
  return (
    <>
      {isListening && ear === "server" && (
        <p className="mx-6 mb-2 text-sm text-leaf-200">
          Your recording goes to Groq, an AI service that writes it down. Twiggy doesn't keep it.
        </p>
      )}
      {form}
    </>
  );
}

/** A browser listens for one language at a time. */
function Language({ onChange }: { onChange: () => void }) {
  const isHindi = spokenLanguage.use() === "hi-IN";
  return (
    <button
      type="button"
      onClick={() => {
        spokenLanguage.set(isHindi ? "en-IN" : "hi-IN");
        onChange();
      }}
      className="min-h-9 shrink-0 rounded-full border border-leaf-600 px-3 text-sm text-leaf-200 hover:border-turmeric-400 hover:text-turmeric-400"
    >
      <span className="sr-only">Speak {!isHindi && "Hindi, "}</span>
      {isHindi ? "English" : <span lang="hi">हिन्दी</span>}
    </button>
  );
}
