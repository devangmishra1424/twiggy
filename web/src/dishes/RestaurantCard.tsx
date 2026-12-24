import { Bike, Clock } from "lucide-react";
import { Link } from "react-router";

import type { CatalogueDish, Restaurant } from "../api/types";
import { DishArt } from "../art/DishArt";
import { count, kindOf, rupees } from "../ui/format";
import { Rating } from "../ui/marks";
import { tintOf } from "./tints";

interface Props {
  place: Restaurant;
  /** Those that fit, the best one first. Empty for a closed place. */
  dishes: CatalogueDish[];
}

export function RestaurantCard({ place, dishes }: Props) {
  const drawn = [...new Map(dishes.map((d) => [kindOf(d.name), d.name])).values()];
  return (
    <Link
      to={`/restaurants/${place.restaurant_id}`}
      className="group flex overflow-hidden rounded-3xl bg-white shadow-card transition hover:shadow-lift"
    >
      <div
        className={`flex w-36 shrink-0 items-center justify-center sm:w-44 ${tintOf(place.cuisine)} ${place.is_open ? "" : "opacity-50 grayscale"}`}
      >
        {drawn.slice(0, 3).map((name, i) => (
          <DishArt
            key={name}
            name={name}
            className={`w-16 shrink-0 transition group-hover:rotate-6 sm:w-20 ${i ? "-ml-8 sm:-ml-10" : ""}`}
          />
        ))}
      </div>
      <div className="min-w-0 flex-1 p-4">
        <h3 className="text-lg font-semibold">{place.name}</h3>
        <Facts place={place} />
        <p
          className={`mt-2 text-sm font-semibold ${place.is_open ? "text-leaf-700" : "text-chilli-600"}`}
        >
          {place.is_open
            ? `${count(dishes.length, "dish", "dishes")} for you, from ${rupees(Math.min(...dishes.map((d) => d.price)))}`
            : "Closed now"}
        </p>
      </div>
    </Link>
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
