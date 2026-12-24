/** Who eats together and what they wish for. It stands in the address, as the filters do, so a plan
 * can be reloaded, shared, or found again with the back button. */

import type { Diet } from "../api/types";

/** From the strictest to none. */
const DIETS: Diet[] = ["jain", "veg", "eggetarian", "nonveg"];
export const MOST_PEOPLE = 20;
const AT_FIRST = 4;

export interface Wishes {
  eaters: Partial<Record<Diet, number>>;
  /** Rupees for everyone together, and minutes. 0 means any. */
  upto: number;
  within: number;
  mild: boolean;
  cuisine: string;
  /** Allergens of the others. The ones in the profile are left out anyway. */
  without: string[];
}

/** Nobody can get anything that the account itself may not order. */
export const dietsFor = (mine: Diet) => DIETS.slice(0, DIETS.indexOf(mine) + 1).toReversed();

const number = (address: URLSearchParams, name: string) => {
  const value = Math.floor(Number(address.get(name)));
  return value > 0 ? value : 0;
};

export function readWishes(address: URLSearchParams, mine: Diet): Wishes {
  const diets = dietsFor(mine);
  const isNew = !diets.some((diet) => address.has(diet));
  let free = MOST_PEOPLE;
  const eaters: Wishes["eaters"] = {};
  for (const diet of diets) {
    const people = isNew && diet === mine ? AT_FIRST : number(address, diet);
    eaters[diet] = Math.min(people, free);
    free -= eaters[diet];
  }
  return {
    eaters,
    upto: number(address, "upto"),
    within: number(address, "within"),
    mild: address.has("mild"),
    cuisine: address.get("cuisine") ?? "",
    without: address.getAll("without"),
  };
}

export const peopleIn = ({ eaters }: Wishes) =>
  Object.values(eaters).reduce((sum, people) => sum + people, 0);

export function withWishes(address: URLSearchParams, wishes: Wishes): URLSearchParams {
  const next = new URLSearchParams(address);
  const { eaters, without, ...others } = wishes;
  for (const [diet, people] of Object.entries(eaters)) next.set(diet, String(people));
  next.delete("without");
  for (const allergen of without) next.append("without", allergen);
  for (const [name, value] of Object.entries(others)) {
    if (value) next.set(name, value === true ? "1" : String(value));
    else next.delete(name);
  }
  return next;
}

/** The same as the server wants it. */
export function question({ eaters, upto, within, mild, cuisine, without }: Wishes): string {
  const sent = new URLSearchParams();
  for (const [diet, people] of Object.entries(eaters)) if (people) sent.set(diet, String(people));
  if (upto) sent.set("max_total", String(upto));
  if (within) sent.set("max_eta", String(within));
  if (mild) sent.set("max_spice", "2");
  if (cuisine) sent.set("cuisine", cuisine);
  for (const allergen of without) sent.append("without", allergen);
  return sent.toString();
}
