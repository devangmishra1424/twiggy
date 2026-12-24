/** Our own drawings of the dishes. The dataset has no photos, and a wrong photo would mislead.
 *
 * For the same reason a drawing never shows an allergen that the dish does not list: no cashews on
 * a dish without nuts, no cream on one without dairy.
 */

import { memo } from "react";

import { DISHES, mixedVeg } from "./dishes";
import { randomFrom } from "./random";

/** Decoration for people who see it. The name of the dish always stands beside it. */
export const DishArt = memo(({ name, className }: { name: string; className?: string }) => {
  const dish = name.toLowerCase();
  const [, draw] = DISHES.find(([pattern]) => pattern.test(dish)) ?? [null, mixedVeg];
  return (
    <svg viewBox="0 0 200 200" className={className} aria-hidden>
      {draw(randomFrom(dish))}
    </svg>
  );
});
