/** Helpers for drawing food from above, on a canvas of 200 by 200 with the plate in the middle. */

export type Point = [x: number, y: number];
export type Random = () => number;

/** The same dish always looks the same, so its "random" numbers come from its name. */
export function randomFrom(name: string): Random {
  let state = 0;
  for (const letter of name) state = (Math.imul(state, 31) + letter.charCodeAt(0)) | 0;
  return () => {
    state = (state + 0x6d2b79f5) | 0;
    let n = Math.imul(state ^ (state >>> 15), 1 | state);
    n = (n + Math.imul(n ^ (n >>> 7), 61 | n)) ^ n;
    return ((n ^ (n >>> 14)) >>> 0) / 2 ** 32;
  };
}

const GOLDEN_ANGLE = 2.39996;

/** Points that fill a circle evenly, like the seeds of a sunflower, a little out of place. */
export function spread(
  random: Random,
  count: number,
  radius: number,
  [x, y]: Point = [100, 100],
): Point[] {
  const turn = random() * 6;
  const space = radius / Math.sqrt(count);
  return Array.from({ length: count }, (_, i) => {
    const far = radius * Math.sqrt((i + 0.5) / count);
    const angle = i * GOLDEN_ANGLE + turn;
    return [
      x + far * Math.cos(angle) + (random() - 0.5) * space,
      y + far * Math.sin(angle) + (random() - 0.5) * space,
    ];
  });
}

/** One path with a dot at each point. Its stroke width is the size of the dots. */
export const dots = (points: Point[]) =>
  points.map(([x, y]) => `M${x.toFixed(1)} ${y.toFixed(1)}h.1`).join("");

/** One path with a short line in a random direction at each point: rice, herbs, sev. */
export const strokes = (random: Random, points: Point[], length: number) =>
  points
    .map(([x, y]) => {
      const angle = random() * Math.PI;
      const dx = Math.cos(angle) * length;
      const dy = Math.sin(angle) * length;
      return `M${(x - dx / 2).toFixed(1)} ${(y - dy / 2).toFixed(1)}l${dx.toFixed(1)} ${dy.toFixed(1)}`;
    })
    .join("");
