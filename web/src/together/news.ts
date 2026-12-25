/** What others have done since the last look, in words. */

import type { Person } from "../api/types";
import { listed } from "../ui/format";

export const portionsOf = (person: Person | undefined, dishId: string) =>
  person?.dishes.find((dish) => dish.dish_id === dishId)?.quantity ?? 0;

/** Empty if there is nothing new, or if it was all done by whoever looks at it. */
export function whatIsNew(before: Person[], now: Person[]): string {
  const news = now.flatMap((person) => {
    if (person.is_you) return [];
    const was = before.find(({ name }) => name === person.name);
    // Someone who only changed their name was here before.
    if (!was) return now.length > before.length ? `${person.name} has joined.` : [];
    const added = person.dishes.filter((dish) => dish.quantity > portionsOf(was, dish.dish_id));
    return added.length ? `${person.name} added ${listed(added.map((dish) => dish.name))}.` : [];
  });
  return news.join(" ");
}

/** Who chose the first dish, for when that is what picked the restaurant. */
export const whoPicked = (people: Person[]) => people.find((person) => person.dishes.length > 0);

/** The owner isn't asked. They decide when to order. */
export const areAllDone = (people: Person[]) =>
  people.length > 1 && people.slice(1).every((friend) => friend.is_done);
