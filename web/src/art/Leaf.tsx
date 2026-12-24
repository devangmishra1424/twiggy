/** A banana leaf, the plate of a South Indian meal. The start page and planned meals are laid out on
 * it, and friends who order together share a long one. */

const STEP = 13;
const VEINS = Array.from({ length: Math.ceil(1100 / STEP) }, (_, i) => i * STEP - 60);

/** Each vein leaves the middle rib and bends towards the tip. */
const veins = (every: number) =>
  VEINS.filter((_, i) => i % every === 0)
    .map((x) => `M${x} 280q34 -150 96 -290M${x} 280q34 150 96 290`)
    .join("");

// The notches are where a real leaf tears, along its veins.
const EDGE =
  "M14 281C50 118 250 36 470 24l22 74 6-76C700 14 890 92 990 276 938 360 868 424 790 466l-34-66 14 78" +
  "C600 556 380 552 236 512l-8-60-14 54C110 470 44 400 14 281Z";

/** What all leaves on a page share. */
export const LeafPaints = () => (
  <>
    <linearGradient id="leaf-face" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stopColor="#2f8a55" />
      <stop offset="0.5" stopColor="#1f7a4d" />
      <stop offset="0.5" stopColor="#1a6b43" />
      <stop offset="1" stopColor="#15593a" />
    </linearGradient>
    <clipPath id="leaf-edge">
      <path d={EDGE} />
    </clipPath>
    <linearGradient id="leaf-part" gradientUnits="userSpaceOnUse" x1="0" y1="8" x2="0" y2="142">
      <stop offset="0" stopColor="#2f8a55" />
      <stop offset="0.5" stopColor="#1f7a4d" />
      <stop offset="0.5" stopColor="#1a6b43" />
      <stop offset="1" stopColor="#15593a" />
    </linearGradient>
  </>
);

export const Leaf = ({ className }: { className?: string }) => (
  <svg viewBox="0 0 1000 560" className={className} aria-hidden>
    <g clipPath="url(#leaf-edge)" fill="none">
      <path d={EDGE} fill="url(#leaf-face)" />
      <path d={veins(1)} stroke="#0b3a2a" strokeOpacity="0.16" />
      <path d={veins(4)} stroke="#c9dfc6" strokeOpacity="0.16" strokeWidth="2" />
      <path d="M0 284Q520 268 1000 276" stroke="#15593a" strokeWidth="13" />
      <path d="M0 281Q520 265 1000 275" stroke="#8fc596" strokeWidth="6" />
    </g>
  </svg>
);

// A long leaf is laid out in parts, each 160 wide, so its veins and its edges go on in the next one.
const partVeins = (step: number) =>
  Array.from({ length: Math.ceil(210 / step) }, (_, i) => i * step - 50)
    .map((x) => `M${x} 75q12 -40 34 -72M${x} 75q12 40 34 72`)
    .join("");
const [FINE, STRONG] = [partVeins(5), partVeins(20)];

/** The upper and the lower edge of a part, from left to right. Most have a tear somewhere. */
const UPPER = [
  "L0 8Q50 5 96 8l-13 30 20 -30Q132 10 160 8",
  "L0 8Q80 12 160 8",
  "L0 8Q20 9 38 7l-9 24 15 -24Q104 6 160 8",
];
const LOWER = [
  "L160 142Q80 146 0 142",
  "L160 142Q110 145 72 142l-15 -34 9 34Q30 141 0 142",
  "L160 142Q140 141 131 143l-13 -27 7 27Q60 144 0 142",
];
const START = "M0 75C6 44 34 16 84 8L160 8L160 142L84 142C34 134 6 106 0 75Z";
const TIP = "M0 8L62 8C108 12 142 42 159 74C142 108 108 138 62 142L0 142Z";
const WHOLE =
  "M0 75C6 44 30 12 66 8L88 8C122 12 146 42 159 74C146 108 122 138 88 142L66 142C30 138 6 106 0 75Z";

interface PartProps {
  /** Its place in the row, and how many there are. */
  at: number;
  of: number;
}

/** One part of a long leaf. It fills its box, and touches the next one without a gap. */
export function LeafPart({ at, of }: PartProps) {
  const [isFirst, isLast] = [at === 0, at === of - 1];
  const edge =
    isFirst && isLast
      ? WHOLE
      : isFirst
        ? START
        : isLast
          ? TIP
          : `M0 75${UPPER[at % 3]}${LOWER[at % 3]}Z`;
  const clip = `leaf-part-${at}-of-${of}`;
  return (
    <svg
      viewBox="0 0 160 150"
      preserveAspectRatio="none"
      className="absolute inset-y-0 -left-px h-full w-[calc(100%+2px)]"
      aria-hidden
    >
      <clipPath id={clip}>
        <path d={edge} />
      </clipPath>
      <g clipPath={`url(#${clip})`} fill="none">
        <path d={edge} fill="url(#leaf-part)" />
        <path d={FINE} stroke="#0b3a2a" strokeOpacity="0.16" />
        <path d={STRONG} stroke="#c9dfc6" strokeOpacity="0.16" />
        <path d="M0 76H160" stroke="#15593a" strokeWidth="5" />
        <path d="M0 75H160" stroke="#8fc596" strokeWidth="2.4" />
      </g>
    </svg>
  );
}
