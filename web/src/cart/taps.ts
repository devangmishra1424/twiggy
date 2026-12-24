/** Quick taps on "fewer" and "more". The number on the screen follows the finger, and only the last
 * tap has to reach the server, since each one carries the whole number. */

import { useMutationState } from "@tanstack/react-query";

import { queries } from "../api/queries";

export interface Tap {
  dish_id: string;
  quantity: number;
  /** What stood there before. If a friend has changed the number since then, the server takes the
   * same step from the new one. */
  seen?: number;
}

/** The taps that the server has not answered yet, the oldest first. */
const waiting = (key: string) => ({ mutationKey: [key], status: "pending" }) as const;

const inLine = (key: string) =>
  queries
    .getMutationCache()
    .findAll(waiting(key))
    .map((mutation) => mutation.state.variables as Tap);

const last = (taps: Tap[], dishId: string) => taps.findLast((tap) => tap.dish_id === dishId);

/** What was tapped last, if the server has not answered it yet. */
export function useTapped(key: string, dishId: string): number | undefined {
  const taps = useMutationState({
    filters: waiting(key),
    select: (mutation) => mutation.state.variables as Tap,
  });
  return last(taps, dishId)?.quantity;
}

export const tappedNow = (key: string, dishId: string) => last(inLine(key), dishId)?.quantity;

/** Whether the same dish was tapped again while this tap waited for its turn. Then that one goes
 * out alone, and starts from where this one would have. */
export function isOvertaken(key: string, tap: Tap): boolean {
  const taps = inLine(key);
  const later = taps.slice(taps.indexOf(tap) + 1).find((one) => one.dish_id === tap.dish_id);
  if (later) later.seen = tap.seen;
  return Boolean(later);
}
