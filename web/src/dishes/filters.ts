/** The filters of Explore. They live in the address, so a reload or the back button keeps them. */

import { useSearchParams } from "react-router";

import type { CatalogueDish, VegType } from "../api/types";
import { groupBy, kindOf } from "../ui/format";

export const SPICE = {
  mild: { name: "Mild", levels: [0, 1] },
  medium: { name: "Medium", levels: [2, 3] },
  hot: { name: "Hot", levels: [4, 5] },
};
export type SpiceRange = keyof typeof SPICE;

export const SORTS = {
  suits: "For you",
  price: "Cheapest",
  time: "Fastest",
  rating: "Best rated",
};
export type Sort = keyof typeof SORTS;

export interface Filters {
  cuisines: string[];
  types: VegType[];
  jain: boolean;
  spice: SpiceRange[];
  /** Rupees, minutes and stars. 0 means any. */
  under: number;
  within: number;
  rating: number;
}

const NONE: Filters = {
  cuisines: [],
  types: [],
  jain: false,
  spice: [],
  under: 0,
  within: 0,
  rating: 0,
};

/** What stands in the address, and a way to change it. The screen follows a moment after the address,
 * so a change starts from the address itself. Otherwise the second of two quick taps would undo the
 * first one. */
export function useAddress() {
  const [address, setAddress] = useSearchParams();
  const change = (next: (now: URLSearchParams) => URLSearchParams) =>
    setAddress(next(new URLSearchParams(window.location.search)), { replace: true });
  return [address, change] as const;
}

export function readFilters(address: URLSearchParams): Filters {
  return {
    cuisines: address.getAll("cuisines"),
    types: address.getAll("types") as VegType[],
    jain: address.has("jain"),
    spice: address.getAll("spice").filter((range) => range in SPICE) as SpiceRange[],
    under: Number(address.get("under")) || 0,
    within: Number(address.get("within")) || 0,
    rating: Number(address.get("rating")) || 0,
  };
}

export function readSort(address: URLSearchParams): Sort {
  const sort = address.get("sort") ?? "";
  return sort in SORTS ? (sort as Sort) : "suits";
}

/** With a new value for one name, or without it if the value is empty. */
export function withWord(address: URLSearchParams, name: string, value: string): URLSearchParams {
  const next = new URLSearchParams(address);
  if (value) next.set(name, value);
  else next.delete(name);
  return next;
}

/** With other filters. What else stands in the address, such as the search words, stays. */
export function withFilters(
  address: URLSearchParams,
  changed: Partial<Filters> & { sort?: Sort },
): URLSearchParams {
  const next = new URLSearchParams(address);
  for (const [name, value] of Object.entries(changed)) {
    next.delete(name);
    if (Array.isArray(value)) for (const each of value) next.append(name, each);
    else if (value && value !== "suits") next.set(name, value === true ? "1" : String(value));
  }
  return next;
}

export const withoutFilters = (address: URLSearchParams) => withFilters(address, NONE);

/** One more in the list, or one less if it is there already. */
export const toggled = <T>(list: T[], one: T) =>
  list.includes(one) ? list.filter((other) => other !== one) : [...list, one];

/** How many kinds of filter are on. */
export const howMany = (filters: Filters) =>
  Object.values(filters).filter((value) => (Array.isArray(value) ? value.length : value)).length;

const COMPARE: Record<Sort, ((a: CatalogueDish, b: CatalogueDish) => number) | null> = {
  suits: null, // the server's order: past orders, rating, time, budget and the hour of the day
  price: (a, b) => a.price - b.price,
  time: (a, b) => a.eta_minutes - b.eta_minutes,
  rating: (a, b) => b.rating - a.rating,
};

export function filterDishes(
  dishes: CatalogueDish[],
  { cuisines, types, jain, spice, under, within, rating }: Filters,
  sort: Sort,
  cuisineOf: (dish: CatalogueDish) => string,
): CatalogueDish[] {
  const levels = spice.flatMap((range) => SPICE[range].levels);
  const fits = dishes.filter(
    (dish) =>
      (!cuisines.length || cuisines.includes(cuisineOf(dish))) &&
      (!types.length || types.includes(dish.veg_type)) &&
      (!jain || dish.jain_friendly) &&
      (!levels.length || levels.includes(dish.spice_level)) &&
      (!under || dish.price <= under) &&
      (!within || dish.eta_minutes <= within) &&
      dish.rating >= rating,
  );
  const compare = COMPARE[sort];
  return compare ? fits.toSorted(compare) : dealt(fits); // equal ones stay in the server's order
}

/** The best of every kind of dish first, then the second best of each, and so on. Otherwise a
 * city's best dessert fills the first page four times. */
function dealt(dishes: CatalogueDish[]): CatalogueDish[] {
  const kinds = [...groupBy(dishes, (dish) => kindOf(dish.name)).values()];
  const rounds = Math.max(0, ...kinds.map((kind) => kind.length));
  return Array.from({ length: rounds }, (_, i) => kinds.flatMap((kind) => kind[i] ?? [])).flat();
}
