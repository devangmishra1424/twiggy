import type { Person } from "../api/types";
import { listed } from "../ui/format";

/** "For Priya", or "1 for you, 2 for Priya". Nothing if it is all the owner's, as usual. */
export function ForWhom({ dishId, people }: { dishId: string; people: Person[] | undefined }) {
  const parts = (people ?? []).flatMap((person, i) => {
    const portions = person.dishes.find((dish) => dish.dish_id === dishId)?.quantity;
    const isOwner = i === 0;
    return portions ? [{ isOwner, name: person.is_you ? "you" : person.name, portions }] : [];
  });
  if (parts.every((part) => part.isOwner)) return null;
  return (
    <span className="block text-sm wrap-anywhere text-leaf-700">
      {parts.length === 1
        ? `For ${parts[0]!.name}`
        : listed(parts.map(({ name, portions }) => `${portions} for ${name}`))}
    </span>
  );
}
