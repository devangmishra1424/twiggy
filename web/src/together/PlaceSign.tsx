import { Store } from "lucide-react";

import { DishArt } from "../art/DishArt";

// Dishes from three kinds of kitchen stand for "anywhere".
const ANYTHING = ["Masala Dosa", "Veg Hakka Noodles", "Gulab Jamun"];

interface Props {
  name: string | null;
  cuisine?: string | null;
  className?: string;
}

/** Where the food comes from. It fills in once somebody has picked. */
export function PlaceSign({ name, cuisine, className = "" }: Props) {
  return (
    <div
      key={name ?? ""}
      className={`flex w-fit max-w-full animate-rise items-center gap-3 rounded-2xl border py-2 pr-4 pl-2 text-ink ${name ? "border-line bg-surface" : "border-dashed border-leaf-500 bg-surface"} ${className}`}
    >
      {name ? (
        <span className="flex size-11 shrink-0 items-center justify-center rounded-full bg-leaf-600 text-white">
          <Store className="size-5" aria-hidden />
        </span>
      ) : (
        <span className="flex shrink-0 -space-x-4" aria-hidden>
          {ANYTHING.map((dish) => (
            <DishArt key={dish} name={dish} className="size-11 ring-2 ring-surface" />
          ))}
        </span>
      )}
      <p className="min-w-0 leading-tight wrap-anywhere">
        <strong className="block font-semibold">{name ?? "Any restaurant"}</strong>
        <span className="text-sm text-muted">
          {name ? (cuisine ?? "The whole order comes from here") : "The first dish picks it"}
        </span>
      </p>
    </div>
  );
}
