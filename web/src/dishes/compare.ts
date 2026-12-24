/** The same dish from other kitchens, and what is different about it. */

import type { Catalogue, CatalogueDish, Restaurant } from "../api/types";
import { groupBy, kindOf, rupees } from "../ui/format";

export interface Choice {
  dish: CatalogueDish;
  place: Restaurant;
}

/** What this person can order now, the best first. */
export function orderable({ dishes, restaurants }: Catalogue): Choice[] {
  const placeOf = new Map(restaurants.map((place) => [place.restaurant_id, place]));
  return dishes
    .map((dish) => ({ dish, place: placeOf.get(dish.restaurant_id)! }))
    .filter(({ dish, place }) => place.is_open && !dish.blocked);
}

/** Other sizes from the same kitchen, and the best one from every other. */
export function sameDish(choices: Choice[], { dish, place }: Choice) {
  const same = choices.filter(
    (one) => kindOf(one.dish.name) === kindOf(dish.name) && one.dish !== dish,
  );
  const elsewhere = groupBy(
    same.filter((one) => one.place !== place),
    (one) => one.place,
  );
  return {
    here: same.filter((one) => one.place === place),
    elsewhere: [...elsewhere.values()].map(([best]) => best!),
  };
}

const WITH_A_CURRY = new Set(["Jeera Rice", "Aloo Paratha"]);

/** The best one of every other kind on the same menu that costs at most this much. */
export function otherKinds(
  choices: Choice[],
  placeId: string,
  without: string[],
  under: number,
): Choice[] {
  const kinds = groupBy(
    choices.filter(({ dish }) => dish.restaurant_id === placeId && dish.price <= under),
    ({ dish }) => kindOf(dish.name),
  );
  for (const name of without) kinds.delete(kindOf(name));
  const best = [...kinds].toSorted(
    ([a], [b]) => Number(WITH_A_CURRY.has(b)) - Number(WITH_A_CURRY.has(a)),
  );
  return best.map(([, [first]]) => first!);
}

/** Seen from this dish: "₹57 less" and "24 min sooner" speak for the other one, "rated lower" does
 * not. Whether milder is better is a matter of taste, so it stands with the good ones. A few minutes
 * or a tenth of a star are no difference. */
export function differences(other: CatalogueDish, dish: CatalogueDish) {
  const good: string[] = [];
  const bad: string[] = [];
  const less = dish.price - other.price;
  if (less) (less > 0 ? good : bad).push(`${rupees(Math.abs(less))} ${less > 0 ? "less" : "more"}`);
  const sooner = dish.eta_minutes - other.eta_minutes;
  if (Math.abs(sooner) >= 5)
    (sooner > 0 ? good : bad).push(`${Math.abs(sooner)} min ${sooner > 0 ? "sooner" : "later"}`);
  const better = other.rating - dish.rating;
  if (Math.abs(better) >= 0.25)
    (better > 0 ? good : bad).push(better > 0 ? "better rated" : "rated lower");
  const milder = dish.spice_level - other.spice_level;
  if (milder) good.push(milder > 0 ? "milder" : "hotter");
  return { good, bad };
}
