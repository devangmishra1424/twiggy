/** What moves over the whole page: stars, birds, dust in the evening light, rain and lightning.
 * Each scene is drawn on a canvas, and is made anew for the size of the window. */

import { randomFrom, type Random } from "../art/random";

/** Draws one frame. `now` is seconds since the scene began, `step` since the last frame. */
export type Frame = (pen: CanvasRenderingContext2D, now: number, step: number) => void;
export type Scene = (width: number, height: number) => Frame;

const TURN = Math.PI * 2;

export const together =
  (...scenes: Scene[]): Scene =>
  (width, height) => {
    const frames = scenes.map((scene) => scene(width, height));
    return (pen, now, step) => frames.forEach((frame) => frame(pen, now, step));
  };

const many = <T>(count: number, one: () => T) => Array.from({ length: Math.round(count) }, one);

/** Stars that twinkle. */
export const stars =
  (isDark: boolean): Scene =>
  (width, height) => {
    const random = randomFrom("stars over the page");
    const colour = isDark ? "236 242 255" : "92 104 196";
    const all = many((width * height) / 6500, () => ({
      x: random() * width,
      y: random() * random() * height, // more of them up high
      size: 0.6 + random() * random() * 1.7,
      at: random() * TURN,
      pace: 0.6 + random() * 1.8,
    }));
    return (pen, now) => {
      for (const star of all) {
        const light = 0.55 + 0.45 * Math.sin(now * star.pace + star.at);
        pen.fillStyle = `rgb(${colour} / ${(isDark ? 0.85 : 0.5) * light})`;
        pen.beginPath();
        pen.arc(star.x, star.y, star.size, 0, TURN);
        pen.fill();
      }
    };
  };

/** Now and then a star falls. */
export const fallingStar =
  (isDark: boolean): Scene =>
  (width, height) =>
  (pen, now) => {
    if (now % 8 < 0.8 && now > 1)
      fall(pen, isDark, width, height, Math.floor(now / 8), (now % 8) / 0.8);
  };

function fall(
  pen: CanvasRenderingContext2D,
  isDark: boolean,
  width: number,
  height: number,
  which: number,
  part: number,
) {
  const random = randomFrom(`falling ${which}`);
  const x = width * (0.3 + 0.65 * random()) - 260 * part;
  const y = height * 0.3 * random() + 110 * part;
  const tail = pen.createLinearGradient(x, y, x + 90, y - 38);
  const colour = isDark ? "214 228 255" : "96 108 196";
  tail.addColorStop(0, `rgb(${colour} / ${0.9 * Math.sin(Math.PI * part)})`);
  tail.addColorStop(1, `rgb(${colour} / 0)`);
  pen.strokeStyle = tail;
  pen.lineWidth = 1.6;
  pen.beginPath();
  pen.moveTo(x, y);
  pen.lineTo(x + 90, y - 38);
  pen.stroke();
}

/** A flock that crosses the morning or the evening sky, to roost. */
export const birds =
  (isDark: boolean): Scene =>
  (width, height) =>
  (pen, now) => {
    const which = Math.floor(now / 21);
    const part = (now / 21 - which) / 0.72; // across in fifteen seconds, then a while without
    if (part > 1) return;
    const random = randomFrom(`flock ${which}`);
    const way = which % 2 ? -1 : 1;
    const top = height * (0.085 + random() * 0.04); // above the greeting
    const lead = way > 0 ? -60 + part * (width + 240) : width + 60 - part * (width + 240);
    pen.strokeStyle = isDark ? "rgb(214 228 222 / 0.5)" : "rgb(46 40 58 / 0.55)";
    pen.lineWidth = 1.6;
    pen.lineCap = "round";
    for (let i = 0; i < 7; i++) {
      const behind = Math.ceil(i / 2);
      const x = lead - way * (behind * 24 + random() * 8);
      const y = top + (i % 2 ? 1 : -1) * behind * 11 + random() * 6 + Math.sin(now * 2 + i) * 3;
      const wing = Math.sin(now * 8 + i * 1.3) * 4.5;
      pen.beginPath();
      pen.moveTo(x - 8, y - wing);
      pen.quadraticCurveTo(x - 3, y - 3 - wing / 2, x, y);
      pen.quadraticCurveTo(x + 3, y - 3 - wing / 2, x + 8, y - wing);
      pen.stroke();
    }
  };

/** Dust that hangs in the low evening sun. */
export const motes =
  (isDark: boolean): Scene =>
  (width, height) => {
    const random = randomFrom("dust in the light");
    const colour = isDark ? "255 196 110" : "224 130 24";
    const all = many((width * height) / 26000, () => ({
      x: random() * width,
      y: random() * height,
      size: 0.9 + random() * 1.8,
      rise: 5 + random() * 12,
      sway: 8 + random() * 22,
      at: random() * TURN,
    }));
    return (pen, now) => {
      for (const mote of all) {
        const y = (((mote.y - mote.rise * now) % height) + height) % height;
        const x = mote.x + Math.sin(now * 0.35 + mote.at) * mote.sway;
        const light = 0.55 + 0.45 * Math.sin(now * 0.9 + mote.at * 3);
        for (const [size, strength] of [
          [mote.size * 3.2, 0.09],
          [mote.size, 0.42],
        ] as const) {
          pen.fillStyle = `rgb(${colour} / ${strength * light})`;
          pen.beginPath();
          pen.arc(x, y, size, 0, TURN);
          pen.fill();
        }
      }
    };
  };

/** Rain on the window, with a ripple where a drop lands at the foot of it. */
export const rain =
  (isHeavy: boolean, isDark: boolean): Scene =>
  (width, height) => {
    const random = randomFrom("rain on the window");
    const colour = isDark ? "176 208 255" : "52 92 130";
    const lean = isHeavy ? 0.24 : 0.14; // sideways for every step down
    const start = (drop: { x: number; y: number }, from: number) => {
      drop.x = random() * width * 1.2 - width * 0.2;
      drop.y = from;
    };
    const drops = many((width * height) / (isHeavy ? 8200 : 13000), () => ({
      x: random() * width * 1.2 - width * 0.2,
      y: random() * height,
      long: 11 + random() * 17,
      speed: (isHeavy ? 900 : 680) + random() * 420,
      strength: 0.22 + random() * 0.3,
    }));
    const ripples: { x: number; y: number; age: number }[] = [];
    return (pen, _, step) => {
      pen.lineWidth = 1.15;
      pen.lineCap = "round";
      for (const drop of drops) {
        drop.y += drop.speed * step;
        drop.x += drop.speed * lean * step;
        if (drop.y > height) {
          if (random() < 0.5) ripples.push({ x: drop.x, y: height - 3 - random() * 10, age: 0 });
          start(drop, -drop.long - random() * 90);
        }
        pen.strokeStyle = `rgb(${colour} / ${drop.strength})`;
        pen.beginPath();
        pen.moveTo(drop.x, drop.y);
        pen.lineTo(drop.x - drop.long * lean, drop.y - drop.long);
        pen.stroke();
      }
      for (let i = ripples.length - 1; i >= 0; i--) {
        const ripple = ripples[i]!;
        ripple.age += step * 2.6;
        if (ripple.age > 1) {
          ripples.splice(i, 1);
          continue;
        }
        pen.strokeStyle = `rgb(${colour} / ${0.42 * (1 - ripple.age)})`;
        pen.beginPath();
        pen.ellipse(ripple.x, ripple.y, 2 + 11 * ripple.age, 1 + 3 * ripple.age, 0, 0, TURN);
        pen.stroke();
      }
    };
  };

/** A fork of lightning and a soft flash, every ten seconds or so: far below what could harm. */
export const lightning = (): Scene => (width, height) => {
  const random = randomFrom("a storm");
  let next = 2.2;
  let struck = -9;
  let fork: [number, number][][] = [];
  return (pen, now) => {
    if (now > next) {
      struck = now;
      next = now + 8 + random() * 6;
      fork = strike(random, width, height);
    }
    const age = now - struck;
    if (age > 0.7) return;
    const glow = age < 0.08 ? 0.15 : age < 0.17 ? 0.03 : 0.11 * (1 - (age - 0.17) / 0.53);
    pen.fillStyle = `rgb(222 230 255 / ${Math.max(0, glow)})`;
    pen.fillRect(0, 0, width, height);
    if (age > 0.3) return;
    pen.lineCap = "round";
    pen.lineJoin = "round";
    fork.forEach((line, i) => {
      for (const [thick, strength] of [
        [7, 0.16],
        [i ? 1.2 : 2.2, 0.9],
      ] as const) {
        pen.lineWidth = thick;
        pen.strokeStyle = `rgb(206 218 255 / ${strength * (1 - age / 0.3)})`;
        pen.beginPath();
        line.forEach(([x, y]) => pen.lineTo(x, y));
        pen.stroke();
      }
    });
  };
};

/** From the top down, to and fro, with a branch or two. */
function strike(random: Random, width: number, height: number) {
  let x = width * (0.12 + random() * 0.76);
  let y = -10;
  const trunk: [number, number][] = [[x, y]];
  const branches: [number, number][][] = [];
  while (y < height * (0.3 + random() * 0.12)) {
    x += (random() - 0.5) * 56;
    y += 18 + random() * 24;
    trunk.push([x, y]);
    if (random() < 0.2) {
      const side = random() < 0.5 ? -1 : 1;
      const branch: [number, number][] = [[x, y]];
      let [at, down] = [x, y];
      for (let i = 0; i < 3; i++) {
        at += side * (10 + random() * 26);
        down += 8 + random() * 22;
        branch.push([at, down]);
      }
      branches.push(branch);
    }
  }
  return [trunk, ...branches];
}

/** Runs a scene on a canvas as large as its place. A still one is drawn once. */
export function play(canvas: HTMLCanvasElement, scene: Scene, isStill: boolean) {
  const pen = canvas.getContext("2d")!;
  let frame: Frame;
  let [width, height] = [0, 0];
  let [began, last, asked] = [0, 0, 0];
  const draw = (now: number, step: number) => {
    pen.clearRect(0, 0, width, height);
    frame(pen, now, step);
  };
  const fit = () => {
    const sharp = Math.min(window.devicePixelRatio, 1.5); // more is not seen, and costs battery
    [width, height] = [canvas.clientWidth, canvas.clientHeight];
    canvas.width = width * sharp;
    canvas.height = height * sharp;
    pen.setTransform(sharp, 0, 0, sharp, 0, 0);
    frame = scene(width, height);
    if (isStill) draw(1.2, 0);
  };
  const tick = (time: number) => {
    began ||= time;
    const step = Math.min(0.05, (time - (last || time)) / 1000);
    last = time;
    draw((time - began) / 1000, step);
    asked = requestAnimationFrame(tick);
  };
  const watched = new ResizeObserver(fit);
  watched.observe(canvas);
  fit();
  if (!isStill) asked = requestAnimationFrame(tick);
  return () => {
    cancelAnimationFrame(asked);
    watched.disconnect();
  };
}
