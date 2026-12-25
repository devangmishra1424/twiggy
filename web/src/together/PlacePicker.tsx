import { Star } from "lucide-react";

import type { PossiblePlace } from "../api/types";
import { DishArt } from "../art/DishArt";
import { count } from "../ui/format";

interface Props {
  places: PossiblePlace[];
  onLook: (restaurantId: string) => void;
}

/** Where the order could come from, while nobody has picked. A tap shows the menu. */
export function PlacePicker({ places, onLook }: Props) {
  return (
    <section aria-label="Restaurants">
      <h2 className="mb-3 text-2xl font-bold">Where shall we eat?</h2>
      <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {places.map((place) => (
          <li key={place.restaurant_id}>
            <button
              type="button"
              onClick={() => onLook(place.restaurant_id)}
              className="flex h-full w-full items-center gap-4 rounded-3xl bg-surface p-3 pr-4 text-left shadow-card transition hover:shadow-lift active:scale-[0.99]"
            >
              <span className="flex shrink-0 -space-x-7" aria-hidden>
                {place.best.map((dish, i) => (
                  <DishArt
                    key={`${dish} ${i}`}
                    name={dish}
                    className="size-14 ring-2 ring-surface"
                  />
                ))}
              </span>
              <span className="min-w-0 flex-1 leading-snug">
                <strong className="block font-display text-lg leading-tight">{place.name}</strong>
                <span className="block text-sm text-muted">{place.cuisine}</span>
                <span className="mt-1 flex flex-wrap items-center gap-x-3 text-sm">
                  <span className="flex items-center gap-1">
                    <Star className="size-3.5 fill-turmeric-400 text-turmeric-500" aria-hidden />
                    <span className="sr-only">Rated</span> {place.rating.toFixed(1)}
                  </span>
                  <span title="Price level">{"₹".repeat(place.price_band)}</span>
                  <span className="text-muted">
                    {count(place.dishes, "dish", "dishes")} for you
                  </span>
                </span>
              </span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
