/** The dishes set aside, in a bar at the bottom, and side by side in a window. */

import { Scale, X } from "lucide-react";
import { useState } from "react";

import { useCatalogue } from "../api/queries";
import type { CatalogueDish, Restaurant } from "../api/types";
import { Photo } from "../art/Photo";
import { AddToCart } from "../cart/AddToCart";
import { DishLink } from "../dishes/DishLink";
import { Button } from "../ui/Button";
import { Dialog } from "../ui/Dialog";
import { listed, rupees } from "../ui/format";
import { HEAT, Rating, Spice, VegMark } from "../ui/marks";
import { compared, toggleCompared } from "./chosen";

interface Side {
  dish: CatalogueDish;
  place: Restaurant;
}

/** Only those that are still on the menus of this person's city. */
function useSides(): Side[] {
  const ids = compared.use();
  const { data: catalogue } = useCatalogue();
  if (!catalogue) return [];
  return ids.flatMap((id) => {
    const dish = catalogue.dishes.find((one) => one.dish_id === id);
    const place = dish && catalogue.restaurants.find((r) => r.restaurant_id === dish.restaurant_id);
    return dish && place ? [{ dish, place }] : [];
  });
}

export function CompareTray() {
  const sides = useSides();
  const [isOpen, setOpen] = useState(false);
  if (!sides.length) return null;
  return (
    <>
      <section
        aria-label="Compare"
        className="pointer-events-auto flex animate-rise items-center gap-2 rounded-full bg-ink py-2 pr-2 pl-3 text-white shadow-lift"
      >
        <ul className="flex shrink-0">
          {sides.map(({ dish }) => (
            <li key={dish.dish_id} className="-mr-3 last:mr-0">
              <button
                type="button"
                aria-label={`Leave ${dish.name} out of the comparison`}
                onClick={() => toggleCompared(dish.dish_id)}
                className="group relative block size-10 overflow-hidden rounded-full ring-2 ring-ink"
              >
                <Photo name={dish.name} className="size-10" />
                <span className="absolute inset-0 hidden items-center justify-center bg-ink/60 group-hover:flex group-focus-visible:flex">
                  <X className="size-4" aria-hidden />
                </span>
              </button>
            </li>
          ))}
        </ul>
        <p className="min-w-0 flex-1 truncate pl-1 text-sm">
          {sides.length < 2 ? "Choose one more" : `${sides.length} dishes`}
        </p>
        <button
          type="button"
          onClick={() => compared.set([])}
          className="rounded-full px-3 py-2 text-sm font-semibold text-leaf-200 hover:text-white"
        >
          Clear
        </button>
        <Button
          look="main"
          disabled={sides.length < 2}
          onClick={() => setOpen(true)}
          className="min-h-10 px-4"
        >
          <Scale className="size-4" aria-hidden />
          Compare
        </Button>
      </section>
      {isOpen && sides.length > 1 && <Comparison sides={sides} onClose={() => setOpen(false)} />}
    </>
  );
}

/** The one that does best gets a mark, but only if the others do worse. */
function best(sides: Side[], of: (dish: CatalogueDish) => number, most = false) {
  const values = sides.map(({ dish }) => of(dish));
  const top = most ? Math.max(...values) : Math.min(...values);
  return (dish: CatalogueDish) => of(dish) === top && values.some((value) => value !== top);
}

function Comparison({ sides, onClose }: { sides: Side[]; onClose: () => void }) {
  const cheapest = best(sides, (dish) => dish.price);
  const fastest = best(sides, (dish) => dish.eta_minutes);
  const topRated = best(sides, (dish) => dish.rating, true);
  return (
    <Dialog title="Side by side" onClose={onClose} wide>
      <ul
        className="grid gap-3"
        style={{ gridTemplateColumns: `repeat(${sides.length}, minmax(0, 1fr))` }}
      >
        {sides.map(({ dish, place }) => (
          <li key={dish.dish_id} className="flex flex-col gap-2 text-sm">
            <Photo name={dish.name} className="aspect-square w-full rounded-2xl" />
            <p className="leading-tight">
              <span className="flex items-start gap-1.5 font-semibold sm:text-base">
                <VegMark type={dish.veg_type} className="mt-0.5 size-4" />
                <DishLink id={dish.dish_id} className="underline-offset-2 hover:underline">
                  {dish.name}
                </DishLink>
              </span>
              <span className="text-muted">{place.name}</span>
            </p>
            <Fact isBest={cheapest(dish)} note="Cheapest">
              <strong className="font-display text-lg">{rupees(dish.price)}</strong>
            </Fact>
            <Fact isBest={fastest(dish)} note="Fastest">
              {dish.eta_minutes} min
            </Fact>
            <Fact isBest={topRated(dish)} note="Top rated">
              <Rating value={dish.rating} />
            </Fact>
            <Fact>
              <Spice level={dish.spice_level} />
              <span className="block text-muted">{HEAT[dish.spice_level]}</span>
            </Fact>
            <Fact>{dish.allergens.length ? `Has ${listed(dish.allergens)}` : "No allergens"}</Fact>
            <div className="mt-auto pt-1">
              {place.is_open && !dish.blocked ? (
                <AddToCart dish={dish} />
              ) : (
                <span className="font-semibold text-chilli-600">Not available</span>
              )}
            </div>
          </li>
        ))}
      </ul>
    </Dialog>
  );
}

const Fact = ({
  isBest = false,
  note = "",
  children,
}: {
  isBest?: boolean;
  note?: string;
  children: React.ReactNode;
}) => (
  <div className={`rounded-xl px-2.5 py-1.5 ${isBest ? "bg-leaf-100" : "bg-leaf-50"}`}>
    {children}
    {isBest && <span className="block text-xs font-bold text-leaf-700">{note}</span>}
  </div>
);
