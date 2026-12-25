import { Bike, ChevronRight, Clock } from "lucide-react";
import { Link, useNavigate } from "react-router";

import type { CatalogueDish, Restaurant } from "../api/types";
import { Photo } from "../art/Photo";
import { ask } from "../genie/chat";
import { Lamp } from "../genie/Lamp";
import { count, kindOf, rupees } from "../ui/format";
import { Rating } from "../ui/marks";
import { useWide } from "../ui/useWide";

interface Props {
  place: Restaurant;
  /** Those that fit, the best one first. Empty for a closed place. */
  dishes: CatalogueDish[];
}

/** Photos of what it serves, and a way to ask Genie about it. */
export function RestaurantCard({ place, dishes }: Props) {
  const goTo = useNavigate();
  const isWide = useWide();
  return (
    <div className="relative">
      <Link
        viewTransition
        to={`/restaurants/${place.restaurant_id}`}
        className="group flex h-full flex-col overflow-hidden rounded-3xl bg-surface shadow-card transition hover:shadow-lift"
      >
        <Cover place={place} dishes={dishes} />
        <div className="flex flex-1 flex-col p-4">
          <h3 className="text-xl font-bold">{place.name}</h3>
          <Facts place={place} />
          <p
            className={`mt-3 flex items-center gap-1 border-t border-line pt-3 text-sm font-semibold ${place.is_open ? "text-brand" : "text-danger"}`}
          >
            {place.is_open ? (
              <>
                {count(dishes.length, "dish", "dishes")} for you, from{" "}
                {rupees(Math.min(...dishes.map((d) => d.price)))}
                <ChevronRight className="size-4" aria-hidden />
              </>
            ) : (
              "Closed now"
            )}
          </p>
        </div>
      </Link>
      {place.is_open && (
        <button
          type="button"
          aria-label={`Ask Genie about ${place.name}`}
          onClick={() => {
            void ask(`What's good at ${place.name}?`);
            if (!isWide) void goTo("/genie");
          }}
          className="absolute right-3 bottom-2.5 inline-flex min-h-10 items-center gap-2 rounded-full bg-leaf-950 py-1 pr-4 pl-1.5 text-sm font-semibold text-white transition hover:bg-leaf-800 active:scale-95"
        >
          <Lamp className="size-7" />
          Ask Genie
        </button>
      )}
    </div>
  );
}

/** Up to three of the dishes, side by side. */
export function Cover({ place, dishes }: Props) {
  const kinds = [...new Map(dishes.map((d) => [kindOf(d.name), d.name])).values()].slice(0, 3);
  return (
    <div
      className={`flex h-36 gap-0.5 overflow-hidden bg-tint ${place.is_open ? "" : "opacity-50 grayscale"}`}
    >
      {kinds.map((name) => (
        <Photo
          key={name}
          name={name}
          className="h-full min-w-0 flex-1 transition duration-500 group-hover:brightness-105"
        />
      ))}
    </div>
  );
}

/** What someone wants to know about a restaurant before they look at its menu. */
export const Facts = ({ place }: { place: Restaurant }) => (
  <>
    <p className="text-sm text-muted">
      {place.cuisine}, <span title="Price level">{"₹".repeat(place.price_band)}</span>
    </p>
    <p className="mt-1 flex flex-wrap items-center gap-x-3 text-sm text-muted">
      <Rating value={place.rating} />
      <span className="inline-flex items-center gap-1">
        <Clock className="size-3.5" aria-hidden />
        from {place.eta_minutes} min
      </span>
      <span className="inline-flex items-center gap-1">
        <Bike className="size-3.5" aria-hidden />
        {place.distance_km} km
      </span>
    </p>
  </>
);
