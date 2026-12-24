/** What the food lies on, and the gradients that all drawings share. */

import type { ReactNode } from "react";

import { LeafPaints } from "./Leaf";
import type { Point } from "./random";

interface VesselProps {
  children: ReactNode;
}

const ROUND: Record<string, [offset: number, color: string, opacity: number][]> = {
  steel: [
    [0, "#fdfefe", 1],
    [0.6, "#dfe6e3", 1],
    [1, "#aab6b1", 1],
  ],
  china: [
    [0, "#fff", 1],
    [0.7, "#f6f4ee", 1],
    [1, "#dcd8cc", 1],
  ],
  copper: [
    [0, "#f3b27c", 1],
    [0.55, "#c9773d", 1],
    [1, "#8c4720", 1],
  ],
  slate: [
    [0, "#56635f", 1],
    [0.6, "#35403d", 1],
    [1, "#1e2624", 1],
  ],
  // These lie on top of a colour and give it a shape.
  depth: [
    [0, "#fff", 0.16],
    [0.55, "#fff", 0],
    [1, "#2a0f00", 0.34],
  ],
  shine: [
    [0, "#fff", 0.55],
    [0.45, "#fff", 0],
    [1, "#3a1500", 0.3],
  ],
};

/** The gradients stand once on the page, and every drawing refers to them. */
export const Paints = () => (
  <svg width="0" height="0" className="absolute" aria-hidden>
    <defs>
      {Object.entries(ROUND).map(([id, stops]) => (
        <radialGradient key={id} id={id} cx="0.42" cy="0.36" r="0.72">
          {stops.map(([offset, color, opacity]) => (
            <stop key={offset} offset={offset} stopColor={color} stopOpacity={opacity} />
          ))}
        </radialGradient>
      ))}
      <linearGradient id="leaf" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stopColor="#63b36f" />
        <stop offset="1" stopColor="#2b7a45" />
      </linearGradient>
      <linearGradient id="roll" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stopColor="#fff" stopOpacity="0.45" />
        <stop offset="0.45" stopColor="#fff" stopOpacity="0" />
        <stop offset="1" stopColor="#4a1d00" stopOpacity="0.4" />
      </linearGradient>
      <LeafPaints />
    </defs>
  </svg>
);

const Shadow = () => <ellipse cx="100" cy="107" rx="92" ry="90" fill="#0b3a2a" opacity="0.16" />;

export function Bowl({
  of = "china",
  children,
}: VesselProps & { of?: "china" | "slate" | "steel" }) {
  return (
    <>
      <Shadow />
      <circle cx="100" cy="100" r="91" fill={`url(#${of})`} />
      <circle cx="100" cy="100" r="80" fill="#1d120a" opacity="0.28" />
      {children}
    </>
  );
}

/** The two-handled pan that curries are cooked and served in. */
export function Kadai({ children }: VesselProps) {
  return (
    <>
      <Shadow />
      <g fill="none" stroke="#a65a2b" strokeWidth="9" strokeLinecap="round">
        <path d="M10 82c-10 10-10 26 0 36" />
        <path d="M190 82c10 10 10 26 0 36" />
      </g>
      <circle cx="100" cy="100" r="90" fill="url(#copper)" />
      <circle cx="100" cy="100" r="80" fill="#4a1d00" opacity="0.4" />
      {children}
    </>
  );
}

export function Plate({ of = "china", children }: VesselProps & { of?: "china" | "steel" }) {
  return (
    <>
      <Shadow />
      <circle cx="100" cy="100" r="93" fill={`url(#${of})`} />
      <circle
        cx="100"
        cy="100"
        r="74"
        fill="none"
        stroke="#0b3a2a"
        strokeOpacity="0.1"
        strokeWidth="3"
      />
      {children}
    </>
  );
}

export function BananaLeaf({ children }: VesselProps) {
  const veins = Array.from(
    { length: 13 },
    (_, i) => `M${22 + i * 13} 100l-9 -62M${22 + i * 13} 100l-9 62`,
  );
  return (
    <>
      <path
        d="M8 104C16 46 52 28 104 27c54 0 82 26 88 76-8 52-36 74-90 75C50 178 14 158 8 104Z"
        fill="#0b3a2a"
        opacity="0.16"
        transform="translate(0 6)"
      />
      <path
        d="M8 100C16 42 52 24 104 23c54 0 82 26 88 76-8 52-36 74-90 75C50 174 14 154 8 100Z"
        fill="url(#leaf)"
      />
      <g stroke="#1f6b3b" strokeWidth="1.4" opacity="0.5" fill="none">
        <path d={veins.join("")} clipPath="inset(0 round 90px)" />
        <path d="M8 100h184" strokeWidth="4" stroke="#a9d8a0" opacity="0.9" />
      </g>
      {children}
    </>
  );
}

/** A small bowl beside the food, with chutney or sambar in it. */
export const Dip = ({ at: [x, y], color, r = 20 }: { at: Point; color: string; r?: number }) => (
  <g>
    <circle cx={x} cy={y + 3} r={r + 1} fill="#0b3a2a" opacity="0.2" />
    <circle cx={x} cy={y} r={r} fill="url(#steel)" />
    <circle cx={x} cy={y} r={r - 4} fill={color} />
    <circle cx={x} cy={y} r={r - 4} fill="url(#depth)" />
  </g>
);
