import type { ReactNode } from "react";

import type { CatalogueDish } from "../api/types";
import { Button } from "../ui/Button";
import { count } from "../ui/format";
import { Empty } from "../ui/States";
import { DishGrid } from "./DishCard";
import { FilterBar } from "./FilterBar";
import { filterDishes, readFilters, readSort, useAddress, withoutFilters } from "./filters";

interface Props {
  dishes: CatalogueDish[];
  cuisine: string;
  budget?: number | null;
  /** What to say if every single dish is out. */
  nothing: string;
  renderCard: (dish: CatalogueDish) => ReactNode;
}

/** The menu of one restaurant: what fits, with filters, and folded away what doesn't. */
export function Menu({ dishes, cuisine, budget, nothing, renderCard }: Props) {
  const [address, changeAddress] = useAddress();
  const mine = dishes.filter((dish) => !dish.blocked);
  const blocked = dishes.filter((dish) => dish.blocked);
  const shown = filterDishes(mine, readFilters(address), readSort(address), () => cuisine);

  return (
    <>
      {mine.length > 0 && <FilterBar dishes={mine} left={shown.length} budget={budget} />}
      <h2 className="mt-6 mb-3 text-2xl font-bold">
        {count(shown.length, "dish", "dishes")} for you
      </h2>
      {mine.length === 0 && <Empty title="Nothing here for you" text={nothing} />}
      {mine.length > 0 && shown.length === 0 && (
        <Empty title="No dish fits all these filters">
          <Button look="main" onClick={() => changeAddress(withoutFilters)}>
            Clear the filters
          </Button>
        </Empty>
      )}
      <DishGrid>{shown.map(renderCard)}</DishGrid>

      {blocked.length > 0 && (
        <details className="mt-8" open={mine.length === 0}>
          <summary className="mb-3 text-lg font-semibold">
            {count(blocked.length, "dish", "dishes")} not for you
          </summary>
          <DishGrid>{blocked.map(renderCard)}</DishGrid>
        </details>
      )}
    </>
  );
}
