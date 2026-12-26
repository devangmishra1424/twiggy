import { ChevronDown, Scale } from "lucide-react";
import { memo, useId, useState } from "react";
import { Link } from "react-router";

import type { CatalogueDish, Restaurant } from "../api/types";
import { AddToCart } from "../cart/AddToCart";
import { compared, toggleCompared } from "../compare/chosen";
import { DishFrame, ownReason } from "./DishFrame";
import { DishLink } from "./DishLink";
import { Why } from "./Why";

interface Props {
  dish: CatalogueDish;
  place: Restaurant;
  /** On the page of the restaurant its name would only repeat. */
  showPlace?: boolean;
}

/** Not drawn anew as long as its dish stays the same, since a page has many of them. */
export const DishCard = memo(({ dish, place, showPlace = true }: Props) => {
  const canOrder = place.is_open && !dish.blocked;
  return (
    <DishFrame
      dish={dish}
      problem={dish.blocked && `Not for you: ${dish.blocked}`}
      isGrey={!canOrder}
      why={showPlace ? dish.why[0] : ownReason(dish)}
      name={
        <DishLink
          id={dish.dish_id}
          className="min-w-0 after:absolute after:inset-0 after:rounded-3xl"
        >
          {dish.name}
        </DishLink>
      }
      place={
        showPlace && (
          <Link
            viewTransition
            to={`/restaurants/${place.restaurant_id}`}
            className="z-10 w-fit max-w-full truncate text-sm text-muted underline-offset-2 hover:text-brand hover:underline"
          >
            {place.name}
          </Link>
        )
      }
      more={canOrder && <More dish={dish} place={place} />}
    >
      {canOrder && <AddToCart dish={dish} />}
    </DishFrame>
  );
});

/** Why it, and whether to set it beside others. */
function More({ dish, place }: { dish: CatalogueDish; place: Restaurant }) {
  const [isOpen, setOpen] = useState(false);
  const isCompared = compared.useOne((ids) => ids.includes(dish.dish_id));
  const why = useId();
  const button =
    "inline-flex min-h-9 items-center gap-1.5 rounded-full px-3 text-sm font-semibold transition";
  return (
    <div className="relative z-10 flex flex-col gap-2 border-t border-line pt-2">
      <div className="-ml-1 flex flex-wrap items-center justify-between gap-1">
        <button
          type="button"
          aria-expanded={isOpen}
          aria-controls={why}
          onClick={() => setOpen(!isOpen)}
          className={`${button} text-brand hover:bg-tint`}
        >
          Why this?
          <ChevronDown className={`size-4 transition ${isOpen ? "rotate-180" : ""}`} aria-hidden />
        </button>
        <button
          type="button"
          aria-pressed={isCompared}
          onClick={() => toggleCompared(dish.dish_id)}
          className={`${button} ${isCompared ? "bg-onyx text-white" : "text-muted hover:bg-tint"}`}
        >
          <Scale className="size-4" aria-hidden />
          Compare
        </button>
      </div>
      <div id={why} hidden={!isOpen}>
        {isOpen && <Why dish={dish} place={place} />}
      </div>
    </div>
  );
}

export const DishGrid = ({ children }: { children: React.ReactNode }) => (
  <div className="grid items-start gap-4 sm:grid-cols-[repeat(auto-fill,minmax(15.5rem,1fr))] sm:gap-5">
    {children}
  </div>
);

export const LoadingDishes = () => (
  <DishGrid>
    {Array.from({ length: 8 }, (_, i) => (
      <div key={i} className="loading h-44 sm:h-96" />
    ))}
  </DishGrid>
);
