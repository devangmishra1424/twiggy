/** Changing the cart. The number on the screen follows the finger, and the server has the last word. */

import { useMutation, useMutationState } from "@tanstack/react-query";

import { ApiError, call } from "../api/client";
import { queries, showCart, useCart } from "../api/queries";
import type { Cart, Meal, Order, Refilled } from "../api/types";
import { store } from "../store";
import { sayProblem } from "../ui/notice";

export const MOST_PORTIONS = 50;

interface Change {
  dish_id: string;
  quantity: number;
  start_new_cart?: boolean;
}

/** Set while someone has to decide whether the cart that they have can go. */
export const deciding = store<{ question: string; yes: string; go: () => void } | null>(null);

/** Set while the last look before ordering is open. */
export const reviewing = store<{ leftOut: string[] } | null>(null);

const KEY = ["change-cart"];

/** What changes or reads the cart runs one after the other. So after five quick taps the last one
 * counts, and a review that is opened right after them shows it. */
export const IN_TURN = { id: "cart" };

export function useCartChange() {
  const { mutate } = useMutation({
    mutationKey: KEY,
    scope: IN_TURN,
    mutationFn: async (change: Change) => {
      const cart = queries.getQueryData<Cart>(["cart"]);
      if (cart && isOutdated(change)) return cart;
      return call<Cart>("POST", "/api/cart", { ...change, mode: "set" });
    },
    onSuccess: showCart,
    onError: (error, change) => {
      if (error instanceof ApiError && error.code === "DIFFERENT_RESTAURANT")
        deciding.set({
          question: error.message,
          yes: "Empty it and add this",
          go: () => mutate({ ...change, start_new_cart: true }),
        });
      else sayProblem(error);
    },
  });
  return mutate;
}

/** The changes that the server has not answered yet, the oldest first. */
const WAITING = { mutationKey: KEY, status: "pending" } as const;

/** Whether the same dish was tapped again while this change waited for its turn. Each change sends
 * the whole number, so only the newest one matters. */
function isOutdated(change: Change): boolean {
  const waiting = queries.getMutationCache().findAll(WAITING);
  const place = waiting.findIndex((mutation) => mutation.state.variables === change);
  return waiting
    .slice(place + 1)
    .some((later) => (later.state.variables as Change).dish_id === change.dish_id);
}

/** What was tapped last, or else what the server knows. */
export function useQuantity(dishId: string): number {
  const { data: cart } = useCart();
  const tapped = useMutationState({
    filters: WAITING,
    select: (mutation) => mutation.state.variables as Change,
  });
  return (
    tapped.findLast((change) => change.dish_id === dishId)?.quantity ??
    cart?.items.find((line) => line.dish_id === dishId)?.quantity ??
    0
  );
}

/** Puts the dishes of a past order into the cart, and opens the last look at them. */
export function useOrderAgain() {
  const again = useMutation({
    scope: IN_TURN,
    mutationFn: ({ order, ...how }: { order: Order; start_new_cart: boolean }) =>
      call<Refilled>("POST", `/api/orders/${order.order_id}/again`, how),
    onSuccess: ({ cart, left_out }) => {
      showCart(cart);
      reviewing.set({ leftOut: left_out });
    },
    onError: (error, { order }) =>
      askToReplace(error, `this order from ${order.restaurant_name}`, () =>
        again.mutate({ order, start_new_cart: true }),
      ),
  });
  return again;
}

type Portions = Pick<Meal["dishes"][number], "dish_id" | "quantity">[];

/** Makes a planned meal the whole cart. */
export function useMealInCart(name: string, onDone: () => void) {
  const fill = useMutation({
    scope: IN_TURN,
    mutationFn: ({ portions, ...how }: { portions: Portions; start_new_cart: boolean }) => {
      const dishes = Object.fromEntries(portions.map((dish) => [dish.dish_id, dish.quantity]));
      return call<Cart>("PUT", "/api/cart", { dishes, ...how });
    },
    onSuccess: (cart) => {
      showCart(cart);
      onDone();
    },
    onError: (error, { portions }) =>
      askToReplace(error, `this meal from ${name}`, () =>
        fill.mutate({ portions, start_new_cart: true }),
      ),
  });
  return fill;
}

/** Food that someone chose never goes without a question. */
function askToReplace(error: Error, what: string, go: () => void) {
  if (error instanceof ApiError && error.code === "CART_NOT_EMPTY")
    deciding.set({
      question: `${error.message} Replace it with ${what}?`,
      yes: "Replace my cart",
      go,
    });
  else sayProblem(error);
}
