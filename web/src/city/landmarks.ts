/** The sight that each city is known by, built from boxes, columns and domes. Each stands at the
 * middle of the town, within about thirteen steps a side. */

import type { Builder } from "./kit";

type Landmark = (b: Builder) => void;

/** Small domed pavilion, as on the corners of many Indian buildings. */
function chhatri(b: Builder, x: number, y: number, z: number, stone: string, cap = stone) {
  for (const [dx, dz] of [
    [-0.35, -0.35],
    [0.35, -0.35],
    [-0.35, 0.35],
    [0.35, 0.35],
  ] as const)
    b.column(0.08, 0.08, 0.7, stone, x + dx, y, z + dz, 6);
  b.box(1.05, 0.14, 1.05, stone, x, y + 0.7, z);
  b.dome(0.48, cap, x, y + 0.84, z, 10);
  b.cone(0.07, 0.35, "#d9a441", x, y + 1.3, z, 6);
}

/** Bengaluru: the Vidhana Soudha, long and pale, with its dome in the middle. */
const soudha: Landmark = (b) => {
  const stone = "#d8c7a8";
  const trim = "#efe3cb";
  b.box(12.4, 0.6, 7.6, "#bba988", 0, 0, 0);
  b.box(11.6, 2.6, 6, stone, 0, 0.6, -0.4);
  for (let x = -5.4; x <= 5.4; x += 0.9) b.column(0.17, 0.2, 2.3, trim, x, 0.6, 2.85, 8);
  b.box(11.9, 0.35, 7, trim, 0, 3.2, 0);
  for (let x = -5; x <= 5; x += 1.25) {
    b.box(0.55, 0.9, 0.1, "#3c3428", x, 1.2, 2.62, { layer: "glass" });
    b.box(0.55, 0.9, 0.1, "#3c3428", x, 1.2, -3.42, { layer: "glass" });
  }
  b.box(6.4, 1.8, 4, stone, 0, 3.55, -0.3);
  b.box(6.8, 0.3, 4.4, trim, 0, 5.35, -0.3);
  b.column(1.6, 1.75, 1.1, trim, 0, 5.65, -0.3, 16);
  b.dome(1.7, "#c9b58c", 0, 6.75, -0.3, 18);
  b.cone(0.18, 0.9, "#d9a441", 0, 8.4, -0.3, 8);
  for (const x of [-5.2, 5.2]) chhatri(b, x, 3.55, 1.6, trim, "#c9b58c");
  for (const x of [-2.7, 2.7]) chhatri(b, x, 5.65, 0.9, trim, "#c9b58c");
};

/** Mumbai: the Gateway of India, a great arch between four turrets. */
const gateway: Landmark = (b) => {
  const stone = "#d6ae78";
  const deep = "#a97f4f";
  b.box(11.4, 0.5, 6.6, "#b69468", 0, 0, 0);
  for (const x of [-2.9, 2.9]) b.box(2.4, 6.2, 3.4, stone, x, 0.5, 0);
  b.box(3.4, 1.7, 3.4, stone, 0, 5, 0);
  // The round of the arch, in little blocks.
  for (let i = 0; i <= 10; i++) {
    const a = (i / 10) * Math.PI;
    b.box(0.55, 0.55, 3.5, deep, Math.cos(a) * 1.7, 3.55 + Math.sin(a) * 1.55, 0, {
      rz: a,
    });
  }
  b.box(8.9, 0.45, 3.9, deep, 0, 6.7, 0);
  b.box(8.2, 0.9, 3.2, stone, 0, 7.15, 0);
  for (const x of [-5, 5]) {
    b.box(1.5, 4.3, 3, stone, x, 0.5, 0);
    b.box(0.7, 2.2, 0.1, "#3a2c1c", x, 0.5, 1.52);
  }
  for (const x of [-3.6, 3.6])
    for (const z of [-1.5, 1.5]) {
      b.column(0.45, 0.45, 2.1, stone, x, 7.15, z, 8);
      b.dome(0.56, deep, x, 9.25, z, 10);
      b.cone(0.09, 0.55, "#d9a441", x, 9.75, z, 6);
    }
};

/** Delhi: India Gate, tall and plain, with a flame before it. */
const indiaGate: Landmark = (b) => {
  const stone = "#d3b189";
  const deep = "#b18f67";
  b.box(10.4, 0.45, 6, "#c3a27c", 0, 0, 0);
  for (const x of [-2.6, 2.6]) b.box(2.5, 6.6, 3, stone, x, 0.45, 0);
  for (let i = 0; i <= 10; i++) {
    const a = (i / 10) * Math.PI;
    b.box(0.5, 0.5, 3.1, deep, Math.cos(a) * 1.45, 4.9 + Math.sin(a) * 1.35, 0, { rz: a });
  }
  b.box(7.7, 1.2, 3, stone, 0, 6.5, 0);
  b.box(8.5, 0.4, 3.6, deep, 0, 7.7, 0);
  b.box(6.6, 1.5, 2.8, stone, 0, 8.1, 0);
  b.box(5.4, 0.35, 2.4, deep, 0, 9.6, 0);
  b.column(1.1, 0.7, 0.55, stone, 0, 9.95, 0, 14);
  b.column(0.55, 0.65, 0.5, "#3d3a36", 0, 0.45, 3.4, 8);
  b.cone(0.3, 0.9, "#ffb02e", 0, 0.95, 3.4, 6, { layer: "lamp" });
};

/** Chennai: a temple tower, tier upon painted tier. */
const gopuram: Landmark = (b) => {
  b.box(9.6, 2.4, 6.2, "#c9b39a", 0, 0, 0);
  b.box(2.2, 1.9, 0.2, "#4a3424", 0, 0, 3.12);
  const paints = ["#d1495b", "#2e86ab", "#f2a541", "#4c956c", "#8e5ea2", "#d1495b"];
  let y = 2.4;
  paints.forEach((paint, i) => {
    const wide = 8.4 - i * 1.05;
    const deep = 5.2 - i * 0.66;
    b.box(wide + 0.5, 0.25, deep + 0.5, "#efe3cb", 0, y, 0);
    b.box(wide, 0.9, deep, "#d8b48a", 0, y + 0.25, 0);
    for (let x = -wide / 2 + 0.45; x <= wide / 2 - 0.45; x += 0.72) {
      b.box(0.3, 0.62, 0.14, paint, x, y + 0.36, deep / 2 + 0.05);
      b.box(0.3, 0.62, 0.14, paint, x, y + 0.36, -deep / 2 - 0.05);
    }
    y += 1.15;
  });
  b.box(3, 0.55, 1.6, "#d8b48a", 0, y, 0);
  b.column(0.8, 0.8, 2.6, "#c1666b", 0, y + 0.55, 0, 10, { rz: Math.PI / 2 });
  for (let x = -1; x <= 1; x += 0.5) b.cone(0.13, 0.62, "#e8b33e", x, y + 1.3, 0, 8);
};

/** Hyderabad: the Charminar, four arches and four minarets. */
const charminar: Landmark = (b) => {
  const stone = "#e0c9a6";
  const shade = "#c9ad85";
  b.box(8, 0.4, 8, shade, 0, 0, 0);
  for (const x of [-2.4, 2.4]) for (const z of [-2.4, 2.4]) b.box(1.9, 4.4, 1.9, stone, x, 0.4, z);
  for (const side of [0, 1, 2, 3])
    b.at(0, 0, (side * Math.PI) / 2, () => {
      for (let i = 0; i <= 8; i++) {
        const a = (i / 8) * Math.PI;
        b.box(0.5, 0.5, 0.5, shade, Math.cos(a) * 1.45, 2.7 + Math.sin(a) * 1.3, 3.1, { rz: a });
      }
      b.box(6.7, 0.75, 0.5, stone, 0, 4.25, 3.1);
      b.box(6.9, 0.25, 0.75, shade, 0, 5, 3.1);
      for (let x = -2.4; x <= 2.4; x += 0.8) {
        b.box(0.46, 0.75, 0.3, stone, x, 5.25, 3.1);
        b.dome(0.23, shade, x, 6, 3.1, 8);
      }
    });
  for (const x of [-3.1, 3.1])
    for (const z of [-3.1, 3.1]) {
      b.column(0.62, 0.72, 7.6, stone, x, 0.4, z, 10);
      for (const y of [4.9, 6.8]) b.column(0.95, 0.8, 0.28, shade, x, y, z, 12);
      b.column(0.45, 0.5, 1.5, stone, x, 8, z, 10);
      b.column(0.72, 0.6, 0.22, shade, x, 9.5, z, 12);
      b.dome(0.6, "#b8955f", x, 9.72, z, 12);
      b.cone(0.09, 0.6, "#d9a441", x, 10.25, z, 6);
    }
};

/** Pune: the great door of Shaniwar Wada between its two bastions. */
const wada: Landmark = (b) => {
  const stone = "#b39b7d";
  const dark = "#8f7a60";
  const merlons = (length: number, y: number, z: number) => {
    for (let x = -length / 2 + 0.3; x <= length / 2 - 0.3; x += 0.75)
      b.box(0.4, 0.45, 0.4, stone, x, y, z);
  };
  for (const side of [0, 1, 2, 3])
    b.at(0, 0, (side * Math.PI) / 2, () => {
      if (side) b.box(10.4, 2.6, 0.7, dark, 0, 0, 5);
      if (side) merlons(10.4, 2.6, 5.15);
    });
  b.box(5.2, 4.8, 1.4, stone, 0, 0, 4.7);
  b.box(2.5, 3.3, 0.2, "#6b4226", 0, 0, 5.45);
  for (let y = 0.6; y < 3.2; y += 0.8)
    for (let x = -0.9; x <= 0.9; x += 0.45)
      b.cone(0.07, 0.22, "#d9a441", x, y, 5.6, 5, { rx: 1.57 });
  b.box(5.6, 0.35, 1.8, dark, 0, 4.8, 4.7);
  merlons(5.4, 5.15, 5.45);
  for (const x of [-4.3, 4.3]) {
    b.column(1.5, 1.8, 4.4, stone, x, 0, 4.6, 12);
    b.column(1.7, 1.7, 0.35, dark, x, 4.4, 4.6, 12);
    b.column(1.45, 1.45, 0.45, stone, x, 4.75, 4.6, 12);
  }
  // What stood behind the wall: a garden and a small palace.
  b.box(3.6, 2.2, 2.6, "#c7a57e", 0, 0, -2.4);
  b.cone(2.6, 1.3, "#9c4f37", 0, 2.2, -2.4, 4, { ry: Math.PI / 4 });
  b.column(1.5, 1.5, 0.3, "#9bc4d8", 0, 0.02, 1.2, 16, { layer: "water" });
};

export const LANDMARKS: Record<string, Landmark> = {
  Bengaluru: soudha,
  Mumbai: gateway,
  Delhi: indiaGate,
  Chennai: gopuram,
  Hyderabad: charminar,
  Pune: wada,
};

/** What each is called, for those who don't see it. */
export const SIGHTS: Record<string, string> = {
  Bengaluru: "the Vidhana Soudha",
  Mumbai: "the Gateway of India",
  Delhi: "India Gate",
  Chennai: "a temple tower",
  Hyderabad: "the Charminar",
  Pune: "Shaniwar Wada",
};
