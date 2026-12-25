/** Changing the cart. The number on the screen follows the finger, and the server has the last word. */

import { useMutation, type MutateOptions } from "@tanstack/react-query";

import { ApiError, call } from "../api/client";
import { queries, showCart, useCart } from "../api/queries";
import type { Cart, CartLine, Meal, Order, Refilled } from "../api/types";
import { store } from "../store";
import { sayProblem } from "../ui/notice";
import { isOvertaken, tappedNow, useTapped, type Tap } from "./taps";

type Change = Tap & { start_new_cart?: boolean };

/** Set while someone has to decide whether the cart that they have can go. */
export const deciding = store<{ question: string; yes: string; go: () => void } | null>(null);

/** Set while the last look before ordering is open. */
export const reviewing = store<{ leftOut: string[] } | null>(null);

/** Whether the cart under Genie is opened over it. */
export const cartOpen = store(false);

const KEY = "change-cart";

/** What changes or reads the cart runs one after the other. So after five quick taps the last one
 * counts, and a review that is opened right after them shows it. */
export const IN_TURN = { id: "cart" };

export function useCartChange() {
  const { mutate } = useMutation({
    mutationKey: [KEY],
    scope: IN_TURN,
    mutationFn: async (change: Change) => {
      const cart = queries.getQueryData<Cart>(["cart"]);
      if (cart && isOvertaken(KEY, change)) return cart;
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
  return (change: Omit<Change, "seen">, then?: MutateOptions<Cart, Error, Change>) => {
    const cart = queries.getQueryData<Cart>(["cart"]);
    const seen = tappedNow(KEY, change.dish_id) ?? portionsOf(cart, change.dish_id);
    mutate({ ...change, seen }, then);
  };
}

const portionsOf = (cart: Cart | undefined, dishId: string) =>
  cart?.items.find((line) => line.dish_id === dishId)?.quantity ?? 0;

/** What was tapped last, or else what the server knows. */
export function useQuantity(dishId: string): number {
  const { data: cart } = useCart();
  return useTapped(KEY, dishId) ?? portionsOf(cart, dishId);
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

/** The same dishes, as many of each. */
export const isSame = (one: CartLine[], other: CartLine[]) =>
  one.length === other.length &&
  one.every((line) =>
    other.some((dish) => dish.dish_id === line.dish_id && dish.quantity === line.quantity),
  );
