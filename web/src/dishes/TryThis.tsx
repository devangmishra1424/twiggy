/** Searches that suit the weather, the hour and this person. */

import { CloudRain, Sun, Thermometer, ThermometerSnowflake } from "lucide-react";

import { useIdeas } from "../api/queries";

const ICONS = { rain: CloudRain, heat: Sun, cold: ThermometerSnowflake };

export function TryThis({ search }: { search: (words: string) => void }) {
  const { data: ideas } = useIdeas();
  if (!ideas) return null;
  const outside = ideas.weather;
  const Icon = outside?.kind ? ICONS[outside.kind] : Thermometer;
  return (
    <div className="mt-3 flex flex-wrap items-center gap-2 text-sm text-white/80">
      {outside ? (
        <p className="py-1 text-white max-sm:w-full sm:mr-1">
          <Icon
            className="mr-1.5 inline size-4.5 align-text-bottom text-turmeric-400"
            aria-hidden
          />
          {outside.says}
          <a
            href="https://api.met.no/"
            target="_blank"
            rel="noreferrer"
            aria-label="Weather data from MET Norway"
            className="ml-2 text-xs text-white/70 underline underline-offset-2 hover:text-white"
          >
            MET Norway
          </a>
        </p>
      ) : (
        "Try"
      )}
      {ideas.searches.map((idea) => (
        <button
          key={idea}
          type="button"
          onClick={() => search(idea)}
          className="rounded-full bg-white/10 px-3 py-1.5 text-left font-semibold text-white ring-1 ring-white/15 transition hover:bg-white/20"
        >
          {idea}
        </button>
      ))}
    </div>
  );
}
