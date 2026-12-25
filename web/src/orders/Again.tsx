/** Past orders, one tap away from the last look before ordering. */

import { LoaderCircle, RotateCcw } from "lucide-react";

import { useCatalogue, useOrders } from "../api/queries";
import type { CartLine, Order } from "../api/types";
import { DishArt } from "../art/DishArt";
import { useOrderAgain } from "../cart/change";
import { inWords, kindOf, rupees } from "../ui/format";

const MOST = 8;

/** What this person had before and can have now: each meal once, the newest first. */
function useMeals(): Order[] {
  const { data: orders = [] } = useOrders();
  const { data: catalogue } = useCatalogue();
  const open = new Set(catalogue?.restaurants.filter((r) => r.is_open).map((r) => r.restaurant_id));
  const possible = new Set(
    catalogue?.dishes
      .filter((dish) => !dish.blocked && open.has(dish.restaurant_id))
      .map((dish) => dish.dish_id),
  );
  const meals = new Map<string, Order>();
  for (const order of orders) {
    const canHave = order.items.some((line) => possible.has(line.dish_id));
    const meal = inWords(order.items) + order.restaurant_id;
    if (order.status === "DELIVERED" && canHave && !meals.has(meal)) meals.set(meal, order);
  }
  return [...meals.values()].slice(0, MOST);
}

/** "Gulab Jamun, 2 x Rasmalai". The sizes stand in the last look before ordering. */
const inShort = (lines: CartLine[]) =>
  lines
    .map(({ quantity, name }) => (quantity > 1 ? `${quantity} x ${kindOf(name)}` : kindOf(name)))
    .join(", ");

export function OrderAgain() {
  const meals = useMeals();
  const again = useOrderAgain();
  if (!meals.length) return null;
  return (
    <section aria-label="Order again" className="mb-6">
      <h2 className="mb-2 text-xl font-bold">Order again</h2>
      <ul className="scroll-row -mx-4 flex gap-3 px-4 pt-1 pb-3 sm:-mx-7 sm:px-7">
        {meals.map((order) => {
          const isBusy = again.isPending && again.variables.order === order;
          return (
            <li key={order.order_id} className="w-78 shrink-0">
              <button
                type="button"
                aria-disabled={again.isPending}
                onClick={() => again.isPending || again.mutate({ order, start_new_cart: false })}
                className="group flex h-full w-full items-center gap-3 rounded-3xl bg-surface p-3 text-left shadow-card transition hover:shadow-lift active:scale-[0.98]"
              >
                <DishArt name={order.items[0]!.name} className="size-16 shrink-0" />
                <span className="min-w-0 flex-1 leading-tight">
                  <span className="sr-only">Order again: </span>
                  <span className="line-clamp-2 font-semibold">{inShort(order.items)}</span>
                  <span className="block truncate text-sm text-muted">{order.restaurant_name}</span>
                  <span className="font-display font-bold">{rupees(order.total)}</span>
                </span>
                <span className="flex size-10 shrink-0 items-center justify-center rounded-full bg-turmeric-400 text-on-accent group-hover:bg-turmeric-300">
                  {isBusy ? (
                    <LoaderCircle className="size-5 animate-spin" aria-hidden />
                  ) : (
                    <RotateCcw className="size-5" aria-hidden />
                  )}
                </span>
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
