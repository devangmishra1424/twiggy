/** What the drawings of the dishes are made of. */

import { spread, strokes, type Point, type Random } from "./random";

export const Line = ({
  d,
  color,
  width,
  opacity,
}: {
  d: string;
  color: string;
  width: number;
  opacity?: number;
}) => (
  <path
    d={d}
    fill="none"
    stroke={color}
    strokeWidth={width}
    strokeLinecap="round"
    strokeLinejoin="round"
    opacity={opacity}
  />
);

/** Fills the bowl. */
export const Full = ({ color, r = 78 }: { color: string; r?: number }) => (
  <>
    <circle cx="100" cy="100" r={r} fill={color} />
    <circle cx="100" cy="100" r={r} fill="url(#depth)" />
  </>
);

export const Rice = ({
  random,
  colors,
  r = 72,
}: {
  random: Random;
  colors: string[];
  r?: number;
}) => (
  <>
    {colors.map((color, i) => (
      <Line
        key={color}
        d={strokes(random, spread(random, i ? 70 : 150, r), 7)}
        color={color}
        width={3.4}
      />
    ))}
  </>
);

export const Herbs = ({
  random,
  n = 26,
  r = 66,
  color = "#3f9142",
}: {
  random: Random;
  n?: number;
  r?: number;
  color?: string;
}) => <Line d={strokes(random, spread(random, n, r), 4)} color={color} width={3} />;

export const Cream = () => (
  <Line
    d="M100 100c8-8 20 0 16 12s-24 14-34 4-8-32 8-40 40-4 48 14"
    color="#fff6e6"
    width={5}
    opacity={0.9}
  />
);

/** Pieces that lie in the food, each a little different. */
export function Pieces({
  random,
  n,
  r = 52,
  size = 15,
  color,
  shape = "cube",
  mark,
}: {
  random: Random;
  n: number;
  r?: number;
  size?: number;
  color: string;
  shape?: "cube" | "chunk" | "ball";
  /** The colour of grill marks. */
  mark?: string;
}) {
  return spread(random, n, r).map(([x, y], i) => {
    const s = size * (0.88 + random() * 0.24);
    const round = { cube: 0.28, chunk: 0.8, ball: 1 }[shape] * s;
    const wide = shape === "chunk" ? 1.25 : 1;
    const box = { x: -s * wide, y: -s, width: 2 * s * wide, height: 2 * s, rx: round };
    return (
      <g
        key={i}
        transform={`translate(${x.toFixed(1)} ${y.toFixed(1)}) rotate(${Math.round(random() * 180)})`}
      >
        <rect {...box} fill="#2a0f00" opacity="0.28" transform="translate(1.5 3)" />
        <rect {...box} fill={color} />
        {mark && (
          <Line
            d={`M${-s * 0.6} ${-s * 0.3}h${s * 1.2}M${-s * 0.6} ${s * 0.35}h${s * 1.2}`}
            color={mark}
            width={3}
          />
        )}
        <rect {...box} fill="url(#shine)" />
      </g>
    );
  });
}

export const Slices = ({
  at,
  color,
  inside,
  r = 13,
}: {
  at: Point[];
  color: string;
  inside: string;
  r?: number;
}) =>
  at.map(([x, y], i) => (
    <g key={i}>
      <circle cx={x} cy={y + 1.5} r={r} fill="#2a0f00" opacity="0.22" />
      <circle cx={x} cy={y} r={r} fill={color} />
      <circle cx={x} cy={y} r={r * 0.78} fill={inside} />
    </g>
  ));

export const Lemon = ({ at: [x, y] }: { at: Point }) => (
  <g transform={`translate(${x} ${y})`}>
    <circle r="15" fill="#f2c417" />
    <circle r="12" fill="#fdf0a6" />
    <path d="M0-11V11M-9.5-5.5l19 11M-9.5 5.5l19-11" stroke="#f2c417" strokeWidth="2" />
  </g>
);

export const CurryLeaf = ({ at: [x, y], turn = 0 }: { at: Point; turn?: number }) => (
  <g transform={`translate(${x} ${y}) rotate(${turn})`}>
    <path d="M-15 0C-8-8 8-8 15 0 8 8-8 8-15 0Z" fill="#2f7d3b" />
    <path d="M-14 0h28" stroke="#8cc68a" strokeWidth="1.4" />
  </g>
);

export const Chilli = ({
  at: [x, y],
  turn = 0,
  color = "#d2301c",
}: {
  at: Point;
  turn?: number;
  color?: string;
}) => (
  <g transform={`translate(${x} ${y}) rotate(${turn})`}>
    <path d="M-20-3c10-6 26-4 40 6C6 8-12 8-20-3Z" fill={color} />
    <path d="M-20-3l-7-3" stroke="#3f9142" strokeWidth="4" strokeLinecap="round" />
  </g>
);

export const EggHalf = ({ at: [x, y], turn = 0 }: { at: Point; turn?: number }) => (
  <g transform={`translate(${x} ${y}) rotate(${turn})`}>
    <ellipse cx="1" cy="3" rx="21" ry="16" fill="#2a0f00" opacity="0.25" />
    <ellipse rx="21" ry="16" fill="#fffdf6" />
    <circle cx="1" r="9.5" fill="#f6b01e" />
    <circle cx="-1.5" cy="-2.5" r="3.5" fill="#ffd66b" />
  </g>
);

/** Something round that came out of hot oil or an oven. */
export const Golden = ({
  at: [x, y],
  r,
  color = "#e6a344",
}: {
  at: Point;
  r: number;
  color?: string;
}) => (
  <g>
    <circle cx={x + 1} cy={y + 4} r={r} fill="#2a0f00" opacity="0.25" />
    <circle cx={x} cy={y} r={r} fill={color} />
    <circle cx={x} cy={y} r={r} fill="url(#shine)" />
  </g>
);

export const Drumstick = ({
  at: [x, y],
  turn = 0,
  color = "#a4501f",
}: {
  at: Point;
  turn?: number;
  color?: string;
}) => (
  <g transform={`translate(${x} ${y}) rotate(${turn})`}>
    <path d="M18-5h22a6 6 0 0 1 4 10 6 6 0 0 1-8 3l-20 1Z" fill="#fff3dc" />
    <path d="M22-7C14-24-22-26-30-6c-7 20 30 30 52 14Z" fill={color} />
    <path d="M22-7C14-24-22-26-30-6c-7 20 30 30 52 14Z" fill="url(#shine)" />
  </g>
);

export const Chopsticks = () => (
  <g stroke="#a8432a" strokeWidth="5" strokeLinecap="round">
    <path d="M128 14 196 78" />
    <path d="M142 6 199 66" />
  </g>
);
