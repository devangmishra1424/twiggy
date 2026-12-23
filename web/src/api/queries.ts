/** What the server knows, kept fresh. Every screen reads from here. */

import { keepPreviousData, notifyManager, QueryClient, useQuery } from "@tanstack/react-query";

import { ApiError, call } from "./client";
import type {
  Cart,
  Catalogue,
  DishMatches,
  Ideas,
  Meals,
  Meta,
  Order,
  Profile,
  Session,
} from "./types";
import { setToken } from "./session";

// Draw a change before the next tap can arrive, so that a button which is at work is already off.
notifyManager.setScheduler(queueMicrotask);

export const queries = new QueryClient({
  defaultOptions: {
    queries: {
      retry: (failures, error) => failures < 2 && error instanceof ApiError && error.isTemporary,
      staleTime: 10_000,
      networkMode: "always", // an error that can be seen is better than waiting for a connection
    },
    mutations: { networkMode: "always" },
  },
});

const get = <T>(path: string) => ({ queryFn: () => call<T>("GET", path) });

export const useMeta = () =>
  useQuery({ queryKey: ["meta"], ...get<Meta>("/api/meta"), staleTime: Infinity });

export const useMe = () => useQuery({ queryKey: ["me"], ...get<Profile>("/api/me") });

/** Every dish in the city, about 500, so that filters react at once. */
export const useCatalogue = () =>
  useQuery({
    queryKey: ["catalogue"],
    ...get<Catalogue>("/api/catalogue"),
    staleTime: 5 * 60_000,
  });

/** The server reads the words, so "spicy veg under 300" means the same here and for Genie. */
export const useDishSearch = (words: string) =>
  useQuery({
    queryKey: ["search", words],
    ...get<DishMatches>(`/api/dishes?q=${encodeURIComponent(words)}`),
    enabled: words !== "",
    staleTime: 5 * 60_000,
    placeholderData: keepPreviousData,
  });

/** Whole meals for several people. The old ones stay until the new ones are there. */
export const useMeals = (wishes: string | undefined) =>
  useQuery({
    queryKey: ["meals", wishes],
    ...get<Meals>(`/api/meals?${wishes}`),
    enabled: Boolean(wishes),
    staleTime: 5 * 60_000,
    placeholderData: keepPreviousData,
  });

/** What to search for, or to say to Genie first. */
export const useIdeas = () =>
  useQuery({
    queryKey: ["ideas"],
    ...get<Ideas>("/api/ideas"),
    staleTime: 5 * 60_000,
    retry: false,
  });

export const useCart = () => useQuery({ queryKey: ["cart"], ...get<Cart>("/api/cart") });

export const useOrders = () => useQuery({ queryKey: ["orders"], ...get<Order[]>("/api/orders") });

/** What the server has just said. A reply that is still on its way is older than this one, so it must
 * not land on top of it. */
export function show<T>(key: string[], value: T) {
  void queries.cancelQueries({ queryKey: key, exact: true });
  queries.setQueryData<T>(key, value);
}

export const showCart = (cart: Cart) => show(["cart"], cart);

export function showOrder(order: Order) {
  show(["order", order.order_id], order);
  void queries.invalidateQueries({ queryKey: ["orders"] });
  // What was ordered before changes what is suggested.
  if (order.status === "PLACED" || order.status === "CANCELLED") {
    void queries.invalidateQueries({ queryKey: ["catalogue"] });
    void queries.invalidateQueries({ queryKey: ["ideas"] });
  }
}

/** For logging in, signing up and trying it as a guest. */
export async function enter(path: string, form: unknown) {
  const { token, user } = await call<Session>("POST", `/api/auth/${path}`, form);
  queries.clear(); // nothing of the person before may be left
  setToken(token);
  queries.setQueryData(["me"], user);
}

export function leave() {
  // Without waiting: the token is gone from this browser either way.
  void call("POST", "/api/auth/logout").catch(() => {});
  setToken(null);
  queries.clear();
}
