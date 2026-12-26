import { Check, Plus } from "lucide-react";
import type { ReactNode } from "react";

import type { CartLine, Person } from "../api/types";
import { DishArt } from "../art/DishArt";
import { LeafPart } from "../art/Leaf";
import { rupees } from "../ui/format";

const SIZES = ["", "size-24", "size-17", "size-15", "size-14"];
const MOST = 4;

interface Props {
  people: Person[];
  /** Whether anyone can still choose. */
  isOpen: boolean;
  /** Beside a name, such as a button to take someone off the list. */
  renderAction?: (person: Person) => ReactNode;
  /** Beside a dish of someone else, such as a button to have the same. */
  renderDishAction?: (dish: CartLine) => ReactNode;
  /** Adds an empty place at the end, which asks a friend to sit there. */
  onInvite?: () => void;
}

/** Everyone sits at one long leaf, as at a feast, with their food in front of them. Whoever looks at
 * it comes first, so their own place is always in sight. It belongs on something dark. */
export function Places({ people, isOpen, renderAction, renderDishAction, onInvite }: Props) {
  const places = [...people.filter((one) => one.is_you), ...people.filter((one) => !one.is_you)];
  const of = places.length + (onInvite ? 1 : 0);
  return (
    <ul
      aria-label="Who takes what"
      className="scroll-row -mx-4 flex snap-x scroll-px-4 px-4 text-white sm:-mx-7 sm:scroll-px-7 sm:px-7"
    >
      {places.map((person, i) => (
        <li key={person.name} className="relative min-w-36 flex-[1_0_9rem] snap-start sm:max-w-64">
          <div className="relative flex h-34 items-center justify-center">
            <LeafPart at={i} of={of} />
            <Food person={person} isOpen={isOpen} />
          </div>
          <div className="px-3 pt-1.5 pb-2 leading-snug">
            <p className="flex items-center gap-1.5 text-lg font-semibold wrap-anywhere">
              {person.is_you ? "You" : person.name}
              {isOpen && person.is_done && <Done />}
              {renderAction?.(person)}
            </p>
            {person.dishes.length > 0 ? (
              <>
                <p className="text-leaf-200 tabular-nums">{rupees(person.total)}</p>
                <ul className="mt-1 text-sm text-leaf-100">
                  {person.dishes.map((dish) => (
                    <li
                      key={dish.dish_id}
                      className="flex min-h-8 items-center gap-2 leading-tight"
                    >
                      <span className="min-w-0">
                        {dish.quantity > 1 && `${dish.quantity} x `}
                        {dish.name}
                      </span>
                      {!person.is_you && renderDishAction?.(dish)}
                    </li>
                  ))}
                </ul>
              </>
            ) : (
              <p className="text-leaf-200">
                {isOpen && !person.is_done ? "Nothing yet" : "Takes nothing"}
              </p>
            )}
          </div>
        </li>
      ))}
      {onInvite && (
        <li className="relative min-w-28 flex-[1_0_7rem] snap-start sm:max-w-44">
          <div className="relative flex h-34 items-center justify-center">
            <LeafPart at={places.length} of={of} />
            <button
              type="button"
              aria-label="Invite a friend"
              onClick={onInvite}
              className="relative flex size-18 items-center justify-center rounded-full border-2 border-dashed border-white/70 text-turmeric-300 transition hover:border-solid hover:bg-white/10 active:scale-95 motion-safe:animate-[pulse_1.6s_ease-in-out_3]"
            >
              <Plus className="size-7" aria-hidden />
            </button>
          </div>
          <p className="px-3 pt-1.5 pb-2 text-lg font-semibold" aria-hidden>
            Friend
          </p>
        </li>
      )}
    </ul>
  );
}

const Done = () => (
  <span className="flex size-4.5 shrink-0 items-center justify-center rounded-full bg-turmeric-400 text-on-accent">
    <Check className="size-3" strokeWidth={4} aria-hidden />
    <span className="sr-only">, done</span>
  </span>
);

export const SameForMe = ({ dish, onTake }: { dish: CartLine; onTake: () => void }) => (
  <button
    type="button"
    aria-label={`${dish.name} for me, too`}
    title="For me, too"
    onClick={onTake}
    className="flex size-7 shrink-0 items-center justify-center rounded-full border border-leaf-300/60 text-turmeric-400 transition hover:bg-turmeric-400 hover:text-on-accent active:scale-90"
  >
    <Plus className="size-4" aria-hidden />
  </button>
);

/** What stands in front of someone, or the empty spot where it will. */
function Food({ person: { dishes, is_done }, isOpen }: { person: Person; isOpen: boolean }) {
  if (!dishes.length) {
    if (is_done || !isOpen) return null;
    return (
      <span
        className="relative size-18 rounded-full border-2 border-dashed border-white/45"
        aria-hidden
      />
    );
  }
  const shown = dishes.slice(0, dishes.length > MOST ? MOST - 1 : MOST);
  const more = dishes.length - shown.length;
  const size = SIZES[Math.min(dishes.length, MOST)]!;
  return (
    <div
      className="relative flex max-w-34 flex-wrap items-center justify-center -space-x-1"
      aria-hidden
    >
      {shown.map((dish) => (
        <span key={dish.dish_id} className={`relative animate-rise ${size}`}>
          <DishArt name={dish.name} className="size-full" />
          {dish.quantity > 1 && (
            <span className="absolute right-0 bottom-0 flex min-w-5 items-center justify-center rounded-full bg-turmeric-400 px-1 text-sm leading-5 font-bold text-on-accent">
              {dish.quantity}
            </span>
          )}
        </span>
      ))}
      {more > 0 && (
        <span className="flex size-12 items-center justify-center rounded-full bg-leaf-900/70 font-bold">
          +{more}
        </span>
      )}
    </div>
  );
}
