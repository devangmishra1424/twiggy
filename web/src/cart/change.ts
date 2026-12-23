/** Changing the cart. The number on the screen follows the finger, and the server has the last word. */

import { useMutation, useMutationState } from "@tanstack/react-query";

import { ApiError, call } from "../api/client";
import { showCart, useCart } from "../api/queries";
import type { Cart } from "../api/types";
import { store } from "../store";
import { sayProblem } from "../ui/notice";

export const MOST_PORTIONS = 50;

interface Change {
  dish_id: string;
  quantity: number;
  start_new_cart?: boolean;
}

/** Set while someone has to decide between two restaurants. */
export const switching = store<{ question: string; change: Change } | null>(null);

const KEY = ["change-cart"];

/** What changes or reads the cart runs one after the other. So after five quick taps the last one
 * counts, and a review that is opened right after them shows it. */
export const IN_TURN = { id: "cart" };

export function useCartChange() {
  const { mutate } = useMutation({
    mutationKey: KEY,
    scope: IN_TURN,
    mutationFn: (change: Change) => call<Cart>("POST", "/api/cart", { ...change, mode: "set" }),
    onSuccess: showCart,
    onError: (error, change) => {
      const isOther = error instanceof ApiError && error.code === "DIFFERENT_RESTAURANT";
      if (isOther) switching.set({ question: error.message, change });
      else sayProblem(error);
    },
  });
  return mutate;
}

/** What was tapped last, or else what the server knows. */
export function useQuantity(dishId: string): number {
  const { data: cart } = useCart();
  const tapped = useMutationState({
    filters: { mutationKey: KEY, status: "pending" },
    select: (mutation) => mutation.state.variables as Change,
  });
  return (
    tapped.findLast((change) => change.dish_id === dishId)?.quantity ??
    cart?.items.find((line) => line.dish_id === dishId)?.quantity ??
    0
  );
}
