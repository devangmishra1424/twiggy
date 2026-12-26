/** One order, kept up to date by the server for as long as something can still change. */

import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";

import { call } from "../api/client";
import { follow } from "../api/live";
import { queries, show, showOrder } from "../api/queries";
import type { Order, OrderProgress } from "../api/types";

export const isOver = (order: OrderProgress) => ["DELIVERED", "CANCELLED"].includes(order.status);

/** How far the scooter has come, from 0 at the kitchen to 1 at the door. It leaves when the food
 * does. */
export function wayOf(order: OrderProgress): number {
  if (order.status === "DELIVERED") return 1;
  const left = order.timeline.find((step) => step.status === "OUT_FOR_DELIVERY")?.at_minute ?? 0;
  const now = order.eta_minutes - order.minutes_left;
  return Math.min(Math.max((now - left) / (order.eta_minutes - left), 0), 1);
}

/** With no id there is nothing to follow. */
export function useLiveOrder(id: string) {
  const result = useQuery({
    queryKey: ["order", id],
    queryFn: () => call<Order>("GET", `/api/orders/${id}`),
    enabled: id !== "",
  });
  const isMoving = result.data ? !isOver(result.data) : false;
  useEffect(() => (isMoving ? watch(id) : undefined), [id, isMoving]);
  return result;
}

const watched = new Map<string, { places: number; stop: () => void }>();

/** The same order can stand on a page and in the chat. One connection is enough for both. */
function watch(id: string): () => void {
  const one = watched.get(id) ?? {
    places: 0,
    stop: follow<Order>(`/api/orders/${id}/live`, { take: (order) => take(id, order) }),
  };
  one.places += 1;
  watched.set(id, one);
  return () => {
    one.places -= 1;
    if (one.places) return;
    one.stop();
    watched.delete(id);
  };
}

function take(id: string, order: Order) {
  const before = queries.getQueryData<Order>(["order", id]);
  if (order.status === before?.status) show(["order", id], order);
  else showOrder(order); // the list of orders shows the status, too
}
