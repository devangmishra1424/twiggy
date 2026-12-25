/** Short messages at the bottom of the screen, such as why a dish was not added. */

import { CircleAlert, CircleCheck, X } from "lucide-react";

import { store } from "../store";

interface Notice {
  text: string;
  isProblem: boolean;
}

const shown = store<Notice | null>(null);
let timer = 0;

function show(notice: Notice | null) {
  window.clearTimeout(timer);
  if (notice) timer = window.setTimeout(() => show(null), notice.isProblem ? 9000 : 3500);
  shown.set(notice);
}

export const say = (text: string) => show({ text, isProblem: false });
export const sayProblem = (problem: Error) => show({ text: problem.message, isProblem: true });
export const sayNothing = () => show(null);

/** Something that others did. It must not hide why something of one's own didn't work. */
export function mention(text: string) {
  if (text && !shown.get()?.isProblem) say(text);
}

export function Notices() {
  const notice = shown.use();
  return (
    <div
      role="status"
      // Above what stands at the bottom of a page, and beside the column with the cart.
      className="pointer-events-none fixed inset-x-0 bottom-36 z-50 flex justify-center px-4 lg:bottom-8 [body:has(aside)_&]:right-100 [body:has([data-bar])_&]:bottom-24 lg:[body:has(main_[data-say])_&]:bottom-32"
    >
      {notice && (
        <div
          key={notice.text}
          className="pointer-events-auto flex max-w-lg animate-rise items-center gap-3 rounded-2xl bg-onyx py-3 pr-2 pl-4 text-white shadow-lift ring-1 ring-white/15"
        >
          {notice.isProblem ? (
            <CircleAlert className="size-5 shrink-0 text-turmeric-400" aria-hidden />
          ) : (
            <CircleCheck className="size-5 shrink-0 text-leaf-300" aria-hidden />
          )}
          <p className="leading-snug">{notice.text}</p>
          <button
            type="button"
            onClick={() => show(null)}
            aria-label="Close this message"
            className="rounded-full p-2 text-white/70 hover:text-white"
          >
            <X className="size-4" aria-hidden />
          </button>
        </div>
      )}
    </div>
  );
}
