/** What drives on the roads: autorickshaws, cars, a bus and scooters, keeping left as in India,
 * and the scooter that brings this person's order. Each is drawn facing along x. */

import { Group, Mesh, MeshBasicMaterial, MeshLambertMaterial, Vector2 } from "three";

import { Builder } from "./kit";
import { EDGE, ROAD } from "./town";

/** Shared by all vehicles. Headlamps glow after dark. */
export interface Paints {
  solid: MeshLambertMaterial;
  lamp: MeshBasicMaterial;
}

function assemble(paints: Paints, draw: (b: Builder) => void): Group {
  const b = new Builder();
  draw(b);
  const group = new Group();
  const solid = b.merged("solid");
  if (solid) {
    const body = new Mesh(solid, paints.solid);
    body.castShadow = true;
    group.add(body);
  }
  const lamp = b.merged("lamp");
  if (lamp) group.add(new Mesh(lamp, paints.lamp));
  return group;
}

const wheel = (b: Builder, x: number, z: number, r = 0.24) =>
  b.column(r, r, 0.18, "#22262b", x, r - 0.09, z, 10, { rx: Math.PI / 2 });

export const rickshaw = (paints: Paints) =>
  assemble(paints, (b) => {
    b.box(1.55, 0.55, 0.95, "#1f7a4d", -0.05, 0.22, 0);
    b.box(0.35, 0.4, 0.55, "#1f7a4d", 0.85, 0.22, 0);
    b.box(1.2, 0.12, 1, "#ffc530", -0.22, 1.42, 0);
    b.box(0.12, 0.65, 1, "#ffc530", -0.78, 0.77, 0);
    for (const z of [-0.45, 0.45]) b.box(0.06, 0.65, 0.06, "#22262b", 0.36, 0.77, z);
    b.box(0.08, 0.45, 0.85, "#3d5a73", 0.42, 0.85, 0, { rz: 0.15 });
    wheel(b, 0.8, 0);
    wheel(b, -0.55, -0.45);
    wheel(b, -0.55, 0.45);
    b.box(0.06, 0.14, 0.2, "#fff4c2", 1.04, 0.42, 0, { layer: "lamp" });
  });

export const car = (paints: Paints, paint: string) =>
  assemble(paints, (b) => {
    b.box(2.1, 0.45, 1.05, paint, 0, 0.25, 0);
    b.box(1.15, 0.45, 0.98, "#34495e", -0.15, 0.68, 0);
    b.box(1.05, 0.12, 1, paint, -0.15, 1.12, 0);
    for (const x of [-0.65, 0.68]) for (const z of [-0.5, 0.5]) wheel(b, x, z);
    for (const z of [-0.33, 0.33]) {
      b.box(0.06, 0.13, 0.22, "#fff4c2", 1.06, 0.45, z, { layer: "lamp" });
      b.box(0.06, 0.11, 0.2, "#e0483a", -1.06, 0.45, z, { layer: "lamp" });
    }
  });

export const bus = (paints: Paints) =>
  assemble(paints, (b) => {
    b.box(4.3, 1.45, 1.4, "#c9331a", 0, 0.34, 0);
    b.box(4.32, 0.2, 1.42, "#fbf3e1", 0, 0.82, 0);
    for (let x = -1.7; x <= 1.7; x += 0.68) b.box(0.46, 0.45, 1.43, "#34495e", x, 1.2, 0);
    b.box(4.1, 0.14, 1.3, "#fbf3e1", 0, 1.79, 0);
    for (const x of [-1.45, 1.45]) for (const z of [-0.66, 0.66]) wheel(b, x, z, 0.32);
    for (const z of [-0.45, 0.45])
      b.box(0.06, 0.16, 0.24, "#fff4c2", 2.16, 0.55, z, { layer: "lamp" });
  });

/** With a box behind, it delivers. */
export const scooter = (paints: Paints, box: string | null, shirt: string) =>
  assemble(paints, (b) => {
    wheel(b, 0.55, 0, 0.23);
    wheel(b, -0.5, 0, 0.23);
    b.box(0.95, 0.24, 0.36, box ?? "#2f6fb0", -0.05, 0.3, 0);
    b.box(0.16, 0.72, 0.4, box ?? "#2f6fb0", 0.5, 0.36, 0, { rz: -0.22 });
    b.box(0.08, 0.08, 0.66, "#22262b", 0.42, 1.08, 0);
    b.box(0.08, 0.13, 0.16, "#fff4c2", 0.62, 0.84, 0, { layer: "lamp" });
    // The rider.
    b.box(0.3, 0.62, 0.42, shirt, -0.06, 0.66, 0, { rz: -0.18 });
    b.box(0.5, 0.16, 0.34, "#2b3a55", 0.1, 0.56, 0);
    b.ball(0.22, "#f2b48a", 0.06, 1.45, 0, 1);
    b.dome(0.25, "#ffc530", 0.06, 1.46, 0, 10);
    if (box) {
      b.box(0.62, 0.62, 0.66, box, -0.66, 0.6, 0);
      b.box(0.66, 0.1, 0.7, "#ffc530", -0.66, 1.22, 0);
      b.box(0.02, 0.24, 0.24, "#fbf3e1", -0.98, 0.8, 0);
    }
  });

interface Lane {
  isRow: boolean; // along x
  at: number;
  way: 1 | -1;
}

const LANES: Lane[] = [
  { isRow: true, at: -ROAD - 1.1, way: 1 },
  { isRow: true, at: -ROAD + 1.1, way: -1 },
  { isRow: true, at: ROAD - 1.1, way: 1 },
  { isRow: true, at: ROAD + 1.1, way: -1 },
  { isRow: false, at: -ROAD + 1.1, way: 1 },
  { isRow: false, at: -ROAD - 1.1, way: -1 },
  { isRow: false, at: ROAD + 1.1, way: 1 },
  { isRow: false, at: ROAD - 1.1, way: -1 },
];

/** Everything that just drives by. */
export function traffic(paints: Paints) {
  const fleet: [Group, number, number, number][] = [
    // vehicle, lane, start, speed
    [rickshaw(paints), 0, 4, 4.6],
    [car(paints, "#e8e4dc"), 1, 20, 5.6],
    [bus(paints), 2, 34, 3.6],
    [rickshaw(paints), 3, 12, 4.2],
    [car(paints, "#2f6fb0"), 4, 40, 5.2],
    [scooter(paints, null, "#c9331a"), 5, 8, 6.4],
    [car(paints, "#d9a441"), 6, 26, 4.8],
    [rickshaw(paints), 7, 46, 4.4],
    [scooter(paints, "#c9331a", "#2f6fb0"), 0, 33, 6],
    [car(paints, "#8c3f7a"), 3, 41, 5],
  ];
  const group = new Group();
  group.add(...fleet.map(([vehicle]) => vehicle));
  const length = EDGE * 2;
  return {
    group,
    move(time: number) {
      for (const [vehicle, lane, start, speed] of fleet) {
        const { isRow, at, way } = LANES[lane]!;
        const along = (((start + time * speed) % length) - EDGE) * way;
        vehicle.position.set(isRow ? along : at, 0.07, isRow ? at : along);
        vehicle.rotation.y = isRow ? (way > 0 ? 0 : Math.PI) : way > 0 ? -Math.PI / 2 : Math.PI / 2;
        // It comes and goes at the island's edge.
        vehicle.scale.setScalar(Math.max(0.001, Math.min(1, (EDGE - Math.abs(along)) / 3)));
      }
    },
  };
}

/** Puts a vehicle this far along a way, from 0 to 1, facing where it goes. */
export function placeOn(vehicle: Group, way: Vector2[], share: number) {
  const lengths = way.slice(1).map((point, i) => point.distanceTo(way[i]!));
  let left = share * lengths.reduce((sum, length) => sum + length, 0);
  let i = 0;
  while (i < lengths.length - 1 && left > lengths[i]!) left -= lengths[i++]!;
  const [from, to] = [way[i]!, way[i + 1]!];
  const point = from.clone().lerp(to, lengths[i] ? Math.min(1, left / lengths[i]!) : 1);
  vehicle.position.set(point.x, 0.07, point.y);
  vehicle.rotation.y = Math.atan2(-(to.y - from.y), to.x - from.x);
}
