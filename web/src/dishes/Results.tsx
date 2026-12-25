import { ChevronDown } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { useMe } from "../api/queries";
import type { CatalogueDish, DishMatches, Restaurant } from "../api/types";
import { Button } from "../ui/Button";
import { count, groupBy, kindOf } from "../ui/format";
import { Empty } from "../ui/States";
import { Toggle } from "../ui/Toggle";
import { DishCard, DishGrid } from "./DishCard";
import { FilterBar } from "./FilterBar";
import {
  filterDishes,
  howMany,
  readFilters,
  readSort,
  useAddress,
  withoutFilters,
  withWord,
} from "./filters";
import { Moods } from "./Moods";
import { RestaurantCard } from "./RestaurantCard";

const PAGE = 24;

interface ResultsProps {
  dishes: CatalogueDish[];
  restaurants: Restaurant[];
  /** Only while there are search words. */
  matches?: DishMatches;
}

export function Results({ dishes, restaurants, matches }: ResultsProps) {
  const { data: me } = useMe();
  const [address, changeAddress] = useAddress();
  const filters = readFilters(address);
  const sort = readSort(address);
  const showsPlaces = address.get("show") === "restaurants";

  const placeOf = new Map(restaurants.map((place) => [place.restaurant_id, place]));
  const place = (dish: CatalogueDish) => placeOf.get(dish.restaurant_id)!;
  const byId = new Map(dishes.map((dish) => [dish.dish_id, dish]));
  const inOrder = (ids: string[]) => ids.flatMap((id) => byId.get(id) ?? []);

  const open = dishes.filter((dish) => place(dish).is_open);
  const mine = open.filter((dish) => !dish.blocked);
  const found = matches ? inOrder(matches.dish_ids) : mine;
  const shown = filterDishes(found, filters, sort, (dish) => place(dish).cuisine);
  const nothingFound = matches && found.length === 0;

  return (
    <>
      <h2 className="sr-only">Food for you</h2>
      {!matches && (
        <Moods
          dishes={mine}
          cuisineOf={(dish) => place(dish).cuisine}
          choose={(kind) => changeAddress((now) => withWord(now, "q", kind))}
        />
      )}
      {matches && <Understood matches={matches} />}
      {nothingFound ? (
        matches.closest.length > 0 && (
          <DishGrid>
            {inOrder(matches.closest).map((dish) => (
              <DishCard key={dish.dish_id} dish={dish} place={place(dish)} />
            ))}
          </DishGrid>
        )
      ) : (
        <FilterBar
          dishes={found}
          left={shown.length}
          budget={me?.budget}
          cuisines={[...new Set(found.map((dish) => place(dish).cuisine))]}
        >
          <Toggle
            on={showsPlaces}
            onChange={(isOn) =>
              changeAddress((now) => withWord(now, "show", isOn ? "restaurants" : ""))
            }
          >
            By restaurant
          </Toggle>
        </FilterBar>
      )}

      {!nothingFound && (
        <p role="status" className="mt-4 mb-3 text-sm text-muted">
          {count(shown.length, "dish", "dishes")} that you can have
          {showsPlaces && `, in ${count(new Set(shown.map(place)).size, "restaurant")}`}
        </p>
      )}
      {!nothingFound && shown.length === 0 && (
        <Empty title="No dish fits all these filters" text="Take one of them out, or all at once.">
          <Button look="main" onClick={() => changeAddress(withoutFilters)}>
            Clear the filters
          </Button>
        </Empty>
      )}
      {showsPlaces ? (
        <Places
          dishes={shown}
          place={place}
          closed={howMany(filters) || matches ? [] : restaurants.filter((r) => !r.is_open)}
        />
      ) : (
        <Dishes key={withWord(address, "dish", "").toString()} dishes={shown} place={place} />
      )}
      {!matches && <Hidden dishes={open} />}
    </>
  );
}

/** How the server read the words, and what it left out. */
function Understood({ matches }: { matches: DishMatches }) {
  const { understood_as, note, blocked_matches, dish_ids, closest } = matches;
  return (
    <div className="mb-4 rounded-2xl bg-leaf-100 px-5 py-3">
      {understood_as && (
        <p>
          <span className="text-muted">I understood: </span>
          <strong>{understood_as}</strong>
        </p>
      )}
      {note && <p>{note}</p>}
      {!dish_ids.length && closest.length > 0 && <p>This is the closest that you can have:</p>}
      {blocked_matches.length > 0 && (
        <details className="mt-1 text-sm">
          <summary className="font-semibold text-leaf-700">
            {count(blocked_matches.length, "dish", "dishes")} left out for you
          </summary>
          <ul className="mt-1 list-disc pl-5 text-muted">
            {blocked_matches.map(({ name, reason }) => (
              <li key={name}>
                {name}: {reason}
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

interface ListProps {
  dishes: CatalogueDish[];
  place: (dish: CatalogueDish) => Restaurant;
}

function Dishes({ dishes, place }: ListProps) {
  const [most, setMost] = useState(PAGE);
  return (
    <>
      <DishGrid>
        {dishes.slice(0, most).map((dish) => (
          <DishCard key={dish.dish_id} dish={dish} place={place(dish)} />
        ))}
      </DishGrid>
      {dishes.length > most && (
        <div className="mt-6 text-center">
          <Button onClick={() => setMost(most + PAGE)}>
            Show more
            <ChevronDown className="size-4" aria-hidden />
          </Button>
        </div>
      )}
    </>
  );
}

function Places({ dishes, place, closed }: ListProps & { closed: Restaurant[] }) {
  const menus = groupBy(dishes, place);
  return (
    <div className="grid gap-4 md:grid-cols-2">
      {[...menus].map(([restaurant, theirs]) => (
        <RestaurantCard key={restaurant.restaurant_id} place={restaurant} dishes={theirs} />
      ))}
      {closed.map((restaurant) => (
        <RestaurantCard key={restaurant.restaurant_id} place={restaurant} dishes={[]} />
      ))}
    </div>
  );
}

/** Nothing disappears silently: what was hidden, and why. */
function Hidden({ dishes }: { dishes: CatalogueDish[] }) {
  const why = groupBy(
    dishes.filter((dish) => dish.blocked),
    (dish) => dish.blocked!,
  );
  if (!why.size) return null;
  const total = [...why.values()].reduce((sum, some) => sum + some.length, 0);
  return (
    <details className="mt-8 rounded-2xl border border-line px-5 py-3 text-sm">
      <summary className="font-semibold">
        {count(total, "dish", "dishes")} hidden, because of what you eat
      </summary>
      <ul className="mt-3 space-y-2 text-muted">
        {[...why].map(([reason, some]) => (
          <li key={reason}>
            <strong className="inline-block text-ink first-letter:uppercase">{reason}</strong> (
            {some.length}): {[...new Set(some.map((dish) => kindOf(dish.name)))].join(", ")}
          </li>
        ))}
      </ul>
      <Link to="/profile" className="mt-3 inline-block font-semibold text-leaf-700 underline">
        Change what I eat
      </Link>
    </details>
  );
}
