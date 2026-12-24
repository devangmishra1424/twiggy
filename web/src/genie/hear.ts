/** Talking to Genie. The browser turns the speech into words, and those go the same way as typed
 * ones, so the server decides here, too, what counts as a yes. For a browser that can't do it, such
 * as Firefox, our server does. */

import { useMeta } from "../api/queries";
import { kept, store } from "../store";
import { say, sayNothing, sayProblem } from "../ui/notice";
import { canRecord, Recorder } from "./recorder";
import { hush, wakeVoice } from "./speak";

interface Events {
  result: SpeechRecognitionEvent;
  error: SpeechRecognitionErrorEvent;
  end: Event;
}
/** TypeScript doesn't know it, as no two browsers agree on it yet. */
interface Recogniser {
  lang: string;
  interimResults: boolean;
  addEventListener<T extends keyof Events>(type: T, listener: (event: Events[T]) => void): void;
  start(): void;
  stop(): void;
  abort(): void;
}
type Browser = Partial<
  Record<"SpeechRecognition" | "webkitSpeechRecognition", new () => Recogniser>
>;

const { SpeechRecognition, webkitSpeechRecognition } = window as Browser;
const BuiltIn = SpeechRecognition ?? webkitSpeechRecognition;
/** Some browsers have it and it never works, such as Chrome on an iPhone. The first try tells. */
const isBuiltInBroken = store(false);

type Ear = "browser" | "server";
/** Who writes down what is said here, if anyone can. */
export function useEar(): Ear | null {
  const { data: meta } = useMeta();
  const isBroken = isBuiltInBroken.use();
  const otherwise = canRecord && meta?.can_hear ? "server" : null;
  return BuiltIn && !(isBroken && otherwise) ? "browser" : otherwise;
}

/** What was heard so far, or null while nobody listens. */
export const heard = store<string | null>(null);
const browserLanguage = navigator.language.startsWith("hi") ? "hi-IN" : "en-IN";
export const spokenLanguage = kept<"en-IN" | "hi-IN">("twiggy-speech", browserLanguage);

const WHY_NOT: Record<string, string> = {
  "no-speech": "I didn't hear anything. Tap the microphone and try again.",
  "audio-capture": "I can't find a microphone. You can type instead.",
  "not-allowed": "This page may not use the microphone. Allow it in your browser, or type instead.",
};
const NO_SERVICE =
  "Your browser can't turn speech into words right now. Tap the microphone to try again, or type.";
const ITS_SERVICE_FAILED = ["network", "service-not-allowed", "language-not-supported"];

let current: Recogniser | null = null;

/** `onWords` gets what was said. If something broke off in the middle, it isn't whole. */
export function listen(ear: Ear, onWords: (words: string, isWhole: boolean) => void) {
  stopListening();
  sayNothing(); // such as "I didn't hear anything" from the last time
  hush(); // or it would hear itself
  wakeVoice();
  const mine = ear === "browser" ? new BuiltIn!() : (new Recorder() as Recogniser);
  let problem = "no-speech";
  let serverSays = "";
  mine.lang = spokenLanguage.get();
  mine.interimResults = true;
  mine.addEventListener("result", ({ results }) => {
    if (mine === current) heard.set(joined(results));
  });
  mine.addEventListener("error", ({ error, message }) => {
    problem = error;
    if (ear === "server") serverSays = message;
    // It is no use to them next time. Going on at once would miss the words said meanwhile, and
    // "don't order" could become "order".
    else if (ITS_SERVICE_FAILED.includes(error)) isBuiltInBroken.set(true);
  });
  mine.addEventListener("end", () => {
    if (mine !== current) return; // stopped by the person
    const words = heard.get()!.trim();
    current = null;
    heard.set(null);
    if (words) onWords(words, problem === "no-speech");
    // "aborted" is the browser itself, for example because another page listens now.
    else if (problem !== "aborted")
      sayProblem(new Error(serverSays || (WHY_NOT[problem] ?? NO_SERVICE)));
    if (problem === "unsure") say("Did I hear that right? Then send it.");
  });
  current = mine;
  heard.set("");
  try {
    mine.start();
  } catch {
    stopListening();
    sayProblem(new Error(NO_SERVICE));
  }
}

/** They are done, without waiting for the pause. */
export const finishListening = () => current?.stop();

/** They changed their mind, and nothing is sent. */
export function stopListening() {
  const mine = current;
  current = null;
  heard.set(null);
  mine?.abort();
}

/** Some phones repeat all words in every result: "a", "a dosa". Others go on with the next ones. */
const joined = (results: SpeechRecognitionResultList) =>
  Array.from(results, (result) => result[0]!.transcript.trim()).reduce(
    (words, next) =>
      next.toLowerCase().startsWith(words.toLowerCase()) ? next : `${words} ${next}`,
    "",
  );
