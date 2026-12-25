/** Simple shapes, coloured and put in place, then joined into a few large meshes so that the whole
 * town draws in a handful of calls. Each shape knows when it comes up out of the ground. */

import {
  BoxGeometry,
  BufferAttribute,
  Color,
  ConeGeometry,
  CylinderGeometry,
  Euler,
  IcosahedronGeometry,
  Matrix4,
  Mesh,
  MeshDepthMaterial,
  Quaternion,
  RGBADepthPacking,
  SphereGeometry,
  Vector3,
  type BufferGeometry,
  type Material,
} from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";

/** What a shape is made of: lit like anything else, glass that glows after dark, lamps, water. */
export type Layer = "solid" | "glass" | "lamp" | "water";

export interface Turn {
  rx?: number;
  ry?: number;
  rz?: number;
  layer?: Layer;
}

const UP = new Vector3(1, 1, 1);

export class Builder {
  private parts: Record<Layer, BufferGeometry[]> = { solid: [], glass: [], lamp: [], water: [] };
  private base = new Matrix4();
  /** Seconds after which what is added now comes up out of the ground. */
  rise = 0;

  /** Draws in the frame of a place: moved to x, z and turned about the vertical. */
  at(x: number, z: number, ry: number, draw: () => void, y = 0) {
    const before = this.base;
    this.base = before.clone().multiply(new Matrix4().makeRotationY(ry).setPosition(x, y, z));
    draw();
    this.base = before;
  }

  add(shape: BufferGeometry, colour: string, x: number, y: number, z: number, turn: Turn = {}) {
    const geometry = shape.index ? shape.toNonIndexed() : shape;
    geometry.deleteAttribute("uv");
    const place = new Matrix4().compose(
      new Vector3(x, y, z),
      new Quaternion().setFromEuler(new Euler(turn.rx ?? 0, turn.ry ?? 0, turn.rz ?? 0)),
      UP,
    );
    geometry.applyMatrix4(this.base.clone().multiply(place));
    const count = geometry.getAttribute("position").count;
    const { r, g, b } = new Color(colour);
    const colours = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) colours.set([r, g, b], i * 3);
    geometry.setAttribute("color", new BufferAttribute(colours, 3));
    geometry.setAttribute("aRise", new BufferAttribute(new Float32Array(count).fill(this.rise), 1));
    // A number of its own for each shape, so that not every window is lit.
    const spot =
      place.elements[12]! * 12.99 + place.elements[13]! * 78.23 + place.elements[14]! * 37.72;
    const seed = Math.abs(Math.sin(spot + this.base.elements[12]!) * 43758.55) % 1;
    geometry.setAttribute("aSeed", new BufferAttribute(new Float32Array(count).fill(seed), 1));
    this.parts[turn.layer ?? "solid"].push(geometry);
  }

  /** A box that stands on y. */
  box(w: number, h: number, d: number, colour: string, x: number, y: number, z: number, t?: Turn) {
    this.add(new BoxGeometry(w, h, d), colour, x, y + h / 2, z, t);
  }

  /** A column that stands on y. */
  column(
    top: number,
    bottom: number,
    h: number,
    colour: string,
    x: number,
    y: number,
    z: number,
    sides = 10,
    t?: Turn,
  ) {
    this.add(new CylinderGeometry(top, bottom, h, sides), colour, x, y + h / 2, z, t);
  }

  cone(r: number, h: number, colour: string, x: number, y: number, z: number, sides = 8, t?: Turn) {
    this.add(new ConeGeometry(r, h, sides), colour, x, y + h / 2, z, t);
  }

  /** A faceted ball, for leaves and clouds. */
  ball(r: number, colour: string, x: number, y: number, z: number, detail = 0, t?: Turn) {
    this.add(new IcosahedronGeometry(r, detail), colour, x, y, z, t);
  }

  /** The upper half of a ball, standing on y. */
  dome(r: number, colour: string, x: number, y: number, z: number, sides = 14, t?: Turn) {
    this.add(
      new SphereGeometry(r, sides, Math.ceil(sides / 2), 0, Math.PI * 2, 0, Math.PI / 2),
      colour,
      x,
      y,
      z,
      t,
    );
  }

  /** All of one layer as one shape, or nothing if nothing is made of it. */
  merged(layer: Layer): BufferGeometry | null {
    return this.parts[layer].length ? mergeGeometries(this.parts[layer]) : null;
  }
}

/** Makes a material raise each shape out of the ground at its own moment, with a little bounce. */
export function rising<M extends Material>(material: M, clock: { value: number }): M {
  material.onBeforeCompile = (shader) => {
    shader.uniforms.uTime = clock;
    shader.vertexShader =
      `uniform float uTime;\nattribute float aRise;\n${shader.vertexShader}`.replace(
        "#include <begin_vertex>",
        `#include <begin_vertex>
       float grown = clamp((uTime - aRise) / 0.8, 0.0, 1.0);
       float eased = 1.0 + 2.4 * pow(grown - 1.0, 3.0) + 1.4 * pow(grown - 1.0, 2.0);
       transformed.y *= max(eased, 0.0);`,
      );
  };
  material.customProgramCacheKey = () => "rising";
  return material;
}

/** Windows that rise like the rest and, when the light is on, glow each a little differently. */
export function glazed<M extends Material>(material: M, clock: { value: number }): M {
  rising(material, clock);
  const rise = material.onBeforeCompile.bind(material);
  material.onBeforeCompile = (shader, renderer) => {
    rise(shader, renderer);
    shader.vertexShader =
      `attribute float aSeed;\nvarying float vSeed;\n${shader.vertexShader}`.replace(
        "#include <begin_vertex>",
        "#include <begin_vertex>\n vSeed = aSeed;",
      );
    shader.fragmentShader = `varying float vSeed;\n${shader.fragmentShader}`.replace(
      "#include <emissivemap_fragment>",
      `#include <emissivemap_fragment>
       totalEmissiveRadiance *= step(0.3, vSeed) * (0.55 + 0.45 * fract(vSeed * 7.13));`,
    );
  };
  material.customProgramCacheKey = () => "glazed";
  return material;
}

/** A mesh whose shadow rises with it. */
export function risingMesh(geometry: BufferGeometry, material: Material, clock: { value: number }) {
  const mesh = new Mesh(geometry, material);
  mesh.customDepthMaterial = rising(
    new MeshDepthMaterial({ depthPacking: RGBADepthPacking }),
    clock,
  );
  return mesh;
}
