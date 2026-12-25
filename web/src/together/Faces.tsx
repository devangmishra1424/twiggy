import { Check } from "lucide-react";

import type { Person } from "../api/types";

const MOST = 3; // there is not much room on a phone

/** The first letter of a name, and a tick once someone has chosen everything they want. */
export const Face = ({ person }: { person: Person }) => (
  <span
    className={`relative flex size-9 shrink-0 items-center justify-center rounded-full font-display text-lg font-bold ${person.is_you ? "bg-leaf-700 text-white" : "bg-turmeric-300 text-on-accent"}`}
    aria-hidden
  >
    {[...person.name][0]!.toUpperCase()}
    {person.is_done && (
      <span className="absolute -right-0.5 -bottom-0.5 flex size-4 items-center justify-center rounded-full bg-leaf-600 text-white ring-2 ring-surface">
        <Check className="size-2.5" strokeWidth={4} />
      </span>
    )}
  </span>
);

export const Faces = ({ people }: { people: Person[] }) => (
  <span className="flex shrink-0 items-center -space-x-2" aria-hidden>
    {people.slice(0, MOST).map((person) => (
      <Face key={person.name} person={person} />
    ))}
    {people.length > MOST && (
      <span className="pl-3 text-sm font-semibold">+{people.length - MOST}</span>
    )}
  </span>
);
