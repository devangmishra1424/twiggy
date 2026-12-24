import { memo } from "react";
import { Link } from "react-router";

import type { CatalogueDish, Restaurant } from "../api/types";
import { AddToCart } from "../cart/AddToCart";
import { DishFrame, ownReason } from "./DishFrame";
import { DishLink } from "./DishLink";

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
      cuisine={place.cuisine}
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
            to={`/restaurants/${place.restaurant_id}`}
            className="z-10 w-fit max-w-full truncate text-sm text-muted underline-offset-2 hover:text-leaf-700 hover:underline"
          >
            {place.name}
          </Link>
        )
      }
    >
      {canOrder && (
        <span className="z-10">
          <AddToCart dish={dish} />
        </span>
      )}
    </DishFrame>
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
