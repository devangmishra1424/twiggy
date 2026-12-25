/** Small signs that stand next to a dish or a restaurant. */

import { Flame, Star } from "lucide-react";

import type { VegType } from "../api/types";

export const VEG = { veg: "Vegetarian", egg: "Contains egg", nonveg: "Non-vegetarian" };
const COLOR = { veg: "text-veg", egg: "text-egg", nonveg: "text-nonveg" };

/** The mark that Indian food packets carry: a dot for veg, a triangle for non-veg. */
export function VegMark({ type, className = "size-4" }: { type: VegType; className?: string }) {
  return (
    <svg
      viewBox="0 0 16 16"
      role="img"
      aria-label={VEG[type]}
      className={`shrink-0 rounded-[3px] bg-white ${COLOR[type]} ${className}`}
    >
      <title>{VEG[type]}</title>
      <rect
        x="1"
        y="1"
        width="14"
        height="14"
        rx="2"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
      />
      {type === "nonveg" ? (
        <path d="M8 4 12.2 11.4H3.8Z" fill="currentColor" />
      ) : (
        <circle cx="8" cy="8" r="3.6" fill="currentColor" />
      )}
    </svg>
  );
}

export const HEAT = ["Not spicy", "Mild", "A little spicy", "Spicy", "Hot", "Very hot"];

export function Spice({ level }: { level: number }) {
  // Five empty flames on a sweet say nothing: the words alone are kept, for those who hear the page.
  if (level === 0) return <span className="sr-only">{HEAT[0]}</span>;
  return (
    <span className="inline-flex items-center" title={HEAT[level]}>
      <span className="sr-only">{HEAT[level]}</span>
      {[1, 2, 3, 4, 5].map((n) => (
        <Flame
          key={n}
          aria-hidden
          className={`-mr-0.5 size-3.5 ${n <= level ? "fill-chilli-600 text-chilli-600" : "text-line"}`}
        />
      ))}
    </span>
  );
}

export function Rating({ value }: { value: number }) {
  return (
    <span className="inline-flex items-center gap-1 rounded-md bg-leaf-100 px-1.5 text-sm font-semibold text-leaf-700">
      <Star className="size-3 fill-current" aria-hidden />
      <span className="sr-only">Rating</span>
      {value.toFixed(1)}
    </span>
  );
}
