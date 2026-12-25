/** The light and the weather over the town: the sun or the moon of the hour, clouds that cast
 * shadows, rain and ripples, lightning, fog, stars, birds, kites, steam and fireflies. It changes
 * gently from one mood to the next. */

import {
  AdditiveBlending,
  BufferAttribute,
  BufferGeometry,
  CanvasTexture,
  Color,
  DirectionalLight,
  DoubleSide,
  Fog,
  Group,
  HemisphereLight,
  IcosahedronGeometry,
  InstancedMesh,
  Line,
  LineBasicMaterial,
  LineSegments,
  Matrix4,
  Mesh,
  MeshBasicMaterial,
  MeshLambertMaterial,
  NormalBlending,
  PerspectiveCamera,
  Points,
  PointsMaterial,
  RingGeometry,
  Scene,
  Sprite,
  SpriteMaterial,
  Vector2,
  Vector3,
} from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";

import { randomFrom, type Random } from "../art/random";
import type { Looks, Phase } from "../sky/sky";
import { EDGE, ROAD, type Town } from "./town";

export interface Mood {
  phase: Phase;
  looks: Looks;
}

/** How the light of each hour falls. `from` is the sun's direction, `height` above the horizon. */
const HOURS: Record<
  Phase,
  {
    sun: string;
    power: number;
    from: number;
    height: number;
    sky: string;
    ground: string;
    fill: number;
  }
> = {
  dawn: {
    sun: "#ffc0a6",
    power: 2.3,
    from: -1.4,
    height: 0.42,
    sky: "#ffe0d8",
    ground: "#7d6a88",
    fill: 1.55,
  },
  day: {
    sun: "#fff3dd",
    power: 2.3,
    from: -2.0,
    height: 1.0,
    sky: "#d9edff",
    ground: "#a8936e",
    fill: 1.45,
  },
  golden: {
    sun: "#ffb85c",
    power: 3.2,
    from: -3.6,
    height: 0.56,
    sky: "#ffe9c6",
    ground: "#a07c5e",
    fill: 1.85,
  },
  dusk: {
    sun: "#ff8f70",
    power: 1.6,
    from: -3.9,
    height: 0.26,
    sky: "#bca2dc",
    ground: "#4a3e68",
    fill: 1.55,
  },
  night: {
    sun: "#b4c6ff",
    power: 1.0,
    from: -1.7,
    height: 0.85,
    sky: "#7f93d6",
    ground: "#2c3158",
    fill: 1.35,
  },
};

/** How each weather dims the sun, greys the sky, and closes in the air (from the camera). */
const WEATHER: Record<
  Looks,
  { sun: number; grey: number; fill: number; clouds: number; fog: [number, number] }
> = {
  clear: { sun: 1, grey: 0, fill: 1, clouds: 3, fog: [150, 340] },
  cloudy: { sun: 0.85, grey: 0.12, fill: 1, clouds: 6, fog: [150, 340] },
  overcast: { sun: 0.4, grey: 0.6, fill: 1.12, clouds: 10, fog: [30, 190] },
  fog: { sun: 0.45, grey: 0.6, fill: 1.15, clouds: 3, fog: [-42, 52] },
  rain: { sun: 0.35, grey: 0.65, fill: 0.98, clouds: 10, fog: [0, 150] },
  storm: { sun: 0.22, grey: 0.75, fill: 0.82, clouds: 10, fog: [-10, 130] },
};

/** Where the clouds are: some over the town, some below the island, which hangs in the sky. */
const CLOUDS: [x: number, y: number, z: number, size: number][] = [
  [-34, -9, 24, 1.3],
  [30, 19, -22, 0.8],
  [38, -12, -10, 1.1],
  [-40, 21, -26, 0.75],
  [8, -14, 38, 1.2],
  [-44, 14, 10, 0.9],
  [36, 23, 34, 0.8],
  [2, 24, -42, 1],
  [44, 14, -30, 1.1],
  [-14, -11, -40, 1.2],
];

const soft = () => {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 64;
  const pen = canvas.getContext("2d")!;
  const glow = pen.createRadialGradient(32, 32, 0, 32, 32, 32);
  glow.addColorStop(0, "rgb(255 255 255 / 1)");
  glow.addColorStop(0.35, "rgb(255 255 255 / 0.45)");
  glow.addColorStop(1, "rgb(255 255 255 / 0)");
  pen.fillStyle = glow;
  pen.fillRect(0, 0, 64, 64);
  return new CanvasTexture(canvas);
};

interface Dots {
  size: number;
  colour: string;
  map: CanvasTexture;
  /** Adds its light to what is behind it. */
  glows?: boolean;
  /** Smaller when farther, as things are. Stars are not. */
  shrinks?: boolean;
}

function dots(count: number, { size, colour, map, glows = true, shrinks = true }: Dots) {
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new BufferAttribute(new Float32Array(count * 3), 3));
  const material = new PointsMaterial({
    color: colour,
    size,
    map,
    sizeAttenuation: shrinks,
    transparent: true,
    depthWrite: false,
    blending: glows ? AdditiveBlending : NormalBlending,
  });
  const points = new Points(geometry, material);
  points.frustumCulled = false;
  return points;
}

const place = (points: Points, i: number, x: number, y: number, z: number) =>
  points.geometry.getAttribute("position").setXYZ(i, x, y, z);
const moved = (points: Points) => {
  points.geometry.getAttribute("position").needsUpdate = true;
};

/** A cloud is a heap of balls, the biggest in the middle. */
const PUFFS: [x: number, y: number, z: number, r: number][] = [
  [0, 0.3, 0, 2.6],
  [-2.5, -0.3, 0.3, 1.8],
  [2.4, -0.4, -0.2, 1.9],
  [-1.1, 1.2, -0.4, 1.7],
  [1.3, 1.1, 0.5, 1.5],
  [4, -0.8, 0.2, 1.1],
  [-4, -0.9, -0.1, 1.2],
];

/** The sun, the moon and the stars hang this far behind everything, fixed to the view. */
const FAR = 900;

export class Atmosphere {
  /** Windows, lamps and headlamps are on. */
  lit = false;
  /** Where steam rises besides the chai stall: a kitchen that is cooking. */
  kitchen: Vector3 | null = null;
  private random = randomFrom("the weather");
  private sun = new DirectionalLight();
  private fill = new HemisphereLight();
  private glow = soft();
  private clouds = new Group();
  private cloudPaint = new MeshLambertMaterial({
    color: "#ffffff",
    flatShading: true,
    transparent: true,
  });
  private rain: LineSegments;
  private drops: Float32Array;
  private ripples: InstancedMesh;
  private stars: Points[] = [];
  private moon = new Group();
  private disc: Sprite;
  private lamps: Points;
  private fireflies: Points;
  private steam: Points;
  private puffs: { age: number; drift: number }[] = [];
  private birds: Group[] = [];
  private kites: { kite: Group; from: Vector3; at: Vector3; line: Line }[] = [];
  private flies = { birds: false, kites: false };
  private bolt: Line;
  private struck = -9;
  private nextStrike = 1.5;
  private mood: Mood = { phase: "day", looks: "clear" };
  private wanted = this.targets();
  private air: [number, number] = [150, 340];

  constructor(
    private scene: Scene,
    private camera: PerspectiveCamera,
    private town: Town,
    isSmall: boolean,
    private isClose = false,
  ) {
    const sun = this.sun;
    sun.castShadow = true;
    sun.shadow.mapSize.setScalar(isSmall ? 1024 : 2048);
    Object.assign(sun.shadow.camera, {
      left: -44,
      right: 44,
      top: 44,
      bottom: -44,
      near: 1,
      far: 170,
    });
    sun.shadow.bias = -0.0004;
    sun.shadow.normalBias = 0.04;
    sun.shadow.radius = 2.5;
    scene.add(sun, this.fill, this.clouds, camera);
    scene.fog = new Fog("#cfd8dc", 300, 600);

    this.makeClouds();
    const count = isSmall ? 900 : 1700;
    this.drops = new Float32Array(count * 3);
    for (let i = 0; i < count; i++)
      this.drops.set([this.random() * 72 - 36, this.random() * 40, this.random() * 72 - 36], i * 3);
    const streaks = new BufferGeometry();
    streaks.setAttribute("position", new BufferAttribute(new Float32Array(count * 6), 3));
    this.rain = new LineSegments(
      streaks,
      new LineBasicMaterial({ color: "#c4ddff", transparent: true, opacity: 0.55 }),
    );
    this.rain.frustumCulled = false;

    this.ripples = new InstancedMesh(
      new RingGeometry(0.34, 0.46, 12).rotateX(-Math.PI / 2),
      new MeshBasicMaterial({ color: "#d5e8ff", transparent: true, opacity: 0.6 }),
      70,
    );
    this.ripples.frustumCulled = false;

    // Two sets of stars, so that they twinkle out of step.
    for (const [i, size] of [2.2, 3.4].entries()) {
      const stars = dots(i ? 60 : 260, { size, colour: "#e6edff", map: this.glow, shrinks: false });
      (stars.material as PointsMaterial).fog = false;
      this.stars.push(stars);
      camera.add(stars);
    }

    const face = new Mesh(
      new IcosahedronGeometry(12, 3),
      new MeshBasicMaterial({ color: "#eef2ff", fog: false }),
    );
    const halo = new Sprite(
      new SpriteMaterial({
        map: this.glow,
        color: "#8ea2e8",
        transparent: true,
        fog: false,
        depthWrite: false,
      }),
    );
    halo.scale.setScalar(86);
    this.moon.add(halo, face);
    this.disc = new Sprite(
      new SpriteMaterial({
        map: this.glow,
        color: "#ffc15e",
        transparent: true,
        fog: false,
        depthWrite: false,
      }),
    );
    camera.add(this.moon, this.disc);

    this.lamps = dots(town.lamps.length, { size: 4.6, colour: "#ffc35a", map: this.glow });
    town.lamps.forEach((lamp, i) => place(this.lamps, i, lamp.x, lamp.y - 0.05, lamp.z));
    this.fireflies = dots(36, { size: 0.8, colour: "#d9ff8a", map: this.glow });
    this.steam = dots(40, { size: 2, colour: "#ffffff", map: this.glow, glows: false });
    (this.steam.material as PointsMaterial).opacity = 0.55;
    for (let i = 0; i < 40; i++) this.puffs.push({ age: i / 40, drift: this.random() - 0.5 });

    this.makeBirds();
    this.makeKites();
    this.bolt = new Line(
      new BufferGeometry(),
      new LineBasicMaterial({ color: "#f0f4ff", transparent: true }),
    );
    this.bolt.frustumCulled = false;
    this.bolt.visible = false;

    scene.add(this.rain, this.ripples, this.lamps, this.fireflies, this.steam, this.bolt);
  }

  /** Puts the sun, the moon and the stars where this canvas shows them. The view may be off
   * centre, so that the island stands to one side; `moonAt` is in parts of the canvas. */
  fit(width: number, height: number, centre: Vector2, moonAt: [number, number]) {
    const unit = (FAR * Math.tan((this.camera.fov * Math.PI) / 360) * 2) / height; // per pixel
    const where = (u: number, v: number): [number, number, number] => [
      (u * width - centre.x) * unit,
      (centre.y - v * height) * unit,
      -FAR,
    ];
    this.moon.position.set(...where(...moonAt));
    this.disc.position.set(...where(moonAt[0], moonAt[1] + 0.06));
    this.disc.scale.setScalar(unit * Math.min(width, height) * 0.45);
    this.stars.forEach((stars, set) => {
      const random = randomFrom(`stars ${set}`);
      const count = stars.geometry.getAttribute("position").count;
      // Thicker towards the top of the sky.
      for (let i = 0; i < count; i++) place(stars, i, ...where(random(), random() ** 1.6));
      moved(stars);
    });
  }

  private makeClouds() {
    for (const [i, [x, y, z, size]] of CLOUDS.entries()) {
      const parts = PUFFS.map(([px, py, pz, r]) => {
        const puff = new IcosahedronGeometry(r * (0.85 + this.random() * 0.3), 1);
        puff.translate(px, py + this.random() * 0.3, pz + this.random() * 0.8 - 0.4);
        return puff;
      });
      // Its own paint, so that it can thin out when it comes between the eye and the town.
      const cloud = new Mesh(mergeGeometries(parts), this.cloudPaint.clone());
      cloud.position.set(x, y, z);
      cloud.scale.set(size, size * 0.6, size * 0.8);
      cloud.castShadow = y > 0;
      cloud.userData.speed = 0.35 + (i % 3) * 0.25;
      this.clouds.add(cloud);
    }
  }

  /** Clouds above the town thin out on the near side, where they would hide it. */
  private drift(step: number) {
    const eye = Math.hypot(this.camera.position.x, this.camera.position.z) || 1;
    for (const cloud of this.clouds.children as Mesh[]) {
      const { x, y, z } = cloud.position;
      cloud.position.x += step * (cloud.userData.speed as number);
      if (cloud.position.x > 52) cloud.position.x = -52;
      const near = (x * this.camera.position.x + z * this.camera.position.z) / eye / 40;
      const clear = y > 0 ? 1 - Math.min(1, Math.max(0, (near + 0.1) / 0.45)) : 1;
      const paint = cloud.material as MeshLambertMaterial;
      paint.color.copy(this.cloudPaint.color);
      paint.opacity = this.cloudPaint.opacity * clear * Math.min(1, (52 - Math.abs(x)) / 8);
    }
  }

  private makeBirds() {
    const wing = new BufferGeometry();
    wing.setAttribute(
      "position",
      new BufferAttribute(new Float32Array([0, 0, 0, -0.45, 0, 1.2, 0.4, 0, 0]), 3),
    );
    const feathers = new MeshBasicMaterial({ color: "#2b2b36", side: DoubleSide });
    for (let i = 0; i < 7; i++) {
      const left = new Mesh(wing, feathers);
      const right = new Mesh(wing, feathers);
      right.scale.z = -1;
      const bird = new Group().add(left, right);
      this.birds.push(bird);
      this.scene.add(bird);
    }
  }

  private makeKites() {
    const colours = ["#e2563b", "#ffc530", "#2e86ab"];
    this.town.roofs.slice(0, 3).forEach((roof, i) => {
      const shape = new BufferGeometry();
      shape.setAttribute(
        "position",
        new BufferAttribute(
          new Float32Array([
            0, 0.9, 0, -0.66, 0, 0, 0.66, 0, 0, 0, -0.8, 0, 0.66, 0, 0, -0.66, 0, 0,
          ]),
          3,
        ),
      );
      const kite = new Group().add(
        new Mesh(shape, new MeshBasicMaterial({ color: colours[i], side: DoubleSide })),
      );
      const line = new Line(
        new BufferGeometry().setFromPoints([roof, roof]),
        new LineBasicMaterial({ color: "#ffffff", transparent: true, opacity: 0.35 }),
      );
      line.frustumCulled = false;
      const at = roof.clone().add(new Vector3(3 + i * 1.5, 10 + i * 1.8, -2 + i * 2));
      this.kites.push({ kite, from: roof, at, line });
      this.scene.add(kite, line);
    });
  }

  private targets() {
    const hour = HOURS[this.mood?.phase ?? "day"];
    const weather = WEATHER[this.mood?.looks ?? "clear"];
    const grey = new Color("#9aa6b2").multiplyScalar(this.mood?.phase === "night" ? 0.45 : 1);
    return {
      sun: new Color(hour.sun).lerp(grey, weather.grey * 0.5),
      power: hour.power * weather.sun,
      sky: new Color(hour.sky).lerp(grey, weather.grey),
      ground: new Color(hour.ground).lerp(grey, weather.grey * 0.4),
      fill: hour.fill * weather.fill,
      direction: new Vector3(
        Math.sin(hour.from) * Math.cos(hour.height),
        Math.sin(hour.height),
        Math.cos(hour.from) * Math.cos(hour.height),
      ),
      fog: weather.fog,
    };
  }

  /** Takes on another hour or weather. At once, the first time. */
  set(mood: Mood, isAtOnce: boolean) {
    this.mood = mood;
    this.wanted = this.targets();
    const { phase, looks } = mood;
    const isWet = looks === "rain" || looks === "storm";
    const isClearish = looks === "clear" || looks === "cloudy";
    const isDark = phase === "night" || phase === "dusk";
    this.lit = isDark || looks === "storm";
    this.clouds.children.forEach((cloud, i) => (cloud.visible = i < WEATHER[looks].clouds));
    this.cloudPaint.color.set(isWet ? "#7f8a98" : looks === "overcast" ? "#bcc3cb" : "#ffffff");
    this.cloudPaint.opacity = phase === "night" ? 0.5 : 0.9;
    this.rain.visible = isWet;
    this.ripples.visible = isWet;
    for (const stars of this.stars) stars.visible = isDark && isClearish;
    this.moon.visible = phase === "night" && !isWet && looks !== "overcast";
    this.disc.visible = isClearish && (phase === "golden" || phase === "dawn" || phase === "dusk");
    this.lamps.visible = this.lit;
    this.fireflies.visible = phase === "night" && isClearish;
    this.flies = {
      birds: isClearish && (phase === "dawn" || phase === "day" || phase === "golden"),
      kites: isClearish && !isDark,
    };
    this.near(this.isClose);
    if (isAtOnce) this.settle(1);
  }

  /** Birds and kites would sit large in front of a camera that has come in close. */
  near(isClose: boolean) {
    this.isClose = isClose;
    for (const bird of this.birds) bird.visible = !isClose && this.flies.birds;
    for (const { kite, line } of this.kites)
      kite.visible = line.visible = !isClose && this.flies.kites;
  }

  private settle(share: number) {
    const to = this.wanted;
    this.sun.color.lerp(to.sun, share);
    this.sun.intensity += (to.power - this.sun.intensity) * share;
    this.fill.color.lerp(to.sky, share);
    this.fill.groundColor.lerp(to.ground, share);
    this.fill.intensity += (to.fill - this.fill.intensity) * share;
    this.sun.position.lerp(to.direction.clone().multiplyScalar(70), share);
    this.air = [
      this.air[0] + (to.fog[0] - this.air[0]) * share,
      this.air[1] + (to.fog[1] - this.air[1]) * share,
    ];
  }

  update(time: number, step: number, distance: number) {
    this.settle(Math.min(1, step * 2.5));
    const fog = this.scene.fog as Fog;
    fog.color.copy(this.fill.color).multiplyScalar(this.mood.phase === "night" ? 0.35 : 0.92);
    [fog.near, fog.far] = [distance + this.air[0], distance + this.air[1]];
    this.drift(step);
    if (this.rain.visible) this.pour(step);
    if (this.ripples.visible) this.ripple(time);
    if (this.fireflies.visible) this.wander(time);
    if (this.birds[0]!.visible) this.flock(time);
    for (const [i, { kite, from, at, line }] of this.kites.entries()) {
      if (!kite.visible) continue;
      kite.position.set(
        at.x + Math.sin(time * 0.7 + i * 2) * 1.6,
        at.y + Math.sin(time * 1.3 + i) * 0.6,
        at.z + Math.cos(time * 0.5 + i) * 1.2,
      );
      kite.lookAt(this.camera.position);
      kite.rotateZ(Math.sin(time * 1.7 + i) * 0.25);
      line.geometry.setFromPoints([from, kite.position]);
    }
    this.boil(step);
    (this.lamps.material as PointsMaterial).opacity = 0.9 + Math.sin(time * 3) * 0.05;
    this.stars.forEach((stars, i) => {
      (stars.material as PointsMaterial).opacity = 0.75 + Math.sin(time * (1.1 + i) + i * 2) * 0.25;
    });
    this.flash(time);
  }

  private pour(step: number) {
    const isStorm = this.mood.looks === "storm";
    const fall = (isStorm ? 46 : 34) * step;
    const slant = isStorm ? 0.34 : 0.16;
    const line = this.rain.geometry.getAttribute("position");
    for (let i = 0; i < this.drops.length / 3; i++) {
      let [x, y, z] = [this.drops[i * 3]!, this.drops[i * 3 + 1]! - fall, this.drops[i * 3 + 2]!];
      x += fall * slant;
      if (y < 0)
        [x, y, z] = [this.random() * 72 - 36, 34 + this.random() * 6, this.random() * 72 - 36];
      this.drops.set([x, y, z], i * 3);
      line.setXYZ(i * 2, x, y, z);
      line.setXYZ(i * 2 + 1, x - 1.1 * slant, y + 1.1, z);
    }
    line.needsUpdate = true;
  }

  /** Rings where the rain lands on the roads. */
  private ripple(time: number) {
    const matrix = new Matrix4();
    for (let i = 0; i < 70; i++) {
      const turn = time * 1.6 + i * 0.137;
      const random = randomFrom(`${i} ${Math.floor(turn)}`);
      const along = (random() * 2 - 1) * (EDGE - 1);
      const across = (random() < 0.5 ? -ROAD : ROAD) + (random() * 3.6 - 1.8);
      const isRow = i % 2 === 0;
      const size = 0.3 + (turn % 1) * 1.1;
      matrix
        .makeScale(size, 1, size)
        .setPosition(isRow ? along : across, 0.12, isRow ? across : along);
      this.ripples.setMatrixAt(i, matrix);
    }
    this.ripples.instanceMatrix.needsUpdate = true;
  }

  private wander(time: number) {
    for (let i = 0; i < 36; i++) {
      const random = randomFrom(`firefly ${i}`);
      const [x, z] = [random() * 15 - 7.5, random() * 15 - 7.5];
      place(
        this.fireflies,
        i,
        x + Math.sin(time * (0.4 + random()) + i) * 0.9,
        0.8 + random() * 2.2 + Math.sin(time * 1.3 + i * 2) * 0.3,
        z + Math.cos(time * (0.3 + random()) + i) * 0.9,
      );
    }
    moved(this.fireflies);
    (this.fireflies.material as PointsMaterial).opacity = 0.65 + Math.sin(time * 4) * 0.35;
  }

  private flock(time: number) {
    this.birds.forEach((bird, i) => {
      const a = time * 0.16 - Math.ceil(i / 2) * 0.075;
      const radius = 26 + (i % 2 ? 1 : -1) * Math.ceil(i / 2) * 1.3;
      bird.position.set(
        Math.cos(a) * radius,
        15.5 + Math.sin(time * 0.8 + i) * 0.5,
        Math.sin(a) * radius,
      );
      bird.rotation.y = -a - Math.PI / 2;
      const beat = Math.sin(time * 9 + i * 1.4) * 0.65;
      bird.children[0]!.rotation.x = -beat;
      bird.children[1]!.rotation.x = beat;
    });
  }

  /** Steam from the chai stall, and from a kitchen that is cooking. */
  private boil(step: number) {
    this.puffs.forEach((puff, i) => {
      puff.age = (puff.age + step * 0.45) % 1;
      const isKitchen = i % 2 === 1 && this.kitchen !== null;
      const from = isKitchen ? this.kitchen! : this.town.chai;
      place(
        this.steam,
        i,
        from.x + puff.drift * puff.age * 2.2,
        from.y + puff.age * (isKitchen ? 4.5 : 2.4),
        from.z + puff.drift * puff.age,
      );
    });
    moved(this.steam);
  }

  private flash(time: number) {
    if (this.mood.looks !== "storm") {
      this.bolt.visible = false;
      return;
    }
    if (time > this.nextStrike) {
      this.struck = time;
      this.nextStrike = time + 5 + this.random() * 7;
      this.bolt.geometry.setFromPoints(strike(this.random));
    }
    const age = time - this.struck;
    this.bolt.visible = age < 0.22;
    if (age >= 0 && age < 0.5)
      this.fill.intensity =
        this.wanted.fill + (age < 0.1 || age > 0.18 ? 2.4 * (1 - age * 2) : 0.2);
  }

  dispose() {
    this.glow.dispose();
    this.sun.shadow.map?.dispose();
  }
}

function strike(random: Random) {
  let [x, z] = [(random() - 0.5) * 40, (random() - 0.5) * 40];
  const points = [];
  for (let y = 24; y > 2; y -= 2.6 + random()) {
    points.push(new Vector3(x, y, z));
    x += (random() - 0.5) * 3.4;
    z += (random() - 0.5) * 3.4;
  }
  return points;
}
