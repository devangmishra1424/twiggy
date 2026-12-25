/** Draws the town and lets a person turn it, look closer and tap a shop. It draws only while it is
 * on screen, and stands still when less motion was asked for. */

import {
  Box3,
  BoxGeometry,
  CanvasTexture,
  InstancedMesh,
  Matrix4,
  Mesh,
  MeshBasicMaterial,
  MeshLambertMaterial,
  NeutralToneMapping,
  Object3D,
  PCFShadowMap,
  PerspectiveCamera,
  PlaneGeometry,
  Quaternion,
  Raycaster,
  RingGeometry,
  Scene,
  SRGBColorSpace,
  Vector2,
  Vector3,
  WebGLRenderer,
  type Group,
} from "three";

import { randomFrom } from "../art/random";
import { Atmosphere, type Mood } from "./atmosphere";
import { Builder, glazed, rising, risingMesh } from "./kit";
import { placeOn, scooter, traffic, type Paints } from "./traffic";
import { buildTown, routeBetween, type Shop, type Spot, type Town } from "./town";

/** A band of the hero, the whole screen, or the order's own picture that follows the scooter. */
export type View = "hero" | "full" | "order";

/** The part of the canvas that the island is fitted into. */
export interface Frame {
  x: number;
  y: number;
  width: number;
  height: number;
}

/** An order on its way. */
export interface Ride {
  restaurantId: string;
  stage: "cooking" | "riding" | "delivered";
  /** How far the scooter has come, from 0 to 1. */
  share: number;
}

export interface Options {
  city: string;
  shops: Shop[];
  mood: Mood;
  view: View;
  isCalm: boolean;
  frame: (width: number, height: number) => Frame;
  /** A shop, the person's home, or nothing was tapped. */
  onPick: (id: string | null) => void;
}

const FIELD = 30; // of view, in degrees
const HALF_WIDE = 44; // of the island as it is seen from a corner
const HALF_TALL = 30;
const START = -Math.PI * 0.75; // the corner from which the nearest shops show their fronts
/** What marks an order shows through buildings, as a route does on a map. */
const OVER = { transparent: true, depthTest: false, depthWrite: false } as const;

/** The town rises out of the ground once a visit. */
let hasRisen = false;

export class CityEngine {
  private renderer: WebGLRenderer;
  private scene = new Scene();
  private camera = new PerspectiveCamera(FIELD, 1, 1, 1600);
  private town: Town;
  private sky: Atmosphere;
  private clock = { value: 0 };
  private drive: ReturnType<typeof traffic>;
  private glass: MeshLambertMaterial;
  private signs: { plane: Mesh; spot: Spot; at: number }[] = [];
  private labels: HTMLElement | null = null;
  private watching: ResizeObserver;
  private seeing: IntersectionObserver;
  private isSeen = true;
  private last = performance.now();
  private time: number;
  private intro: boolean;
  private turn = 0;
  private spin = 0;
  private tilt = 0;
  /** A place to look at closely, and the side of it to come round to. */
  private focused: { at: Vector3; turn: number | null } | null = null;
  private zoom = 1;
  private distance = 100;
  private elevation = 0.62;
  private target = new Vector3(0, 1.5, 0);
  private touched = -10;
  /** While someone is on a name, the town holds still under it. */
  private isHeld = false;
  private courier: Group;
  /** Everything that marks an order in the town. */
  private marks: Mesh[] = [];
  private pins: Object3D[] = [];
  /** The pin that goes with the scooter, to find it from far off. */
  private beacon: Mesh | null = null;
  private halo: Mesh | null = null;
  /** The dashes still to be ridden over, and how far along the way each one is, from home back. */
  private dashed: InstancedMesh[] = [];
  private dashShares: number[] = [];
  private corners: { point: Vector3; share: number }[] = [];
  private ride: (Ride & { way: Vector2[]; since: number; speed: number }) | null = null;
  private shown = 0;
  /** Which way the order's camera looks and from how far, as it follows the scooter. */
  private follow: number | null = null;
  private reach = 0;
  private size = { width: 1, height: 1 };
  private drawing = 0;

  constructor(
    private host: HTMLElement,
    private options: Options,
  ) {
    const isSmall = window.innerWidth < 640;
    const renderer = new WebGLRenderer({ antialias: true, alpha: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, isSmall ? 1.75 : 2));
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = PCFShadowMap;
    renderer.outputColorSpace = SRGBColorSpace;
    renderer.toneMapping = NeutralToneMapping;
    this.renderer = renderer;
    const canvas = renderer.domElement;
    canvas.setAttribute("aria-hidden", "true");
    canvas.style.touchAction = options.view === "full" ? "none" : "pan-y";
    canvas.className = "block size-full cursor-grab active:cursor-grabbing";
    host.append(canvas);

    this.intro =
      !options.isCalm && (options.view === "full" || (options.view === "hero" && !hasRisen));
    hasRisen = true;
    this.time = this.intro ? 0 : 60;

    const builder = new Builder();
    this.town = buildTown(builder, options.city, options.shops, randomFrom(`town ${options.city}`));
    const clock = this.clock;
    this.glass = glazed(
      new MeshLambertMaterial({ vertexColors: true, emissive: "#ffbe55", emissiveIntensity: 0 }),
      clock,
    );
    const lamp = rising(new MeshBasicMaterial({ vertexColors: true }), clock);
    const layers = [
      ["solid", rising(new MeshLambertMaterial({ vertexColors: true }), clock)],
      ["glass", this.glass],
      ["lamp", lamp],
      ["water", rising(new MeshLambertMaterial({ vertexColors: true }), clock)],
    ] as const;
    for (const [layer, material] of layers) {
      const geometry = builder.merged(layer);
      if (!geometry) continue;
      const mesh = risingMesh(geometry, material, clock);
      mesh.receiveShadow = layer !== "lamp";
      mesh.castShadow = layer === "solid";
      mesh.frustumCulled = false;
      this.scene.add(mesh);
    }

    this.town.spots.forEach((spot, i) => this.hang(spot, 0.55 + i * 0.07));
    const paints: Paints = {
      solid: new MeshLambertMaterial({ vertexColors: true }),
      lamp: new MeshBasicMaterial({ vertexColors: true }),
    };
    this.drive = traffic(paints);
    this.courier = scooter(paints, "#e5482b", "#1f7a4d");
    this.courier.scale.setScalar(options.view === "order" ? 2.4 : 1.6);
    this.courier.visible = false;
    this.scene.add(this.drive.group, this.courier);

    this.sky = new Atmosphere(
      this.scene,
      this.camera,
      this.town,
      isSmall,
      options.view === "order",
    );
    this.sky.set(options.mood, true);

    this.listen(canvas);
    this.watching = new ResizeObserver(() => this.resize());
    this.watching.observe(host);
    this.seeing = new IntersectionObserver(([entry]) => {
      this.isSeen = entry!.isIntersecting;
      this.run();
    });
    this.seeing.observe(host);
    this.resize();
    this.run();
    void document.fonts.load('700 40px "Figtree Variable"').then(() => {
      for (const { plane, spot } of this.signs) paint(plane, spot);
      this.draw();
    });
  }

  private hang(spot: Spot, at: number) {
    const canvas = document.createElement("canvas");
    canvas.width = 540;
    canvas.height = 100;
    const texture = new CanvasTexture(canvas);
    texture.colorSpace = SRGBColorSpace;
    texture.anisotropy = 4;
    const plane = new Mesh(new PlaneGeometry(5.3, 0.98), new MeshBasicMaterial({ map: texture }));
    plane.position.copy(spot.sign.position);
    plane.rotation.y = spot.sign.ry;
    paint(plane, spot);
    this.signs.push({ plane, spot, at });
    this.scene.add(plane);
  }

  setMood(mood: Mood, isAtOnce: boolean) {
    this.sky.set(mood, isAtOnce || this.options.isCalm);
    this.draw();
  }

  /** Comes close to a shop or to home, round to its front. Null steps back again. */
  focus(id: string | null) {
    const spot = this.town.spots.find((each) => each.shop.id === id);
    const home = id === "home" ? this.town.home.top : null;
    const top = spot?.top ?? home;
    if (!top) {
      this.focused = null;
    } else {
      const front = (spot ? spot.sign.ry : Math.PI) + 0.45; // a little from the side
      const by = front - (START + this.turn + this.spin);
      const short = Math.atan2(Math.sin(by), Math.cos(by)); // the shorter way round
      this.focused = { at: new Vector3(top.x * 0.85, 1.5, top.z * 0.85), turn: this.turn + short };
    }
    this.sky.near(this.focused !== null || this.options.view === "order");
    this.touched = this.time;
    this.draw();
  }

  /** Where the names go. Each child with data-place is kept over its place. */
  setLabels(labels: HTMLElement | null) {
    this.labels = labels;
    for (const [type, isHeld] of [
      ["pointerover", true],
      ["pointerout", false],
      ["focusin", true],
      ["focusout", false],
    ] as const)
      labels?.addEventListener(type, () => (this.isHeld = isHeld));
    this.draw();
  }

  /** Puts an order on the road, or takes it off. */
  setRide(ride: Ride | null) {
    const spot = ride && this.town.spots.find((each) => each.shop.id === ride.restaurantId);
    this.courier.visible = Boolean(spot);
    this.sky.kitchen = spot && ride!.stage === "cooking" ? spot.top : null;
    if (!ride || !spot) {
      this.ride = null;
      this.unmark();
      this.draw();
      return;
    }
    const before = this.ride?.restaurantId === ride.restaurantId ? this.ride : null;
    const way = before?.way ?? [
      ...routeBetween(spot.kerb, this.town.home.kerb),
      this.town.home.door,
    ];
    const speed =
      before && ride.share > before.share
        ? (ride.share - before.share) / Math.max(1, this.time - before.since)
        : (before?.speed ?? 0);
    if (!before) this.shown = ride.share;
    this.ride = {
      ...ride,
      way,
      since: before && ride.share === before.share ? before.since : this.time,
      speed,
    };
    if (!before) this.markOut(spot, way);
    this.draw();
  }

  /** Pins over the kitchen, home and the scooter, a ring under it, and the way there in dashes. */
  private markOut(spot: Spot, way: Vector2[]) {
    this.unmark();
    const mark = <T extends Mesh>(mesh: T, order: number) => {
      mesh.renderOrder = order;
      mesh.frustumCulled = false;
      this.marks.push(mesh);
      this.scene.add(mesh);
      return mesh;
    };
    const pin = (colour: string, at: Vector3, isRound: boolean) => {
      const builder = new Builder();
      if (isRound) builder.ball(0.7, colour, 0, 1.6, 0, 1);
      builder.cone(isRound ? 0.5 : 0.65, isRound ? 1.1 : 1.3, colour, 0, 0, 0, 10, { rx: Math.PI });
      const material = new MeshBasicMaterial({ vertexColors: true, ...OVER });
      const mesh = mark(new Mesh(builder.merged("solid")!, material), 3);
      mesh.position.copy(at);
      mesh.userData.y = at.y;
      this.pins.push(mesh);
      return mesh;
    };
    pin("#ffc530", spot.top, true);
    pin("#ff6b4a", this.town.home.top, true);
    // Close up, the scooter needs none: it would only stand over it.
    if (this.options.view !== "order") this.beacon = pin("#ffc530", new Vector3(0, 5.2, 0), false);
    const ring = new RingGeometry(1.5, 2.1, 40).rotateX(-Math.PI / 2);
    this.halo = mark(new Mesh(ring, new MeshBasicMaterial({ color: "#ffc530", ...OVER })), 2);

    const total = way.slice(1).reduce((sum, point, i) => sum + point.distanceTo(way[i]!), 0);
    const dashes: { at: Matrix4; share: number }[] = [];
    const up = new Vector3(0, 1, 0);
    const size = new Vector3(1, 1, 1);
    let done = 0;
    for (let i = 1; i < way.length; i++) {
      const [from, to] = [way[i - 1]!, way[i]!];
      const length = from.distanceTo(to);
      const turn = new Quaternion().setFromAxisAngle(up, Math.atan2(from.y - to.y, to.x - from.x));
      for (let along = 0.5; along < length; along += 1.6) {
        const point = from.clone().lerp(to, along / length);
        const at = new Matrix4().compose(new Vector3(point.x, 0.14, point.y), turn, size);
        dashes.push({ at, share: (done + along) / total });
      }
      done += length;
      this.corners.push({ point: new Vector3(to.x, 1, to.y), share: done / total });
    }
    // From home backwards, so that drawing only the first of them leaves what is still to go.
    dashes.reverse();
    this.dashShares = dashes.map((dash) => dash.share);
    const box = new BoxGeometry(0.9, 0.1, 0.36);
    for (const [look, order] of [
      [{ color: "#ffc530" }, 0],
      // A faint copy, seen where a building is in the way.
      [{ color: "#ffc530", opacity: 0.4, ...OVER }, 1],
    ] as const) {
      const dash = new InstancedMesh(box, new MeshBasicMaterial(look), dashes.length);
      dashes.forEach((each, i) => dash.setMatrixAt(i, each.at));
      this.dashed.push(mark(dash, order));
    }
  }

  private unmark() {
    for (const mesh of this.marks) {
      this.scene.remove(mesh);
      mesh.geometry.dispose();
      (mesh.material as MeshBasicMaterial).dispose();
      if (mesh instanceof InstancedMesh) mesh.dispose();
    }
    this.marks = [];
    this.pins = [];
    this.beacon = null;
    this.halo = null;
    this.dashed = [];
    this.corners = [];
    this.follow = null;
    this.reach = 0;
  }

  private resize() {
    const { clientWidth: width, clientHeight: height } = this.host;
    if (!width || !height) return;
    this.size = { width, height };
    this.renderer.setSize(width, height, false);
    const camera = this.camera;
    camera.aspect = width / height;
    const frame = this.options.frame(width, height);
    const tan = Math.tan((FIELD * Math.PI) / 360);
    // An upright screen is filled by looking down more and letting the corners go.
    const isUpright = frame.width / frame.height < 0.9;
    // Far enough for the island to fit the frame, both ways.
    this.distance = Math.max(
      ((isUpright ? HALF_WIDE * 0.74 : HALF_WIDE) * height) / (tan * frame.width),
      (HALF_TALL * height) / (tan * frame.height),
    );
    this.elevation = isUpright ? 0.92 : 0.6;
    const centre = new Vector2(frame.x + frame.width / 2, frame.y + frame.height / 2);
    camera.setViewOffset(width, height, width / 2 - centre.x, height / 2 - centre.y, width, height);
    camera.updateProjectionMatrix();
    const moon: [number, number] =
      this.options.view === "full" ? [0.12, 0.18] : [0.93, width >= 768 ? 0.17 : 0.08];
    this.sky.fit(width, height, centre, moon);
    this.draw();
  }

  private listen(canvas: HTMLCanvasElement) {
    const down = new Map<number, { x: number; y: number }>();
    let start = { x: 0, y: 0, at: 0 };
    let isDragging = false;
    const spread = () => {
      const [a, b] = [...down.values()];
      return Math.hypot(a!.x - b!.x, a!.y - b!.y);
    };
    canvas.addEventListener("pointerdown", (event) => {
      down.set(event.pointerId, { x: event.clientX, y: event.clientY });
      if (down.size === 1) {
        start = { x: event.clientX, y: event.clientY, at: performance.now() };
        isDragging = false;
      }
    });
    canvas.addEventListener("pointermove", (event) => {
      const before = down.get(event.pointerId);
      if (!before) {
        if (event.pointerType === "mouse")
          canvas.style.cursor = this.pick(event) && this.options.view !== "order" ? "pointer" : "";
        return;
      }
      if (down.size === 2 && this.options.view === "full") {
        const was = spread();
        down.set(event.pointerId, { x: event.clientX, y: event.clientY });
        this.zoomBy(was / Math.max(1, spread()));
        isDragging = true;
        return;
      }
      const [dx, dy] = [event.clientX - before.x, event.clientY - before.y];
      down.set(event.pointerId, { x: event.clientX, y: event.clientY });
      if (!isDragging && Math.hypot(event.clientX - start.x, event.clientY - start.y) < 6) return;
      if (!isDragging) canvas.setPointerCapture(event.pointerId);
      isDragging = true;
      this.turn -= dx * 0.007;
      if (this.focused) this.focused.turn = null;
      if (this.options.view === "full")
        this.tilt = Math.min(0.5, Math.max(-0.3, this.tilt + dy * 0.004));
      this.touched = this.time;
      this.draw();
    });
    const up = (event: PointerEvent) => {
      const wasTap =
        down.size === 1 &&
        !isDragging &&
        event.type === "pointerup" &&
        performance.now() - start.at < 600;
      down.delete(event.pointerId);
      if (wasTap) this.options.onPick(this.pick(event));
    };
    canvas.addEventListener("pointerup", up);
    canvas.addEventListener("pointercancel", up);
    if (this.options.view === "full")
      canvas.addEventListener(
        "wheel",
        (event) => {
          event.preventDefault();
          this.zoomBy(Math.exp(event.deltaY * 0.0012));
        },
        { passive: false },
      );
  }

  /** Turns by a step, for the keyboard and the buttons. */
  turnBy(angle: number) {
    if (this.focused) this.focused.turn = null;
    this.turn += angle;
    this.touched = this.time;
    this.draw();
  }

  zoomBy(factor: number) {
    this.zoom = Math.min(1.25, Math.max(0.42, this.zoom * factor));
    this.touched = this.time;
    this.draw();
  }

  /** Which shop, or home, is under the pointer. */
  private pick(event: PointerEvent): string | null {
    const box = this.renderer.domElement.getBoundingClientRect();
    const at = new Vector2(
      ((event.clientX - box.left) / box.width) * 2 - 1,
      -((event.clientY - box.top) / box.height) * 2 + 1,
    );
    const ray = new Raycaster();
    ray.setFromCamera(at, this.camera);
    const places = [
      ...this.town.spots.map((spot) => ({ id: spot.shop.id, box: spot.box })),
      { id: "home", box: this.town.home.box },
    ];
    let nearest: { id: string; far: number } | null = null;
    const hit = new Vector3();
    for (const place of places) {
      if (!ray.ray.intersectBox(place.box, hit)) continue;
      const far = hit.distanceTo(this.camera.position);
      if (!nearest || far < nearest.far) nearest = { id: place.id, far };
    }
    return nearest?.id ?? null;
  }

  private run() {
    const moving = this.isSeen && !this.options.isCalm;
    this.last = performance.now();
    this.renderer.setAnimationLoop(moving ? () => this.frame() : null);
    if (!moving) this.draw();
  }

  /** One picture, when nothing moves by itself. */
  private draw() {
    if (this.isSeen && !this.options.isCalm) return; // the loop draws
    cancelAnimationFrame(this.drawing);
    this.drawing = requestAnimationFrame(() => this.frame());
  }

  private frame() {
    const now = performance.now();
    const isCalm = this.options.isCalm;
    // Real time, so that a slow device sees the same rise. Capped, for a tab left in the background.
    const step = isCalm ? 0 : Math.min(0.25, (now - this.last) / 1000);
    this.last = now;
    this.time += step;
    this.clock.value = isCalm ? 100 : this.time;

    for (const { plane, at } of this.signs) {
      const grown = Math.min(1, Math.max(0, (this.clock.value - at) / 0.8));
      plane.visible = grown > 0;
      plane.scale.y = grown;
      plane.position.y = 3.07 * grown;
    }
    const isDriving = this.clock.value > 1.8;
    this.drive.group.visible = isDriving;
    this.drive.move(isCalm ? 7 : this.time);
    this.move(step);
    this.sky.update(this.time, step, this.distance * this.zoom);
    this.glass.emissiveIntensity = this.sky.lit ? 1.1 : 0;
    this.look(step);
    this.renderer.render(this.scene, this.camera);
    this.tag();
  }

  /** The scooter rides towards where it is said to be, and a little past it, so it never stalls. */
  private move(step: number) {
    for (const pin of this.pins) {
      pin.position.y = (pin.userData.y as number) + Math.sin(this.time * 2.4) * 0.3;
      pin.rotation.y = this.time * 1.5;
    }
    const ride = this.ride;
    if (!ride) return;
    // It sets off at once, at a gentle pace, before there is a second report to measure by.
    const pace = Math.max(ride.speed, 1 / 240);
    const ahead = Math.min(this.time - ride.since, 12) * pace;
    const target =
      ride.stage === "delivered"
        ? 1
        : ride.stage === "cooking"
          ? 0
          : Math.min(0.97, ride.share + ahead);
    this.shown = this.options.isCalm
      ? target
      : this.shown + (target - this.shown) * Math.min(1, step * 1.4);
    placeOn(this.courier, ride.way, this.shown);
    const { x, z } = this.courier.position;
    this.beacon?.position.set(x, this.beacon.position.y, z);
    // A ring that goes out from the scooter again and again, as a live place does on a map.
    const pulse = this.options.isCalm ? 0 : (this.time * 0.8) % 1;
    this.halo!.position.set(x, 0.2, z);
    this.halo!.scale.setScalar(1 + pulse);
    (this.halo!.material as MeshBasicMaterial).opacity = 0.9 * (1 - pulse * 0.9);
    const ridden = this.dashShares.findIndex((share) => share <= this.shown);
    for (const dash of this.dashed) dash.count = ridden < 0 ? this.dashShares.length : ridden;
  }

  private look(step: number) {
    const { view, isCalm } = this.options;
    const intro = this.intro ? Math.min(1, this.time / 2.8) : 1;
    const rest = (1 - intro) ** 3; // how much of the way in is still to go
    if (view === "full" && !isCalm && !this.focused && !this.isHeld && this.time - this.touched > 5)
      this.spin += step * 0.045;
    const turn = this.focused?.turn ?? null;
    if (turn !== null) this.turn += (turn - this.turn) * (isCalm ? 1 : Math.min(1, step * 2.4));
    const sway = view === "hero" && !isCalm ? Math.sin(this.time * 0.16) * 0.22 : 0;
    let angle = START + this.turn + this.spin + sway - rest * 1.2;
    const height = (view === "order" ? 1 : this.elevation) + this.tilt + rest * 0.3;
    let distance = this.distance * this.zoom * (1 + rest * 0.45);
    // Looking a little under the middle lifts the island, whose near corner reaches lowest.
    const target = new Vector3(0, view === "hero" ? -4 : view === "full" ? -1.5 : 0.5, 0);
    if (this.focused) {
      target.copy(this.focused.at);
      // An upright screen is narrow: not so close there.
      distance *= this.size.width < this.size.height ? 0.74 : 0.58;
    } else if (view === "order" && this.ride) {
      // Side on to the way home: the kitchen to the left, the door to the right.
      const home = this.town.home.door;
      const [x, z] = [home.x - this.courier.position.x, home.y - this.courier.position.z];
      // Close to the door the line to it swings about, so the view stays as it was. Once it is
      // there, the view comes round to the front of the house.
      let side = Math.hypot(x, z) > 9 ? Math.atan2(-z, x) : (this.follow ?? START);
      if (this.ride.stage === "delivered") side = Math.PI + 0.55;
      this.follow ??= side;
      const by = Math.atan2(Math.sin(side - this.follow), Math.cos(side - this.follow));
      this.follow += by * (isCalm ? 1 : Math.min(1, step * 0.8));
      angle = this.follow + this.turn;
      const shot = this.shot(angle, height);
      target.copy(shot.at);
      this.reach += (shot.reach - this.reach) * (isCalm || !this.reach ? 1 : Math.min(1, step));
      distance = this.reach * this.zoom;
    }
    this.target.lerp(target, isCalm ? 1 : Math.min(1, step * 1.8));
    this.camera.position
      .set(Math.cos(height) * Math.sin(angle), Math.sin(height), Math.cos(height) * Math.cos(angle))
      .multiplyScalar(distance)
      .add(this.target);
    this.camera.lookAt(this.target);
  }

  /** Where to look, and from how far, to have all that is left of the way in the picture. */
  private shot(angle: number, height: number) {
    const ride = this.ride!;
    const points = [
      raised(this.courier.position),
      raised(this.town.home.top),
      ...this.corners.filter((corner) => corner.share > this.shown).map((corner) => corner.point),
    ];
    const kitchen = this.town.spots.find((each) => each.shop.id === ride.restaurantId);
    if (ride.stage === "cooking" && kitchen) points.push(raised(kitchen.top));
    const at = new Box3().setFromPoints(points).getCenter(new Vector3()).setY(1);
    const tan = Math.tan((FIELD * Math.PI) / 360);
    const aspect = this.size.width / this.size.height;
    let reach = 36;
    for (const point of points) {
      const [x, y, z] = [point.x - at.x, point.y - at.y, point.z - at.z];
      const across = Math.abs(x * Math.cos(angle) - z * Math.sin(angle));
      const near = x * Math.sin(angle) + z * Math.cos(angle); // towards the camera
      const up = Math.abs(y * Math.cos(height) - near * Math.sin(height));
      const deep = near * Math.cos(height) + y * Math.sin(height);
      reach = Math.max(reach, deep + (Math.max(across / aspect, up) / tan) * 1.22);
    }
    return { at, reach: Math.min(reach, this.distance) };
  }

  /** Keeps each name over its place. One that would cover a nearer one shrinks to a dot. */
  private tag() {
    const labels = this.labels;
    if (!labels) return;
    const { width, height } = this.size;
    const at = new Vector3();
    const placed: [number, number, number, number][] = [];
    const items = [...(labels.children as HTMLCollectionOf<HTMLElement>)]
      .map((node) => {
        const id = node.dataset.place!;
        const spot = this.town.spots.find((each) => each.shop.id === id);
        const place = spot?.top ?? (id === "home" ? this.town.home.top : null);
        if (!place) return null;
        // A name stands above the pin of its place, where there is one.
        const isPinned = this.ride !== null && (id === this.ride.restaurantId || id === "home");
        const top = isPinned ? place.clone().setY(place.y + 2.6) : place;
        const far = top.distanceTo(this.camera.position);
        at.copy(top).project(this.camera);
        return { node, far, x: ((at.x + 1) / 2) * width, y: ((1 - at.y) / 2) * height };
      })
      .filter((item) => item !== null)
      .toSorted(
        (a, b) =>
          Number(b.node.dataset.first ?? 0) - Number(a.node.dataset.first ?? 0) || a.far - b.far,
      );
    for (const { node, x, y } of items) {
      const [w, h] = [Number(node.dataset.width), Number(node.dataset.height)];
      if (!w) {
        node.dataset.width = String(node.offsetWidth);
        node.dataset.height = String(node.offsetHeight);
      }
      let top = y;
      const covers = () =>
        placed.some(([l, t, r, b]) => x - w / 2 < r && x + w / 2 > l && top - h < b && top > t);
      for (let i = 0; i < 2 && covers(); i++) top -= h + 3;
      const isTucked = covers();
      if (!isTucked) placed.push([x - w / 2, top - h, x + w / 2, top]);
      node.toggleAttribute("data-tucked", isTucked);
      const gone =
        !this.clock.value || this.clock.value < 2 || x < 0 || x > width || y < 0 || y > height;
      node.style.visibility = gone ? "hidden" : "visible";
      // A whole name stays in the picture, even where its place is at the very edge.
      const half = isTucked ? 0 : (w || node.offsetWidth) / 2 + 4;
      const along = Math.min(Math.max(x, half), Math.max(half, width - half));
      node.style.transform = `translate3d(${along.toFixed(1)}px, ${(isTucked ? y : top).toFixed(1)}px, 0) translate(-50%, -100%)`;
    }
  }

  dispose() {
    this.renderer.setAnimationLoop(null);
    cancelAnimationFrame(this.drawing);
    this.watching.disconnect();
    this.seeing.disconnect();
    this.scene.traverse((object) => {
      const { geometry, material } = object as Mesh;
      geometry?.dispose();
      for (const each of [material].flat()) {
        if (!each) continue;
        (each as MeshBasicMaterial).map?.dispose();
        each.dispose();
      }
    });
    this.sky.dispose();
    this.renderer.dispose();
    this.renderer.forceContextLoss();
    this.renderer.domElement.remove();
  }
}

/** A place with room over it for its pin and name. */
const raised = (point: Vector3) => point.clone().setY(point.y + 4);

/** A shop's name on its board. */
function paint(plane: Mesh, spot: Spot) {
  const texture = (plane.material as MeshBasicMaterial).map as CanvasTexture;
  const pen = (texture.image as HTMLCanvasElement).getContext("2d")!;
  pen.fillStyle = spot.shop.isOpen ? spot.sign.colour : "#7f7a70";
  pen.fillRect(0, 0, 540, 100);
  pen.fillStyle = "#fffaf0";
  pen.textAlign = "center";
  pen.textBaseline = "middle";
  let size = 62;
  do pen.font = `700 ${(size -= 4)}px "Figtree Variable", system-ui, sans-serif`;
  while (pen.measureText(spot.shop.name).width > 500 && size > 30);
  pen.fillText(spot.shop.name, 270, 54, 510);
  texture.needsUpdate = true;
}
