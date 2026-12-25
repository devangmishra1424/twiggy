/** In the header: what the sky is like, and a way to see the app at another hour. */

import {
  Cloud,
  CloudFog,
  CloudLightning,
  CloudMoon,
  CloudRain,
  CloudSun,
  Moon,
  Sun,
  Sunrise,
  Sunset,
} from "lucide-react";
import { useId } from "react";
import { flushSync } from "react-dom";

import { isCalm } from "../ui/motion";
import { held, HELD, inWords, useSky, type HeldName, type Sky } from "./sky";

const SIGNS = {
  rain: CloudRain,
  storm: CloudLightning,
  fog: CloudFog,
  overcast: Cloud,
  moon: Moon,
  cloudyMoon: CloudMoon,
  sunrise: Sunrise,
  sunset: Sunset,
  sun: Sun,
  cloudySun: CloudSun,
};

function signOf({ phase, looks }: Sky): keyof typeof SIGNS {
  if (looks === "rain" || looks === "storm" || looks === "fog" || looks === "overcast")
    return looks;
  if (phase === "night") return looks === "clear" ? "moon" : "cloudyMoon";
  if (phase === "dawn") return "sunrise";
  if (phase === "golden" || phase === "dusk") return "sunset";
  return looks === "clear" ? "sun" : "cloudySun";
}

/** The new sky opens out in a circle from the button. */
function change(to: "" | HeldName, from: Element) {
  const apply = () => held.set(to);
  if (!document.startViewTransition || isCalm()) return apply();
  const { left, top, width, height } = from.getBoundingClientRect();
  const root = document.documentElement;
  root.style.setProperty("--reveal-x", `${left + width / 2}px`);
  root.style.setProperty("--reveal-y", `${top + height / 2}px`);
  root.dataset.reveal = "";
  const done = () => delete root.dataset.reveal;
  void document.startViewTransition(() => flushSync(apply)).finished.then(done, done);
}

export function SkyButton() {
  const sky = useSky();
  const choice = held.use();
  const menu = useId();
  const Sign = SIGNS[signOf(sky)];
  const degrees = sky.degrees === null ? "" : `, ${sky.degrees}°`;
  return (
    <>
      <button
        type="button"
        popoverTarget={menu}
        aria-label={`The sky: ${inWords(sky).toLowerCase()}${degrees}. See the app at another hour`}
        className="flex min-h-10 shrink-0 items-center gap-1.5 rounded-full px-2.5 text-sm font-semibold hover:bg-wash"
      >
        <Sign className="size-5 text-brand" aria-hidden />
        {sky.degrees !== null && <span className="max-xl:hidden">{sky.degrees}°</span>}
      </button>
      <div
        id={menu}
        popover="auto"
        role="dialog"
        aria-label="The sky"
        className="sky-menu w-72 rounded-3xl border border-line bg-surface p-4 text-ink shadow-lift"
      >
        <p className="font-display text-lg font-bold">
          {sky.city ? `The sky in ${sky.city}` : "The sky"}
        </p>
        <p className="mb-3 text-sm text-muted">
          {choice
            ? `Held at ${HELD[choice].name.toLowerCase()}, to see how the app looks then.`
            : `${inWords(sky)}${degrees}. The app follows it.`}
        </p>
        <fieldset className="grid grid-cols-2 gap-1.5">
          <legend className="sr-only">Show the app</legend>
          {[["", { name: "As it is outside" }] as const, ...Object.entries(HELD)].map(
            ([value, { name }]) => (
              <label
                key={value}
                className={`flex min-h-10 items-center justify-center rounded-full border px-2 text-center text-sm font-semibold transition has-focus-visible:outline-3 has-focus-visible:outline-turmeric-500 ${value === choice ? "border-leaf-700 bg-leaf-700 text-white" : "border-line hover:border-leaf-500"} ${value === "" ? "col-span-2" : ""}`}
              >
                <input
                  type="radio"
                  name={`${menu}-sky`}
                  className="sr-only"
                  checked={value === choice}
                  onChange={(event) =>
                    change(value as "" | HeldName, event.target.closest("[popover]")!)
                  }
                />
                {name}
              </label>
            ),
          )}
        </fieldset>
        {sky.degrees !== null && (
          <a
            href="https://api.met.no"
            target="_blank"
            rel="noreferrer"
            className="mt-3 block text-center text-xs text-muted underline underline-offset-2"
          >
            Weather: MET Norway
          </a>
        )}
      </div>
    </>
  );
}
