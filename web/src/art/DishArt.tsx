/** A picture of a dish: a photo of one of its kind, or else our own drawing.
 *
 * Neither ever shows an allergen that the dish does not list: no cashews on a dish without nuts,
 * no cream on one without dairy.
 */

import { memo } from "react";

import { DISHES, mixedVeg } from "./dishes";
import { photoOf } from "./photos";
import { randomFrom } from "./random";

/** Round, like a plate seen from above. The name of the dish always stands beside it. */
export const DishArt = memo(({ name, className = "" }: { name: string; className?: string }) => {
  const photo = photoOf(name);
  if (photo) {
    return (
      <img
        src={photo}
        alt=""
        loading="lazy"
        decoding="async"
        className={`aspect-square rounded-full object-cover ${className}`}
      />
    );
  }
  const dish = name.toLowerCase();
  const [, draw] = DISHES.find(([pattern]) => pattern.test(dish)) ?? [null, mixedVeg];
  return (
    // As round as a photo, so that a ring around it is round, too.
    <svg viewBox="0 0 200 200" className={`aspect-square rounded-full ${className}`} aria-hidden>
      {draw(randomFrom(dish))}
    </svg>
  );
});
