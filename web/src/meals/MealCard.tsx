import { Clock, RefreshCw } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router";

import type { Diet, Meal, PlannedDish, SuggestedDish } from "../api/types";
import { DishArt } from "../art/DishArt";
import { Leaf } from "../art/Leaf";
import { useMealInCart } from "../cart/change";
import { DishLink } from "../dishes/DishLink";
import { Button } from "../ui/Button";
import { DIETS, rupees } from "../ui/format";
import { Rating, VegMark } from "../ui/marks";
import { say } from "../ui/notice";
import { useWide } from "../ui/useWide";

const FITS: Record<Diet, (dish: SuggestedDish) => boolean> = {
  nonveg: () => true,
  eggetarian: (dish) => dish.veg_type !== "nonveg",
  veg: (dish) => dish.veg_type === "veg",
  jain: (dish) => dish.veg_type === "veg" && dish.jain_friendly,
};

/** One planned meal. A dish that nobody likes can be swapped before it goes into the cart. */
export function MealCard({ meal, people }: { meal: Meal; people: number }) {
  const goTo = useNavigate();
  const isWide = useWide();
  const planned = { meal, dishes: meal.dishes, others: meal.others, news: "" };
  const [table, setTable] = useState(planned);
  if (table.meal !== meal) setTable(planned); // another plan, or the profile has changed
  const { dishes, others, news } = table;
  const fill = useMealInCart(meal.restaurant_name, () => {
    if (isWide) say(`Your cart has the meal from ${meal.restaurant_name}.`);
    else void goTo("/cart");
  });

  const total = dishes.reduce((sum, dish) => sum + dish.price * dish.quantity, 0);
  const minutes = Math.max(...dishes.map((dish) => dish.eta_minutes));
  const diets = new Set(dishes.map((dish) => dish.picked_for));
  const anotherFor = ({ picked_for }: PlannedDish) => others.find(FITS[picked_for]);

  function swap(old: PlannedDish) {
    const next = anotherFor(old)!;
    const { quantity, picked_for } = old;
    setTable({
      meal,
      dishes: dishes.map((dish) => (dish === old ? { ...next, quantity, picked_for } : dish)),
      others: [...others.filter((dish) => dish !== next), old], // so it comes round again
      news: `${next.name} instead of ${old.name}`,
    });
  }

  return (
    <article
      aria-label={`Meal from ${meal.restaurant_name}`}
      className="overflow-hidden rounded-3xl bg-white shadow-card sm:grid sm:grid-cols-[17rem_minmax(0,1fr)]"
    >
      <Table dishes={dishes} />
      <div className="p-5">
        <header className="flex items-start justify-between gap-4">
          <div className="min-w-0">
            {!news && meal.best_at.length > 0 && (
              <p className="mb-1.5 flex flex-wrap gap-1.5">
                {meal.best_at.map((advantage) => (
                  <span
                    key={advantage}
                    className="rounded-full bg-turmeric-100 px-2.5 text-sm font-semibold text-turmeric-800"
                  >
                    {advantage}
                  </span>
                ))}
              </p>
            )}
            <h3 className="text-xl font-bold">
              <Link
                to={`/restaurants/${meal.restaurant_id}`}
                className="underline-offset-2 hover:underline"
              >
                {meal.restaurant_name}
              </Link>
            </h3>
            <p className="mt-1 flex flex-wrap items-center gap-x-3 text-sm text-muted">
              {meal.cuisine}
              <Rating value={meal.rating} />
              <span className="inline-flex items-center gap-1">
                <Clock className="size-3.5" aria-hidden />
                {minutes} min
              </span>
            </p>
            {meal.why[0] && (
              <p className="mt-1 text-sm font-semibold text-leaf-700">{meal.why[0]}</p>
            )}
          </div>
          <p className="shrink-0 text-right leading-tight">
            <strong className="block font-display text-2xl tabular-nums">{rupees(total)}</strong>
            {people > 1 && (
              <span className="text-sm text-muted">{rupees(Math.ceil(total / people))} each</span>
            )}
          </p>
        </header>

        <ul className="my-4 space-y-1">
          {dishes.map((dish, place) => (
            // By its place, or the button would lose the focus when its dish is swapped.
            <li key={place} className="flex min-h-9 items-center gap-2.5">
              <VegMark type={dish.veg_type} className="size-3.5" />
              <p className="min-w-0 flex-1 leading-snug">
                {dish.quantity} x{" "}
                <DishLink id={dish.dish_id} className="underline-offset-2 hover:underline">
                  {dish.name}
                </DishLink>
                {diets.size > 1 && dish.picked_for !== "nonveg" && (
                  <span className="block w-fit rounded-md bg-leaf-100 px-1.5 text-sm text-leaf-700">
                    {DIETS[dish.picked_for].name}
                  </span>
                )}
              </p>
              <span className="tabular-nums">{rupees(dish.price * dish.quantity)}</span>
              {others.length > 0 && !anotherFor(dish) && <span className="-mr-1.5 w-9" />}
              {anotherFor(dish) && (
                <button
                  type="button"
                  title="Swap for another dish"
                  aria-label={`Swap ${dish.name} for another dish`}
                  onClick={() => swap(dish)}
                  className="-mr-1.5 flex size-9 items-center justify-center rounded-full text-leaf-700 transition hover:bg-leaf-100 active:rotate-90"
                >
                  <RefreshCw className="size-4" aria-hidden />
                </button>
              )}
            </li>
          ))}
        </ul>
        <p role="status" className="sr-only">
          {news}
        </p>
        <Button
          look="main"
          busy={fill.isPending}
          className="w-full sm:w-auto"
          onClick={() => fill.mutate({ portions: dishes, start_new_cart: false })}
        >
          Put it in the cart
        </Button>
      </div>
    </article>
  );
}

/** The meal as it would stand in front of you, on a banana leaf. */
const Table = ({ dishes }: { dishes: PlannedDish[] }) => (
  <div className="relative flex min-h-44 items-center justify-center overflow-hidden bg-leaf-900 p-4">
    <Leaf className="absolute w-[34rem] max-w-none -rotate-12 sm:w-[30rem]" />
    <ul aria-hidden className="relative flex max-w-64 flex-wrap items-center justify-center gap-1">
      {dishes.map(({ dish_id, name, quantity }) => (
        <li key={dish_id} className="relative animate-rise">
          <DishArt name={name} className={dishes.length > 4 ? "w-18" : "w-24 sm:w-26"} />
          {quantity > 1 && (
            <span className="absolute right-0 bottom-0 flex size-7 items-center justify-center rounded-full bg-turmeric-400 font-display text-sm font-bold text-ink">
              {quantity}
            </span>
          )}
        </li>
      ))}
    </ul>
  </div>
);
