/** How things are written on every screen. */

import type { CartLine, Diet, OrderProgress, OrderStatus } from "../api/types";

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

/** "2 x Masala Dosa, 1 x Idli Sambar" */
export const inWords = (lines: CartLine[]) =>
  lines.map(({ quantity, name }) => `${quantity} x ${name}`).join(", ");

/** The same dish in another size: "Rasmalai (Large)" is a "Rasmalai". */
export const kindOf = (dish: string) => dish.replace(/ \(.*\)$/, "");

/** How long it still takes, for the top of a page. */
export function headline({ status, minutes_left }: OrderProgress): string {
  if (status === "DELIVERED") return "Enjoy your meal!";
  if (status === "CANCELLED") return "This order was cancelled";
  return minutes_left > 0 ? `About ${count(minutes_left, "minute")} to go` : "Any moment now";
}

/** Friends follow an order that goes to someone else. */
export function stageOf({ status, restaurant_name: place }: OrderProgress, to = "you"): string {
  switch (status) {
    case "PLACED":
      return `Sent to ${place}`;
    case "ACCEPTED":
      return `${place} has accepted it`;
    case "PREPARING":
      return `${place} is cooking`;
    case "OUT_FOR_DELIVERY":
      return `On its way to ${to}`;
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

/** On the clock of the six cities, also for someone who looks from abroad. */
const inIndia = (date: Date, parts: Intl.DateTimeFormatOptions) =>
  date.toLocaleString("en-IN", { ...parts, timeZone: "Asia/Kolkata" });

export const hourNow = () => Number(inIndia(new Date(), { hour: "numeric", hourCycle: "h23" }));

/** "7:42 pm", which never breaks into two lines */
export const timeOf = (moment: string) =>
  inIndia(new Date(moment), { hour: "numeric", minute: "2-digit" }).replace(/\s/, "\u00a0");

/** "10 am to 11 pm", from hours such as "10:00-23:00" or "18:00-02:00". */
export function hoursOf(hours: string) {
  const [from, till] = hours.split("-").map((time) => {
    const [hour = 0, minute = 0] = time.split(":").map(Number);
    const shown = minute
      ? `${hour % 12 || 12}:${String(minute).padStart(2, "0")}`
      : hour % 12 || 12;
    return `${shown}\u00a0${hour % 24 < 12 ? "am" : "pm"}`;
  });
  return `${from} to ${till}`;
}

/** "Today, 7:42 pm" or "21 Dec, 7:42 pm" */
export function when(moment: string): string {
  const [date, now] = [new Date(moment), new Date()];
  const isToday = inIndia(date, { dateStyle: "short" }) === inIndia(now, { dateStyle: "short" });
  const day = isToday ? "Today" : inIndia(date, { day: "numeric", month: "short" });
  return `${day}, ${timeOf(moment)}`;
}
