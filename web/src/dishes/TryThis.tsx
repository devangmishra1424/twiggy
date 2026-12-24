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
    <div className="mt-2 flex flex-wrap items-center gap-x-3 pl-5 text-sm text-muted">
      {outside ? (
        <p className="py-1 text-ink max-sm:w-full">
          <Icon className="mr-1.5 inline size-4.5 align-text-bottom text-leaf-600" aria-hidden />
          {outside.says}
          <a
            href="https://api.met.no/"
            target="_blank"
            rel="noreferrer"
            aria-label="Weather data from MET Norway"
            className="ml-2 text-xs text-muted underline underline-offset-2 hover:text-leaf-700"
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
          className="py-1 text-left font-semibold text-leaf-700 underline-offset-4 hover:underline"
        >
          {idea}
        </button>
      ))}
    </div>
  );
}
