import { useSearchParams } from "react-router";

import type { CatalogueDish } from "../api/types";
import { DishArt } from "../art/DishArt";
import { tintOf } from "./tints";
import { readFilters, withFilters } from "./filters";

/** Each with a picture of something that this person can have. */
export function Cuisines({
  dishes,
  cuisineOf,
}: {
  dishes: CatalogueDish[];
  cuisineOf: (dish: CatalogueDish) => string;
}) {
  const [address, setAddress] = useSearchParams();
  const chosen = readFilters(address).cuisines;
  const first = new Map<string, CatalogueDish>();
  for (const dish of dishes) if (!first.has(cuisineOf(dish))) first.set(cuisineOf(dish), dish);

  return (
    <div
      role="group"
      aria-label="Cuisines"
      className="scroll-row -mx-4 mb-4 flex gap-3 px-4 py-1 sm:-mx-7 sm:gap-5 sm:px-7"
    >
      {[...first].map(([cuisine, dish]) => {
        const isOn = chosen.includes(cuisine);
        const next = isOn ? chosen.filter((other) => other !== cuisine) : [...chosen, cuisine];
        return (
          <button
            key={cuisine}
            type="button"
            aria-pressed={isOn}
            onClick={() => setAddress(withFilters(address, { cuisines: next }), { replace: true })}
            className="group flex w-22 shrink-0 flex-col items-center gap-1.5 rounded-2xl text-sm font-semibold sm:w-26"
          >
            <span
              className={`flex size-20 items-center justify-center rounded-full ring-3 ring-offset-3 ring-offset-leaf-50 transition sm:size-24 ${tintOf(cuisine)} ${isOn ? "ring-leaf-700" : "ring-transparent group-hover:ring-leaf-300"}`}
            >
              <DishArt name={dish.name} className="w-11/12 transition group-hover:rotate-12" />
            </span>
            {cuisine}
          </button>
        );
      })}
    </div>
  );
}
