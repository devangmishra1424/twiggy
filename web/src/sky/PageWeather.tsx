/** The weather outside, over the whole page: a wash of the sky's colour, clouds, fog, stars and
 * birds behind what is on it, rain and lightning in front. All of it is decoration, hidden from
 * those who hear the page, and nothing of it takes a tap. */

import { useEffect, useMemo, useRef } from "react";

import cloudRain from "../assets/3d/cloud-rain.webp";
import cloud from "../assets/3d/cloud.webp";
import { useCalm } from "../ui/useCalm";
import { useSky } from "./sky";
import { useTheme } from "./theme";
import {
  birds,
  fallingStar,
  lightning,
  motes,
  play,
  rain,
  stars,
  together,
  type Scene,
} from "./weather";

export function PageWeather() {
  const { phase, looks, feels } = useSky();
  const isDark = useTheme() === "dark";
  const isCalm = useCalm();
  const isWet = looks === "rain" || looks === "storm";
  const isGrey = isWet || looks === "overcast" || looks === "fog";
  const hasStars = !isGrey && (phase === "night" || phase === "dusk");

  const behind = useMemo(() => (hasStars ? stars(isDark) : null), [hasStars, isDark]);

  const front = useMemo(() => {
    if (isCalm) return null;
    const scenes: Scene[] = [];
    if (hasStars) scenes.push(fallingStar(isDark));
    if (!isGrey && phase === "golden") scenes.push(motes(isDark));
    if (!isGrey && (phase === "dawn" || phase === "golden")) scenes.push(birds(isDark));
    if (isWet) scenes.push(rain(looks === "storm", isDark));
    if (looks === "storm") scenes.push(lightning());
    return scenes.length ? together(...scenes) : null;
  }, [phase, looks, isGrey, isWet, hasStars, isDark, isCalm]);

  const clouds = looks === "cloudy" ? 3 : looks === "overcast" || isWet ? 5 : 0;
  const isLead = isGrey || isDark; // the dark cloud of the two
  return (
    <>
      <div
        aria-hidden
        data-weather="behind"
        className="pointer-events-none fixed inset-0 -z-10 overflow-hidden"
      >
        <div className="page-wash" />
        {PLACES.slice(0, clouds).map((style) => (
          <img
            key={style.top}
            src={isLead ? cloudRain : cloud}
            alt=""
            className={`page-cloud ${isLead ? "page-cloud-lead" : ""}`}
            style={style}
          />
        ))}
        {looks === "fog" &&
          PLACES.slice(0, 4).map((style) => (
            <div key={style.top} className="page-fog" style={style} />
          ))}
        {feels === "heat" && <div className="page-heat" />}
        {behind && <Canvas scene={behind} isStill={isCalm} />}
      </div>
      <div aria-hidden data-weather="front" className="pointer-events-none fixed inset-0 z-40">
        {looks === "fog" && <div className="page-veil" />}
        {front && <Canvas scene={front} isStill={false} />}
      </div>
    </>
  );
}

/** Where each cloud or bank of fog starts, and how far into its round it already is. */
const PLACES = [
  { left: "-6%", top: "7%", animationDelay: "-11s" },
  { left: "58%", top: "20%", animationDelay: "-47s" },
  { left: "22%", top: "52%", animationDelay: "-29s" },
  { left: "70%", top: "71%", animationDelay: "-5s" },
  { left: "-12%", top: "83%", animationDelay: "-61s" },
];

function Canvas({ scene, isStill }: { scene: Scene; isStill: boolean }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => play(canvas.current!, scene, isStill), [scene, isStill]);
  return <canvas ref={canvas} className="absolute inset-0 size-full" />;
}
