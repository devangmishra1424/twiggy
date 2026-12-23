/** A banana leaf, the plate of a South Indian meal. The start page and planned meals are laid out on
 * it. */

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
