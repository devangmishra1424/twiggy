/** "What's on your mind?": each kind of dish that this person can have now, with its photo. */

import type { CatalogueDish } from "../api/types";
import { Photo } from "../art/Photo";
import { Carousel } from "../ui/Carousel";
import { groupBy, kindOf } from "../ui/format";

const MOST = 18;

export function Moods({
  dishes,
  cuisineOf,
  choose,
}: {
  dishes: CatalogueDish[];
  cuisineOf: (dish: CatalogueDish) => string;
  choose: (kind: string) => void;
}) {
  const kinds = varied(dishes, cuisineOf);
  if (kinds.length < 2) return null;
  return (
    <section aria-labelledby="moods" className="mb-6">
      <h2 id="moods" className="mb-3 text-xl font-bold">
        What's on your mind?
      </h2>
      <div className="-mx-4 sm:-mx-7">
        <Carousel className="scroll-px-4 gap-3 px-4 py-1 sm:scroll-px-7 sm:gap-5 sm:px-7">
          {kinds.map((kind) => (
            <button
              key={kind}
              type="button"
              onClick={() => choose(kind)}
              className="group flex w-22 shrink-0 snap-start flex-col items-center gap-2 rounded-2xl text-sm leading-tight font-semibold sm:w-28"
            >
              <Photo
                name={kind}
                className="size-20 rounded-full shadow-card ring-4 ring-surface transition group-hover:scale-105 sm:size-26"
              />
              {kind}
            </button>
          ))}
        </Carousel>
      </div>
    </section>
  );
}

/** One cuisine after another, each with the dishes that most of its places serve. */
function varied(dishes: CatalogueDish[], cuisineOf: (dish: CatalogueDish) => string) {
  const byCuisine = groupBy(dishes, cuisineOf);
  const lists = [...byCuisine.values()].map((some) =>
    [...groupBy(some, (dish) => kindOf(dish.name))]
      .toSorted(([, a], [, b]) => b.length - a.length)
      .map(([kind]) => kind),
  );
  const kinds = new Set<string>();
  for (let i = 0; kinds.size < MOST && lists.some((list) => i < list.length); i++)
    for (const list of lists) if (list[i]) kinds.add(list[i]!);
  return [...kinds].slice(0, MOST);
}
