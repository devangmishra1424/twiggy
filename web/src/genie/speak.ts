/** Reads Genie's answers aloud, with a voice of the browser. */

import type { ChatEvent, ChatLine } from "../api/types";
import { kept } from "../store";
import { count, listed } from "../ui/format";

const voice = "speechSynthesis" in window ? window.speechSynthesis : null;
export const canSpeak = voice !== null;

/** Empty until someone has decided it. Whoever talks to Genie also wants to hear the answer. */
export const aloud = kept<"on" | "off" | "">("twiggy-aloud", "");

export const hush = () => voice?.cancel();

/** An effect of the chat, as there is no voice from a page that can't be seen. */
let isOnScreen = false;
export function whileOnScreen() {
  isOnScreen = true;
  return () => {
    isOnScreen = false;
    hush();
  };
}

/** For the first tap on the microphone. An iPhone only lets a page speak that has done it once
 * right after a tap, and the answer comes later than that. */
export function wakeVoice() {
  if (!aloud.get()) aloud.set("on");
  if (aloud.get() === "on") voice?.speak(new SpeechSynthesisUtterance(" "));
}

export function read(line: ChatLine) {
  if (aloud.get() !== "on" || !voice || !isOnScreen) return;
  hush();
  // One by one, because some browsers fall silent in the middle of a long text.
  for (const sentence of inSpeech(line).match(/[^.!?\n]+(?:[.!?](?!\s|$)[^.!?\n]*)*[.!?]*/g) ??
    []) {
    const said = new SpeechSynthesisUtterance(sentence.trim());
    said.lang = /[\u0900-\u097f]/.test(sentence) ? "hi-IN" : "en-IN";
    voice.speak(said);
  }
}

const event = <T extends ChatEvent["type"]>(line: ChatLine, type: T) =>
  line.events.findLast((one) => one.type === type) as Extract<ChatEvent, { type: T }> | undefined;

/** The answer for someone who can't see the cards: with the dishes and the choices on them. */
export function inSpeech(line: ChatLine): string {
  const [dishes, meals] = [event(line, "dishes")?.dishes ?? [], event(line, "meals")?.meals ?? []];
  const isSettled = event(line, "preview") || event(line, "order");
  const choices = [
    ...dishes.map((dish) => `${dish.name} from ${dish.restaurant_name}, ₹${dish.price}.`),
    ...meals.map((meal) => {
      const food = meal.dishes.map(({ quantity, name }) => `${quantity} x ${name}`);
      return `From ${meal.restaurant_name}, for ₹${meal.total}: ${listed(food)}.`;
    }),
  ];
  const cards = choices
    .slice(0, 3)
    .map((choice, i) => `Number ${i + 1}: ${choice}`)
    .join(" ");
  const question = event(line, "question");
  const options = question?.options.length ? `You can say: ${listed(question.options, "or")}.` : "";
  // The cards come before the question about them.
  const [, text, asks] = line.text.match(/^([\s\S]*?)([^.!?\n]*\?)?\s*$/)!;
  return [text, !isSettled && cards, asks, options]
    .filter(Boolean)
    .join("\n")
    .replace(/Order ORD-\w+/g, "Your order")
    .replace(/₹([\d,]+)/g, (_, amount: string) => count(+amount.replaceAll(",", ""), "rupee"))
    .replace(/(\d+) x /g, "$1 ")
    .replace(/(\d+) min\b/g, "$1 minutes")
    .replace(/[*_`#]/g, "");
}
