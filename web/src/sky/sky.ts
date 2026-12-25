/** The sky outside the user's window: where the sun stands in their city right now, and the weather
 * there. The whole app takes its colours from it. Anyone can hold it at another hour, to look. */

import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { call } from "../api/client";
import { useMe } from "../api/queries";
import { token } from "../api/session";
import type { SkyReport } from "../api/types";
import { kept, recall, remember } from "../store";

export type Phase = "night" | "dawn" | "day" | "golden" | "dusk";
export type Looks = NonNullable<SkyReport["looks"]>;

export interface Sky {
  phase: Phase;
  looks: Looks;
  feels: SkyReport["feels"];
  /** How far the sun has come on its way, from 0 to 1. At night, how far the moon has. */
  across: number;
  city: string | null;
  degrees: number | null;
  /** Held at an hour of the user's choice, and not what is outside now. */
  isHeld: boolean;
}

interface Held {
  name: string;
  phase: Phase;
  looks: Looks;
  feels: SkyReport["feels"];
  across: number;
}

/** What the sky can be held at, to see how the app looks then. */
export const HELD = {
  dawn: { name: "Sunrise", phase: "dawn", looks: "clear", feels: null, across: 0.05 },
  day: { name: "Midday", phase: "day", looks: "cloudy", feels: null, across: 0.45 },
  golden: { name: "Golden hour", phase: "golden", looks: "clear", feels: null, across: 0.93 },
  dusk: { name: "Dusk", phase: "dusk", looks: "clear", feels: null, across: 1 },
  night: { name: "Night", phase: "night", looks: "clear", feels: null, across: 0.4 },
  fog: { name: "Foggy morning", phase: "dawn", looks: "fog", feels: null, across: 0.1 },
  rain: { name: "Rainy day", phase: "day", looks: "rain", feels: "rain", across: 0.6 },
  storm: { name: "Thunderstorm", phase: "night", looks: "storm", feels: "rain", across: 0.3 },
} satisfies Record<string, Held>;

export type HeldName = keyof typeof HELD;

/** Empty while the sky follows what is outside. */
export const held = kept<"" | HeldName>("twiggy-sky", "");

const MINUTE = 60_000;
const DAY = 24 * 60 * MINUTE;
const INDIA = 330 * MINUTE; // ahead of UTC, the whole year

const midnight = (moment: number) => Math.floor((moment + INDIA) / DAY) * DAY - INDIA;
/** The same time of day, today: a report from yesterday is still good to a minute or so. */
const today = (moment: string, now: number) => {
  const then = Date.parse(moment);
  return midnight(now) + (then - midnight(then));
};

/** Until the server has told them, the sun rises at half past six and sets at a quarter past six,
 * which is never far off in India. */
const usualSun = (now: number) => [midnight(now) + 390 * MINUTE, midnight(now) + 1095 * MINUTE];

export function momentOf(sunrise: number, sunset: number, now: number) {
  const phase: Phase =
    now < sunrise - 40 * MINUTE || now >= sunset + 40 * MINUTE
      ? "night"
      : now < sunrise + 45 * MINUTE
        ? "dawn"
        : now < sunset - 75 * MINUTE
          ? "day"
          : now < sunset + 5 * MINUTE
            ? "golden"
            : "dusk";
  // By night the moon goes from this sunset to the next sunrise, or from the last one to this.
  const [from, to] =
    phase !== "night"
      ? [sunrise, sunset]
      : now >= sunset
        ? [sunset, sunrise + DAY]
        : [sunset - DAY, sunrise];
  return { phase, across: Math.min(1, Math.max(0, (now - from) / (to - from))) };
}

/** Where the moon is in its month: 0 is a new moon, 0.5 a full one. */
export function moonAge(now = Date.now()) {
  const aNewMoon = Date.UTC(2000, 0, 6, 18, 14);
  const month = 29.530588853 * DAY;
  return ((((now - aNewMoon) / month) % 1) + 1) % 1;
}

const SAVED = "twiggy-sky-report";

function savedReport(city: string | undefined): SkyReport | undefined {
  try {
    const report = JSON.parse(recall(SAVED) ?? "null") as SkyReport | null;
    return report && (!city || report.city === city) ? report : undefined;
  } catch {
    return undefined;
  }
}

function useNow() {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), MINUTE);
    return () => clearInterval(timer);
  }, []);
  return now;
}

export function useSky(): Sky {
  token.use(); // whose city it is changes with the login
  const { data: me } = useMe();
  const city = me?.city;
  const { data: report } = useQuery({
    queryKey: ["sky", city ?? ""],
    queryFn: async () => {
      const where = city ? `?city=${encodeURIComponent(city)}` : "";
      const fresh = await call<SkyReport>("GET", `/api/sky${where}`);
      remember(SAVED, JSON.stringify(fresh));
      return fresh;
    },
    // What was seen last time is shown at once, so the page doesn't turn dark a second later.
    placeholderData: () => savedReport(city),
    staleTime: 10 * MINUTE,
    refetchInterval: 10 * MINUTE,
    retry: false,
  });
  const now = useNow();
  const choice = held.use();
  if (choice) {
    const { phase, looks, feels, across } = HELD[choice];
    const degrees = report?.degrees ?? null;
    return { phase, looks, feels, across, degrees, city: report?.city ?? null, isHeld: true };
  }
  const [sunrise, sunset] = report
    ? [today(report.sunrise, now), today(report.sunset, now)]
    : usualSun(now);
  return {
    ...momentOf(sunrise!, sunset!, now),
    looks: report?.looks ?? "clear",
    feels: report?.feels ?? null,
    city: report?.city ?? null,
    degrees: report?.degrees ?? null,
    isHeld: false,
  };
}

const WEATHER_WORDS: Record<Looks, string> = {
  clear: "clear",
  cloudy: "partly cloudy",
  overcast: "cloudy",
  fog: "foggy",
  rain: "rainy",
  storm: "stormy",
};
const PHASE_WORDS: Record<Phase, string> = {
  dawn: "morning",
  day: "day",
  golden: "evening",
  dusk: "dusk",
  night: "night",
};

/** "Clear night" or "Rainy day" */
export function inWords({ phase, looks }: Sky) {
  const words = `${WEATHER_WORDS[looks]} ${PHASE_WORDS[phase]}`;
  return words[0]!.toUpperCase() + words.slice(1);
}
