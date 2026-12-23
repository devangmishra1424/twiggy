/** A soft colour behind the drawings, so that a page full of dishes stays easy to scan. */

const TINTS: Record<string, string> = {
  Biryani: "from-[#fbe7c3] to-[#f3d199]",
  Chinese: "from-[#f8dcd3] to-[#eebfb1]",
  Desserts: "from-[#fae0e6] to-[#f0c3cf]",
  Healthy: "from-[#e4f0cd] to-[#cbe0a6]",
  "North Indian": "from-[#fbdfc8] to-[#f2c39f]",
  Seafood: "from-[#d6ebee] to-[#b1d8dd]",
  "South Indian": "from-[#ddefd6] to-[#bcdeb2]",
  "Street Food": "from-[#fdeab8] to-[#f8d583]",
};

export const tintOf = (cuisine: string) =>
  `bg-linear-to-br ${TINTS[cuisine] ?? "from-leaf-100 to-leaf-200"}`;
