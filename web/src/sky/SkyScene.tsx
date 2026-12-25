/** The sky behind a greeting: the sun or the moon on its way, clouds, rain, stars and the city's
 * roofs. All of it is decoration, hidden from those who hear the page. */

import { useEffect, useMemo, useRef, type CSSProperties, type RefObject } from "react";

import { randomFrom, type Random } from "../art/random";
import cloudRain from "../assets/3d/cloud-rain.webp";
import cloud from "../assets/3d/cloud.webp";
import moon from "../assets/3d/moon.webp";
import sun from "../assets/3d/sun.webp";
import { moonAge, useSky, type Looks, type Sky } from "./sky";

interface Props {
  /** Where the sun or the moon goes on a page that has its words elsewhere. */
  orb?: "page" | "door";
}

export function SkyScene({ orb }: Props) {
  const sky = useSky();
  const scene = useRef<HTMLDivElement>(null);
  useParallax(scene);
  const { phase, looks, feels } = sky;
  const isDark = phase === "night" || phase === "dusk";
  const isWet = looks === "rain" || looks === "storm";
  const hasStars = (isDark || phase === "dawn") && !isWet && looks !== "overcast";
  return (
    <div
      ref={scene}
      aria-hidden
      data-sky-scene={orb ?? ""}
      className="pointer-events-none absolute inset-0 overflow-hidden rounded-[inherit]"
    >
      {hasStars && <Stars isFaint={phase !== "night"} />}
      <Orb sky={sky} place={orb ? `sky-orb-${orb}` : ""} />
      <div className="sky-near absolute inset-0">
        <Clouds looks={looks} />
      </div>
      {isWet && <Rain isHeavy={looks === "storm"} />}
      {looks === "storm" && <div className="sky-lightning" />}
      {looks === "fog" && <Mist />}
      {feels === "heat" && <div className="sky-haze" />}
      <Skyline isLit={isDark} />
    </div>
  );
}

/** The sun by day and the moon by night, on their way across the right of the sky. */
function Orb({ sky: { phase, looks, across }, place }: { sky: Sky; place: string }) {
  const isMoon = phase === "night";
  const way = { "--across": across, "--height": Math.sin(Math.PI * across) };
  if (looks === "rain" || looks === "storm") return null; // behind the rain clouds
  return (
    <div
      className={`sky-orb sky-far ${place} ${looks === "overcast" ? "opacity-35" : looks === "fog" ? "opacity-60" : ""}`}
      style={way as CSSProperties}
    >
      <div className={isMoon ? "sky-moonlight" : "sky-sunlight"} />
      <img src={isMoon ? moon : sun} alt="" className="relative block w-full" />
      {isMoon && <Shade age={moonAge()} />}
    </div>
  );
}

/** Tonight's shadow on the moon, which is drawn full. */
function Shade({ age }: { age: number }) {
  const waxing = age < 0.5;
  const since = waxing ? age : 1 - age; // from the new moon, on the side where it grows
  const edge = Math.abs(Math.cos(2 * Math.PI * since)); // of the line between light and dark
  return (
    <svg
      viewBox="-1 -1 2 2"
      className={`absolute inset-0 size-full ${waxing ? "" : "-scale-x-100"}`}
    >
      <path
        d={`M0-1A1 1 0 0 0 0 1A${edge.toFixed(3)} 1 0 0 ${since < 0.25 ? 0 : 1} 0-1Z`}
        fill="rgb(6 12 28 / 0.84)"
      />
    </svg>
  );
}

const HOW_MANY: Record<Looks, number> = {
  clear: 1,
  cloudy: 2,
  overcast: 3,
  fog: 1,
  rain: 3,
  storm: 3,
};

function Clouds({ looks }: { looks: Looks }) {
  const isDark = looks === "rain" || looks === "storm";
  return Array.from({ length: HOW_MANY[looks] }, (_, i) => (
    <img
      key={i}
      src={isDark ? cloudRain : cloud}
      alt=""
      className={`sky-cloud sky-cloud-${i + 1} ${looks === "clear" ? "opacity-40" : ""}`}
    />
  ));
}

const many = <T,>(seed: string, count: number, one: (random: Random) => T) => {
  const random = randomFrom(seed);
  return Array.from({ length: count }, () => one(random));
};

function Rain({ isHeavy }: { isHeavy: boolean }) {
  const drops = useMemo(
    () =>
      many("rain", isHeavy ? 90 : 55, (random) => ({
        left: `${random() * 104 - 2}%`,
        animationDelay: `${-random()}s`,
        animationDuration: `${0.55 + random() * 0.35}s`,
        opacity: 0.35 + random() * 0.5,
      })),
    [isHeavy],
  );
  return (
    <div className="sky-rain">
      {drops.map((style, i) => (
        <i key={i} style={style} />
      ))}
    </div>
  );
}

function Stars({ isFaint }: { isFaint: boolean }) {
  const stars = useMemo(
    () =>
      many("stars", 70, (random) => {
        const size = `${1 + random() * random() * 1.4}px`;
        return {
          left: `${random() * 100}%`,
          top: `${random() * 72}%`,
          width: size,
          height: size,
          animationDelay: `${-random() * 6}s`,
          animationDuration: `${2.5 + random() * 4}s`,
        };
      }),
    [],
  );
  return (
    <div className={`absolute inset-0 ${isFaint ? "opacity-35" : ""}`}>
      {stars.map((style, i) => (
        <i key={i} className="sky-star" style={style} />
      ))}
      {!isFaint && <i className="sky-shooting-star" />}
    </div>
  );
}

const Mist = () => (
  <>
    <div className="sky-mist top-1/4" />
    <div className="sky-mist top-1/2 [animation-delay:-9s]" />
    <div className="sky-mist bottom-0 [animation-delay:-17s]" />
  </>
);

/** Roofs of many heights, with water tanks and the odd palm, as an Indian city has. */
function cityOf(random: Random, width: number) {
  const roofs: string[] = [];
  const windows: string[] = [];
  for (let x = -10; x < width;) {
    const wide = 26 + random() * 40;
    const tall = 14 + random() * 34 + (random() < 0.15 ? 18 : 0);
    const top = 90 - tall;
    roofs.push(`M${x.toFixed(0)} 90V${top.toFixed(0)}h${wide.toFixed(0)}V90Z`);
    const crown = random();
    const middle = x + wide / 2;
    if (crown < 0.18) roofs.push(`M${middle - 7} ${top}a7 7 0 0 1 14 0Z`);
    else if (crown < 0.34) roofs.push(`M${x + 5} ${top}v-7h10v7Z`);
    else if (crown < 0.42) roofs.push(`M${middle} ${top}h1.5v-11h-1.5Z`);
    for (let down = top + 5; down < 82; down += 8)
      for (let along = x + 4; along < x + wide - 6; along += 8)
        if (random() < 0.17) windows.push(`M${along.toFixed(0)} ${down.toFixed(0)}h3v4h-3Z`);
    x += wide + 1;
    if (random() < 0.13) {
      // a palm between two houses
      roofs.push(`M${x + 6} 90q3-22 1-36h3q3 16-1 36Z`);
      const at = `${x + 9} 53`;
      for (const leaf of [
        "q-12-6-18 6q8-4 18-3",
        "q-4-12-17-10q10 2 17 13",
        "q6-12 18-8q-10 1-18 11",
        "q12-4 16 9q-7-5-16-5",
      ])
        roofs.push(`M${at}${leaf}Z`);
      x += 18;
    }
  }
  return { roofs: roofs.join(""), windows: windows.join("") };
}

function Skyline({ isLit }: { isLit: boolean }) {
  const city = useMemo(() => cityOf(randomFrom("skyline"), 1200), []);
  return (
    <svg viewBox="0 0 1200 90" preserveAspectRatio="xMidYMax slice" className="sky-skyline">
      <path d={city.roofs} fill="rgb(3 16 13 / 0.42)" />
      <path d={city.windows} className={isLit ? "fill-turmeric-300/70" : "fill-white/12"} />
    </svg>
  );
}

/** The sky moves a little against the pointer, the near things more than the far ones. */
function useParallax(scene: RefObject<HTMLElement | null>) {
  useEffect(() => {
    const box = scene.current;
    const can = matchMedia("(pointer: fine) and (prefers-reduced-motion: no-preference)").matches;
    if (!box || !can) return;
    const follow = ({ clientX, clientY }: PointerEvent) => {
      const { left, top, width, height } = box.getBoundingClientRect();
      if (clientX < left || clientX > left + width || clientY < top || clientY > top + height)
        return;
      box.style.setProperty("--px", ((clientX - left) / width - 0.5).toFixed(3));
      box.style.setProperty("--py", ((clientY - top) / height - 0.5).toFixed(3));
    };
    window.addEventListener("pointermove", follow);
    return () => window.removeEventListener("pointermove", follow);
  }, [scene]);
}
