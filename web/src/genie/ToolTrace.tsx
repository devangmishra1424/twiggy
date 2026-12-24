import {
  BookOpen,
  ChevronRight,
  CircleX,
  ClipboardList,
  LoaderCircle,
  MapPinned,
  PackageCheck,
  Search,
  ShoppingBag,
  Undo2,
  Wrench,
  type LucideIcon,
} from "lucide-react";

import type { ToolCall } from "../api/types";
import { count } from "../ui/format";

const TOOLS: Record<string, { icon: LucideIcon; doing: string }> = {
  search_restaurants: { icon: Search, doing: "Searching restaurants" },
  get_menu: { icon: BookOpen, doing: "Reading a menu" },
  add_to_cart: { icon: ShoppingBag, doing: "Changing the cart" },
  view_cart: { icon: ShoppingBag, doing: "Looking into the cart" },
  preview_order: { icon: ClipboardList, doing: "Preparing the order" },
  place_order: { icon: PackageCheck, doing: "Placing the order" },
  track_order: { icon: MapPinned, doing: "Looking up the order" },
  cancel_order: { icon: Undo2, doing: "Cancelling the order" },
};

interface Props {
  calls: ToolCall[];
  isNewest: boolean;
}

/** Every call that Genie made for an answer: what went in, what came back, and how long it took. */
export function ToolTrace({ calls, isNewest }: Props) {
  if (!calls.length) return null;
  const seconds = calls.reduce((sum, call) => sum + (call.ms ?? 0), 0) / 1000;
  return (
    <details open={isNewest} className="group/trace text-sm">
      <summary className="inline-flex list-none items-center gap-1 rounded-full py-1 text-leaf-300 hover:text-white">
        <ChevronRight
          className="size-4 transition group-open/trace:rotate-90 motion-reduce:transition-none"
          aria-hidden
        />
        {count(calls.length, "tool call")}, {seconds.toFixed(1)} s
      </summary>
      <ol className="mt-1 space-y-1 border-l border-leaf-700 pl-3">
        {calls.map((call) => (
          <Call key={call.id} call={call} />
        ))}
      </ol>
    </details>
  );
}

function Call({ call }: { call: ToolCall }) {
  const { icon: Icon, doing } = TOOLS[call.name] ?? { icon: Wrench, doing: call.name };
  const isRunning = call.status === "running";
  const isRefused = !isRunning && call.status !== "ok";
  const inputs = Object.entries(call.arguments).filter(([, value]) => value !== null);
  return (
    <li className="flex gap-2 leading-snug text-leaf-200">
      <span className="mt-0.5 shrink-0" aria-hidden>
        {isRunning ? (
          <LoaderCircle className="size-4 animate-spin" />
        ) : isRefused ? (
          <CircleX className="size-4 text-turmeric-400" />
        ) : (
          <Icon className="size-4" />
        )}
      </span>
      <div className="min-w-0 break-words">
        <span className="sr-only">{doing}: </span>
        <code className="font-mono text-xs text-white">{call.name}</code>
        <span className="font-mono text-xs">
          {"("}
          {inputs.map(([name, value]) => `${name}: ${JSON.stringify(value)}`).join(", ")}
          {")"}
        </span>
        {isRunning ? (
          <span> {doing}…</span>
        ) : (
          <p className={isRefused ? "text-turmeric-300" : "text-leaf-300"}>
            {isRefused && `Refused (${call.status}): `}
            {call.result} <span className="text-leaf-300/70">{call.ms} ms</span>
          </p>
        )}
      </div>
    </li>
  );
}
