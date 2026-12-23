import { Clock } from "lucide-react";
import { memo } from "react";
import { Link } from "react-router";

import type { CatalogueDish, Restaurant } from "../api/types";
import { DishArt } from "../art/DishArt";
import { AddToCart } from "../cart/AddToCart";
import { listed, rupees } from "../ui/format";
import { Rating, Spice, VegMark } from "../ui/marks";
import { DishLink } from "./DishLink";
import { tintOf } from "./tints";

/** "₹40 over the usual budget" is no reason to take it. */
export const isWarning = (why: string) => why.includes(" over ");

interface Props {
  dish: CatalogueDish;
  place: Restaurant;
  /** On the page of the restaurant its name would only repeat. */
  showPlace?: boolean;
}

/** Not drawn anew as long as its dish stays the same, since a page has many of them. */
export const DishCard = memo(({ dish, place, showPlace = true }: Props) => {
  const canOrder = place.is_open && !dish.blocked;
  // What is true of the whole restaurant would only repeat on its page.
  const why = dish.why.find((one) => showPlace || !/^(You order|Good for) /.test(one));
  return (
    <article
      aria-label={`${dish.name}, ${rupees(dish.price)}`} // a menu can have the same name twice
      className="group relative flex flex-row-reverse overflow-hidden rounded-3xl bg-white shadow-card sm:flex-col"
    >
      <div
        className={`relative w-32 shrink-0 overflow-hidden sm:h-40 sm:w-full ${tintOf(place.cuisine)} ${canOrder ? "" : "opacity-50 grayscale"}`}
      >
        <DishArt
          name={dish.name}
          className="absolute top-1/2 left-1/2 w-36 -translate-1/2 transition duration-500 group-hover:rotate-6 sm:w-44"
        />
        {canOrder && why && (
          <p
            className={`absolute inset-x-0 bottom-0 px-2 py-0.5 text-center text-xs leading-snug font-semibold ${isWarning(why) ? "bg-turmeric-300" : "bg-white/85 text-leaf-700"}`}
          >
            {why}
          </p>
        )}
      </div>

      <div className="flex min-w-0 flex-1 flex-col gap-1 p-4">
        <h3 className="flex items-start gap-2 text-lg leading-snug font-semibold">
          <VegMark type={dish.veg_type} className="mt-1 size-4" />
          <DishLink
            id={dish.dish_id}
            className="min-w-0 after:absolute after:inset-0 after:rounded-3xl"
          >
            {dish.name}
          </DishLink>
        </h3>
        {showPlace && (
          <Link
            to={`/restaurants/${place.restaurant_id}`}
            className="z-10 w-fit max-w-full truncate text-sm text-muted underline-offset-2 hover:text-leaf-700 hover:underline"
          >
            {place.name}
          </Link>
        )}
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted">
          <Rating value={dish.rating} />
          <span className="inline-flex items-center gap-1">
            <Clock className="size-3.5" aria-hidden />
            {dish.eta_minutes} min
          </span>
          <Spice level={dish.spice_level} />
        </div>
        <p className="text-sm text-muted">
          {dish.blocked ? (
            <span className="font-semibold text-chilli-600">Not for you: {dish.blocked}</span>
          ) : dish.allergens.length ? (
            `Contains ${listed(dish.allergens)}`
          ) : (
            "No listed allergens"
          )}
        </p>

        <div className="mt-auto flex items-center justify-between gap-2 pt-2">
          <span className="font-display text-xl font-bold">{rupees(dish.price)}</span>
          {canOrder && (
            <span className="z-10">
              <AddToCart dish={dish} />
            </span>
          )}
        </div>
      </div>
    </article>
  );
});

export const DishGrid = ({ children }: { children: React.ReactNode }) => (
  <div className="grid gap-4 sm:grid-cols-[repeat(auto-fill,minmax(15rem,1fr))]">{children}</div>
);

export const LoadingDishes = () => (
  <DishGrid>
    {Array.from({ length: 8 }, (_, i) => (
      <div key={i} className="loading h-40 sm:h-80" />
    ))}
  </DishGrid>
);
