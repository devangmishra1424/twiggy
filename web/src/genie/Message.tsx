import { memo } from "react";

import type { ChatEvent, ChatLine, ToolCall } from "../api/types";
import { listed } from "../ui/format";
import { DishChoices, FriendsCard, MealChoices, OrderCard, PreviewCard } from "./cards";
import { ask } from "./chat";
import { ToolTrace } from "./ToolTrace";

type EventOf<T extends ChatEvent["type"]> = Extract<ChatEvent, { type: T }>;

/** A later card of the same kind replaces the earlier one. */
const last = <T extends ChatEvent["type"]>(line: ChatLine, type: T) =>
  line.events.findLast((event) => event.type === type) as EventOf<T> | undefined;

interface Props {
  line: ChatLine;
  isNewest: boolean;
  isWriting: boolean;
  /** Its cards are the newest, so they can still be chosen from. */
  canChoose: boolean;
}

export const Message = memo(({ line, isNewest, isWriting, canChoose }: Props) => {
  if (line.role === "user") {
    return (
      <p className="ml-auto w-fit max-w-[85%] animate-rise rounded-3xl rounded-br-md bg-turmeric-400 px-4 py-2 break-words whitespace-pre-wrap text-on-accent">
        {line.text}
      </p>
    );
  }

  const calls = line.events.filter((event): event is ToolCall => event.type === "tool");
  const [dishes, meals, preview, order, together, question, noted] = [
    last(line, "dishes"),
    last(line, "meals"),
    last(line, "preview"),
    last(line, "order"),
    last(line, "together"),
    last(line, "question"),
    last(line, "noted"),
  ];
  const canAnswer = isNewest && !isWriting;
  // The card shows all that the summary says.
  const words = preview ? line.text.replace(preview.summary, "").trim() : line.text;
  // What else there is stands above, to choose from, or below the order, to swap it for.
  const choices = !order && (dishes || meals) && (
    <>
      {dishes && (
        <DishChoices
          dishes={dishes.dishes}
          isNear={!dishes.exact}
          canChoose={canChoose}
          order={preview}
        />
      )}
      {meals && <MealChoices meals={meals.meals} canChoose={canChoose} order={preview} />}
    </>
  );
  return (
    <div className="space-y-3">
      <ToolTrace calls={calls} isNewest={isNewest} />
      {words && <p className="break-words whitespace-pre-wrap">{words}</p>}
      {isWriting && !line.text && <Thinking />}
      {noted && (noted.allergens.length > 0 || noted.dislikes.length > 0) && (
        <p className="w-fit rounded-full border border-leaf-700 px-3 text-sm text-leaf-200">
          In this chat: no {listed([...noted.allergens, ...noted.dislikes], "or")}
        </p>
      )}
      {!preview && choices}
      {preview && !order && <PreviewCard preview={preview} canAnswer={canAnswer} />}
      {preview && choices}
      {order && <OrderCard order={order} />}
      {together && isNewest && <FriendsCard />}
      {question && canAnswer && question.options.length > 0 && (
        <div role="group" aria-label={question.question} className="flex flex-wrap gap-2">
          {question.options.map((option) => (
            <button
              key={option}
              type="button"
              onClick={() => ask(option)}
              className="min-h-10 animate-rise rounded-full border border-turmeric-400 px-4 py-1.5 font-semibold text-turmeric-400 transition hover:bg-turmeric-400 hover:text-on-accent active:scale-95"
            >
              {option}
            </button>
          ))}
        </div>
      )}
    </div>
  );
});

const Thinking = () => (
  <p className="flex items-center gap-1.5" role="status">
    <span className="sr-only">Genie is thinking</span>
    {[0, 0.15, 0.3].map((delay) => (
      <span
        key={delay}
        className="size-2 animate-bounce rounded-full bg-leaf-300"
        style={{ animationDelay: `${delay}s` }}
      />
    ))}
  </p>
);
