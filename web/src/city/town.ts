/** The town on its island: two roads each way, the city's sight in the middle, the restaurants
 * around it, the person's own house in a corner, and everything that makes a street. */

import { Box3, Vector2, Vector3 } from "three";

import type { Random } from "../art/random";
import type { Builder } from "./kit";
import { LANDMARKS } from "./landmarks";

export const ROAD = 11; // from the middle to each road
export const EDGE = 29; // from the middle to the island's edge

export interface Shop {
  id: string;
  name: string;
  cuisine: string;
  rating: number;
  isOpen: boolean;
}

/** A restaurant as it stands in the town. */
export interface Spot {
  shop: Shop;
  /** Where its sign hangs, facing out, and the colour of its board. */
  sign: { position: Vector3; ry: number; colour: string };
  /** Above its roof, for a label or steam. */
  top: Vector3;
  /** On the road before it, where a scooter waits. */
  kerb: Vector2;
  box: Box3;
}

export interface Town {
  spots: Spot[];
  home: { top: Vector3; kerb: Vector2; door: Vector2; box: Box3 };
  lamps: Vector3[];
  /** Where steam rises from the chai stall. */
  chai: Vector3;
  /** Tops of some roofs, where kites are flown from. */
  roofs: Vector3[];
}

/** The nearest come first: they get the places nearest to home. */
const SLOTS: [x: number, z: number, ry: number][] = [
  [16.2, 4.6, -Math.PI / 2],
  [4.6, 16.2, Math.PI],
  [16.2, -4.6, -Math.PI / 2],
  [-4.6, 16.2, Math.PI],
  [20.6, -16.2, 0],
  [4.6, -16.2, 0],
  [-20.6, 16.2, Math.PI],
  [-16.2, 4.6, Math.PI / 2],
  [-4.6, -16.2, 0],
  [-16.2, -4.6, Math.PI / 2],
  [-20.6, -16.2, 0],
];
export const PLACES = SLOTS.length;

const WALLS = ["#f2c28b", "#e79a8b", "#9fd0c4", "#f0d58c", "#c9b0d9", "#a8c8e8", "#e9b7a0"];
const AWNINGS = ["#c9331a", "#1f7a4d", "#2f6fb0", "#d98a00", "#8c3f7a", "#0f766e", "#b4452b"];

const pick = <T>(random: Random, from: T[]) => from[Math.floor(random() * from.length)]!;

export function buildTown(b: Builder, city: string, shops: Shop[], random: Random): Town {
  const town: Town = {
    spots: [],
    home: {
      top: new Vector3(20.6, 7.4, 20.6),
      kerb: new Vector2(20.6, ROAD + 1.1),
      door: new Vector2(20.6, 17.6),
      box: new Box3(new Vector3(17, 0, 17), new Vector3(24.5, 8, 24.5)),
    },
    lamps: [],
    chai: new Vector3(-13.6, 1.9, 13.6),
    roofs: [],
  };
  b.rise = 0;
  ground(b);
  roads(b);

  b.rise = 0.35;
  (LANDMARKS[city] ?? LANDMARKS.Bengaluru!)(b);
  garden(b, random);

  shops.slice(0, PLACES).forEach((shop, i) => {
    const [x, z, ry] = SLOTS[i]!;
    b.rise = 0.55 + i * 0.07;
    town.spots.push(restaurant(b, shop, x, z, ry, i));
  });
  // A free slot gets a house, so that no plot is bare.
  SLOTS.slice(shops.length).forEach(([x, z, ry], i) => {
    b.rise = 0.6 + i * 0.05;
    house(b, x, z, ry, 3 + random() * 2, random, town);
  });

  b.rise = 0.9;
  home(b);

  // The back rows, taller at the far corners.
  const BACK: [number, number, number, number][] = [
    [-6.4, -24, 0, 6],
    [0.4, -24.4, 0, 9],
    [6.6, -23.6, 0, 5],
    [-6.6, 24, Math.PI, 3.4],
    [0.2, 24.6, Math.PI, 4.6],
    [6.4, 24, Math.PI, 3.6],
    [24.2, -6.2, -Math.PI / 2, 6.4],
    [24.6, 0.4, -Math.PI / 2, 4.2],
    [24, 6.6, -Math.PI / 2, 7.6],
    [-24, -6.2, Math.PI / 2, 8.2],
    [-24.4, 0.4, Math.PI / 2, 5.4],
    [-24, 6.6, Math.PI / 2, 6.2],
    [24.2, -23.6, 0, 10],
    [17.6, -24.2, 0, 6.6],
    [-23.8, -23.8, 0, 7],
    [-17.4, -24.2, 0, 4.4],
    [-24, 23.6, Math.PI, 4],
    [-17.6, 24.4, Math.PI, 5.2],
  ];
  BACK.forEach(([x, z, ry, tall], i) => {
    b.rise = 0.75 + i * 0.045;
    house(b, x, z, ry, tall * (0.85 + random() * 0.3), random, town);
  });

  b.rise = 1.4;
  street(b, town, random);
  return town;
}

/** The island: its top, and the earth and rock under it. */
function ground(b: Builder) {
  const size = EDGE * 2;
  b.box(size, 0.8, size, "#9cbf7f", 0, -0.8, 0);
  b.box(size - 0.2, 1.6, size - 0.2, "#a9764e", 0, -2.4, 0);
  b.box(size - 1.4, 1.5, size - 1.4, "#8a5c3d", 0, -3.9, 0);
  b.box(size - 4, 1.2, size - 4, "#6f4a33", 0, -5.1, 0);
  for (let x = -EDGE + 3; x < EDGE - 2; x += 6.5)
    for (const z of [-EDGE + 1.6, EDGE - 1.6]) b.ball(1.3, "#6f4a33", x, -5, z);
  // Pavements under the blocks.
  for (const [cx, w] of [
    [-20.9, 15],
    [0, 17.4],
    [20.9, 15],
  ] as const)
    for (const [cz, d] of [
      [-20.9, 15],
      [0, 17.4],
      [20.9, 15],
    ] as const)
      if (cx || cz) b.box(w, 0.18, d, "#d8cdb8", cx, 0, cz);
}

function roads(b: Builder) {
  for (const at of [-ROAD, ROAD]) {
    b.box(EDGE * 2, 0.07, 4.4, "#59626b", 0, 0, at);
    b.box(4.4, 0.08, EDGE * 2, "#59626b", at, 0, 0);
  }
  for (let along = -EDGE + 1.5; along < EDGE - 1; along += 3) {
    if (Math.abs(Math.abs(along) - ROAD) < 3.6) continue; // not across the crossings
    for (const at of [-ROAD, ROAD]) {
      b.box(1.4, 0.02, 0.16, "#f3efe2", along, 0.085, at);
      b.box(0.16, 0.02, 1.4, "#f3efe2", at, 0.085, along);
    }
  }
  // Zebra crossings on the side of the middle block.
  for (const at of [-ROAD, ROAD])
    for (let k = -1.6; k <= 1.6; k += 0.8) {
      b.box(2.4, 0.02, 0.42, "#f3efe2", 0, 0.09, at + k);
      b.box(0.42, 0.02, 2.4, "#f3efe2", at + k, 0.09, 0);
    }
}

/** Around the sight: grass, a walk, trees at the corners and benches. */
function garden(b: Builder, random: Random) {
  b.box(16.4, 0.2, 16.4, "#8fbc73", 0, 0, 0);
  b.box(2.2, 0.05, 2.4, "#d8cdb8", 0, 0.2, 7);
  for (const x of [-7.1, 7.1])
    for (const z of [-7.1, 7.1]) {
      gulmohar(b, x, z, random);
      b.box(1.5, 0.35, 0.45, "#8a5c3d", x * 0.55, 0.2, z * 1.02);
    }
  for (let x = -6; x <= 6; x += 1.5) if (Math.abs(x) > 1.6) b.ball(0.42, "#5f9e57", x, 0.45, 7.9);
}

/** A restaurant: a shopfront with an awning and a sign, a floor above, a tank on the roof. */
function restaurant(b: Builder, shop: Shop, x: number, z: number, ry: number, i: number): Spot {
  const wall = shop.isOpen ? WALLS[i % WALLS.length]! : "#b9b4aa";
  const awning = shop.isOpen ? AWNINGS[i % AWNINGS.length]! : "#8d877d";
  const tall = 4.6 + (i % 3) * 0.55;
  b.at(x, z, ry, () => {
    b.box(5.6, tall, 4.6, wall, 0, 0.18, 0);
    b.box(5.9, 0.3, 4.9, "#efe6d4", 0, tall + 0.18, 0);
    b.box(5.1, 2.05, 0.12, "#4a3a30", 0, 0.18, 2.33);
    if (shop.isOpen) {
      b.box(1.1, 1.75, 0.1, "#2e4a48", -1.5, 0.2, 2.4, { layer: "glass" });
      b.box(2.7, 1.15, 0.1, "#2e4a48", 0.8, 0.75, 2.4, { layer: "glass" });
      b.box(2.9, 0.16, 0.3, "#6b4a33", 0.8, 0.6, 2.45);
      // Stools and a table out front.
      b.column(0.35, 0.35, 0.06, "#efe6d4", 1.9, 0.75, 3.35, 10);
      b.column(0.07, 0.07, 0.6, "#4a3a30", 1.9, 0.18, 3.35, 6);
      for (const side of [-0.55, 0.55]) b.column(0.2, 0.2, 0.45, awning, 1.9 + side, 0.18, 3.35, 8);
    } else {
      // The shutter is down.
      b.box(4.3, 1.75, 0.1, "#9a9a9a", 0, 0.2, 2.4);
      for (let y = 0.45; y < 1.9; y += 0.3) b.box(4.3, 0.05, 0.04, "#777777", 0, y, 2.47);
    }
    // The awning, striped, and the board above it.
    for (let k = 0; k < 8; k++)
      b.box(0.72, 0.12, 1.25, k % 2 ? "#fbf3e1" : awning, -2.52 + k * 0.72, 2.2, 2.85, {
        rx: 0.32,
      });
    b.box(5.4, 1.02, 0.14, awning, 0, 2.56, 2.36);
    for (const wx of [-1.6, 0, 1.6]) {
      b.box(0.95, 1, 0.08, "#2b3a55", wx, tall - 1.05, 2.33, { layer: "glass" });
      b.box(1.15, 0.12, 0.3, "#efe6d4", wx, tall - 1.2, 2.4);
    }
    tank(b, -1.7, tall + 0.48, -1.1);
    b.box(1.1, 0.55, 0.8, "#c9c4ba", 1.5, tall + 0.48, -1.2);
    for (const px of [0.3, 1.1]) b.ball(0.33, "#5f9e57", px, tall + 0.7, 1.6);
  });
  const facing = new Vector3(Math.sin(ry), 0, Math.cos(ry));
  const position = new Vector3(x, 0, z);
  return {
    shop,
    sign: {
      position: position.clone().addScaledVector(facing, 2.45).setY(3.07),
      ry,
      colour: awning,
    },
    top: position.clone().setY(tall + 1.7),
    kerb: new Vector2(x + facing.x * 4.1, z + facing.z * 4.1),
    box: new Box3(new Vector3(x - 3, 0, z - 3), new Vector3(x + 3, tall + 1.2, z + 3)),
  };
}

/** A house or a block of flats, as they come. */
function house(
  b: Builder,
  x: number,
  z: number,
  ry: number,
  tall: number,
  random: Random,
  town: Town,
) {
  const wide = 3.8 + random() * 1.4;
  const deep = 3.6 + random() * 1;
  const wall = pick(random, WALLS);
  b.at(x, z, ry, () => {
    b.box(wide, tall, deep, wall, 0, 0.18, 0);
    b.box(wide + 0.25, 0.22, deep + 0.25, "#efe6d4", 0, tall + 0.18, 0);
    const across = wide > 4.4 ? 3 : 2;
    for (let y = 1.1; y < tall - 0.4; y += 1.55)
      for (let i = 0; i < across; i++) {
        const wx = -wide / 2 + ((i + 0.5) * wide) / across;
        for (const face of [1, -1])
          b.box(0.62, 0.8, 0.08, "#2b3a55", wx, y, (face * deep) / 2 + face * 0.02, {
            layer: "glass",
          });
        if (y > 1.5 && random() < 0.35) {
          b.box(1, 0.08, 0.5, "#cfc6b4", wx, y - 0.14, deep / 2 + 0.24);
          b.box(1, 0.3, 0.05, "#8a7f70", wx, y - 0.1, deep / 2 + 0.47);
        }
      }
    const top = tall + 0.4;
    const crown = random();
    if (crown < 0.45) tank(b, -wide / 4, top, -deep / 4);
    else if (crown < 0.6) {
      b.column(0.05, 0.05, 0.8, "#6b6b6b", wide / 5, top, 0, 5);
      b.dome(0.45, "#e8e8e8", wide / 5, top + 0.9, 0.1, 10, { rx: -2.3 });
    } else if (crown < 0.75) {
      // Washing on a line.
      for (const end of [-wide / 2.6, wide / 2.6])
        b.column(0.04, 0.04, 0.7, "#6b6b6b", end, top, 0, 5);
      for (let i = -1; i <= 1; i++)
        b.box(0.5, 0.45, 0.04, pick(random, AWNINGS), i * 0.7, top + 0.2, 0);
    }
  });
  if (tall > 4 && town.roofs.length < 4 && random() < 0.6)
    town.roofs.push(new Vector3(x, tall + 0.6, z));
}

/** The person's own: a house with a tiled roof and a small garden. */
function home(b: Builder) {
  b.at(20.6, 20.6, Math.PI, () => {
    b.box(5.4, 3.2, 4.4, "#fbe8c8", 0, 0.18, 0);
    // A gabled roof: a three-sided column on its side.
    b.column(2.05, 2.05, 6.2, "#b4452b", 0, 3.38 - 3.1 + 0.72, 0, 3, {
      rz: Math.PI / 2,
    });
    b.box(1.15, 2, 0.1, "#7a4b2a", 0, 0.2, 2.24);
    for (const x of [-1.8, 1.8])
      b.box(1.05, 0.95, 0.08, "#2b3a55", x, 1.45, 2.23, { layer: "glass" });
    b.box(0.5, 1.6, 0.5, "#a9764e", 1.7, 3.4, -0.9);
    for (let x = -3.6; x <= 3.6; x += 0.6)
      if (Math.abs(x) > 0.9) b.box(0.12, 0.65, 0.12, "#f3efe2", x, 0.18, 3.6);
    for (const x of [-2.4, 2.4]) b.ball(0.55, "#5f9e57", x, 0.6, 2.9);
  });
}

function tank(b: Builder, x: number, y: number, z: number) {
  b.column(0.62, 0.62, 0.95, "#2f3438", x, y + 0.25, z, 10);
  b.dome(0.62, "#2f3438", x, y + 1.2, z, 10);
  for (const dx of [-0.42, 0.42]) b.box(0.1, 0.25, 0.8, "#6b6b6b", x + dx, y, z);
}

function tree(b: Builder, x: number, z: number, random: Random, y = 0.18) {
  const size = 0.75 + random() * 0.45;
  const green = pick(random, ["#4f8f4a", "#5f9e57", "#3f7f52", "#79ad4f"]);
  b.column(0.13, 0.2, 1.1 * size, "#7a5236", x, y, z, 6);
  b.ball(0.95 * size, green, x, y + 1.55 * size, z, 0, { ry: random() * 3 });
  b.ball(0.65 * size, green, x + 0.45 * size, y + 2.1 * size, z - 0.2 * size, 0);
}

/** The flame tree of Indian streets. */
function gulmohar(b: Builder, x: number, z: number, random: Random) {
  b.column(0.16, 0.24, 1.6, "#6f4a33", x, 0.2, z, 6);
  for (const [dx, dz, r, colour] of [
    [0, 0, 1.15, "#e2563b"],
    [0.8, 0.35, 0.75, "#f07a3d"],
    [-0.7, -0.4, 0.8, "#d8432f"],
  ] as const)
    b.ball(r, colour, x + dx, 2.15 + random() * 0.25, z + dz, 0, { ry: random() * 3 });
}

function palm(b: Builder, x: number, z: number, random: Random) {
  const lean = (random() - 0.5) * 0.5;
  for (let i = 0; i < 5; i++)
    b.column(0.13, 0.17, 0.72, i % 2 ? "#8a6242" : "#7a5236", x + lean * i * 0.22, i * 0.68, z, 6);
  const top = 3.45;
  for (let i = 0; i < 6; i++) {
    const a = (i / 6) * Math.PI * 2 + random();
    b.at(
      x + lean,
      z,
      a,
      () => b.cone(0.32, 2.1, "#3f8a4a", 0, -1.05, 1.05, 4, { rx: Math.PI / 2 + 0.28 }),
      top,
    );
  }
  b.ball(0.24, "#6b4a2a", x + lean, top - 0.1, z);
}

/** Lamps, trees, the chai stall and a resting cow. */
function street(b: Builder, town: Town, random: Random) {
  for (const along of [-24, -18.5, -5.5, 5.5, 18.5, 24])
    for (const at of [-ROAD, ROAD]) {
      for (const [x, z, ry] of [
        [along, at - 2.6, 0],
        [at + 2.6, along, -Math.PI / 2],
      ] as const) {
        b.at(x, z, ry, () => {
          b.column(0.06, 0.09, 3.2, "#39424a", 0, 0.18, 0, 6);
          b.box(0.09, 0.09, 0.8, "#39424a", 0, 3.3, 0.4);
          b.box(0.34, 0.16, 0.34, "#fff1c2", 0, 3.17, 0.75, { layer: "lamp" });
        });
        town.lamps.push(new Vector3(x + Math.sin(ry) * 0.75, 3.2, z + Math.cos(ry) * 0.75));
      }
    }
  // Trees along the edge, palms among them.
  for (let along = -26; along <= 26; along += 5.2) {
    for (const [x, z] of [
      [along, -27.6],
      [along + 2.4, 27.6],
      [-27.6, along + 1.2],
      [27.6, along + 3.2],
    ] as const) {
      if (Math.abs(Math.abs(x) - ROAD) < 3 || Math.abs(Math.abs(z) - ROAD) < 3) continue;
      if (Math.abs(x) > EDGE - 1 || Math.abs(z) > EDGE - 1) continue;
      if (random() < 0.34) palm(b, x, z, random);
      else tree(b, x, z, random, 0);
    }
  }
  for (const [x, z] of [
    [-8, -19.6],
    [8.6, 20],
    [-19.6, 8.6],
    [19.6, -8.4],
    [13.8, -13.8],
    [-13.8, -13.8],
    [13.8, 24],
  ] as const)
    tree(b, x, z, random);

  // The chai stall, with its umbrella.
  b.at(-13.8, 13.8, Math.PI * 0.75, () => {
    b.box(2.2, 0.95, 1.2, "#1f7a4d", 0, 0.18, 0);
    b.box(2.35, 0.1, 1.35, "#efe6d4", 0, 1.13, 0);
    b.column(0.3, 0.36, 0.42, "#b9bec4", -0.4, 1.23, 0, 10);
    for (const x of [0.25, 0.55, 0.85]) b.column(0.09, 0.07, 0.2, "#fbf3e1", x, 1.23, 0.2, 8);
    b.column(0.05, 0.05, 2.2, "#4a3a30", 0, 1.1, -0.5, 6);
    b.cone(1.7, 0.7, "#f5b82e", 0, 3.1, -0.5, 8);
    for (const x of [-0.8, 0.8])
      b.column(0.3, 0.3, 0.14, "#2f3438", x, 0.18, 0.65, 8, { rx: 1.57 });
  });

  // A cow that has found a good spot.
  b.at(13.6, 14.2, -0.7, () => {
    b.box(1.7, 0.75, 0.9, "#f1ece0", 0, 0.3, 0);
    b.box(0.55, 0.45, 0.42, "#8a6242", -0.3, 0.72, 0.28);
    b.box(0.6, 0.55, 0.55, "#f1ece0", 1.02, 0.75, 0);
    b.box(0.22, 0.3, 0.45, "#caa98a", 1.38, 0.75, 0);
    for (const z of [-0.22, 0.22]) b.cone(0.07, 0.25, "#6b5a45", 1.02, 1.3, z, 5);
    for (const [x, z] of [
      [0.65, 0.3],
      [-0.65, -0.3],
      [-0.65, 0.3],
      [0.65, -0.3],
    ] as const)
      b.box(0.3, 0.18, 0.28, "#e5ddca", x, 0.18, z * 1.35);
  });
}

/** Along the roads from one kerb to another, as a scooter goes. */
export function routeBetween(from: Vector2, to: Vector2): Vector2[] {
  const onRow = (p: Vector2) => Math.abs(Math.abs(p.y) - ROAD) < 2; // an east–west road
  const row = (p: Vector2) => Math.sign(p.y) * ROAD;
  const column = (p: Vector2) => Math.sign(p.x) * ROAD;
  const [a, b] = [onRow(from), onRow(to)];
  if (a && !b) return [from, new Vector2(column(to), row(from)), to];
  if (!a && b) return [from, new Vector2(column(from), row(to)), to];
  if (a && b) {
    if (row(from) === row(to)) return [from, to];
    const by =
      Math.abs(from.x - ROAD) + Math.abs(to.x - ROAD) < from.x + to.x + 2 * ROAD ? ROAD : -ROAD;
    return [from, new Vector2(by, row(from)), new Vector2(by, row(to)), to];
  }
  if (column(from) === column(to)) return [from, to];
  const by =
    Math.abs(from.y - ROAD) + Math.abs(to.y - ROAD) < from.y + to.y + 2 * ROAD ? ROAD : -ROAD;
  return [from, new Vector2(column(from), by), new Vector2(column(to), by), to];
}
