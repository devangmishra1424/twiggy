/** How things are written on every screen. */

import type { Diet, Order, OrderStatus } from "../api/types";

export const rupees = (amount: number) => `₹${amount.toLocaleString("en-IN")}`;

export const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

/** "tree_nut" to "tree nut" */
export const plain = (name: string) => name.replaceAll("_", " ");

/** "egg, dairy and soy" */
export function listed(names: string[], last = "and"): string {
  const words = names.map(plain);
  return words.length < 2
    ? words.join("")
    : `${words.slice(0, -1).join(", ")} ${last} ${words.at(-1)}`;
}

export const DIETS: Record<Diet, { name: string; food: string; meaning: string }> = {
  veg: { name: "Vegetarian", food: "vegetarian food", meaning: "No egg, no meat, no fish" },
  jain: {
    name: "Jain",
    food: "Jain food",
    meaning: "Vegetarian, and only what the kitchen marks as Jain",
  },
  eggetarian: {
    name: "Eggetarian",
    food: "vegetarian food and egg",
    meaning: "Vegetarian, and egg is fine",
  },
  nonveg: { name: "Everything", food: "everything", meaning: "Veg, egg, meat and fish" },
};

export const STATUS: Record<OrderStatus, string> = {
  PLACED: "Order placed",
  ACCEPTED: "Accepted",
  PREPARING: "Being cooked",
  OUT_FOR_DELIVERY: "On its way",
  DELIVERED: "Delivered",
  CANCELLED: "Cancelled",
};

/** The same dish in another size: "Rasmalai (Large)" is a "Rasmalai". */
export const kindOf = (dish: string) => dish.replace(/ \(.*\)$/, "");

export function stageOf({ status, restaurant_name: place }: Order): string {
  switch (status) {
    case "PLACED":
      return `Sent to ${place}`;
    case "ACCEPTED":
      return `${place} has accepted it`;
    case "PREPARING":
      return `${place} is cooking`;
    case "OUT_FOR_DELIVERY":
      return "On its way to you";
    case "DELIVERED":
      return `Delivered from ${place}`;
    case "CANCELLED":
      return "Nothing will be delivered";
  }
}

/** Browsers from before 2024 don't have Map.groupBy yet. */
export function groupBy<T, K>(items: T[], keyOf: (item: T) => K): Map<K, T[]> {
  const groups = new Map<K, T[]>();
  for (const item of items) {
    const group = groups.get(keyOf(item));
    if (group) group.push(item);
    else groups.set(keyOf(item), [item]);
  }
  return groups;
}

/** "Today, 19:42" or "21 Dec, 19:42" */
export function when(moment: string): string {
  const date = new Date(moment);
  const time = date.toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" });
  const day =
    date.toDateString() === new Date().toDateString()
      ? "Today"
      : date.toLocaleDateString("en-IN", { day: "numeric", month: "short" });
  return `${day}, ${time}`;
}
