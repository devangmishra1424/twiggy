/** One order, kept up to date by the server for as long as something can still change. */

import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";

import { call, readEvents, send } from "../api/client";
import { queries, showOrder } from "../api/queries";
import type { Order } from "../api/types";

const AGAIN_AFTER = 3000;

export const isOver = (order: Order) => ["DELIVERED", "CANCELLED"].includes(order.status);

export function useLiveOrder(id: string) {
  const result = useQuery({
    queryKey: ["order", id],
    queryFn: () => call<Order>("GET", `/api/orders/${id}`),
  });
  const isMoving = result.data ? !isOver(result.data) : false;

  useEffect(() => {
    if (!isMoving) return;
    const stop = new AbortController();
    void follow(id, stop.signal);
    return () => stop.abort();
  }, [id, isMoving]);

  return result;
}

async function follow(id: string, stop: AbortSignal) {
  while (!stop.aborted) {
    try {
      const reply = await send("GET", `/api/orders/${id}/live`, undefined, stop);
      for await (const order of readEvents<Order>(reply)) {
        const before = queries.getQueryData<Order>(["order", id]);
        if (order.status === before?.status) queries.setQueryData(["order", id], order);
        else showOrder(order); // the list of orders shows the status, too
        if (isOver(order)) return;
      }
    } catch {
      // The connection broke, or the server restarted. Another try costs nothing.
    }
    await new Promise((resolve) => setTimeout(resolve, AGAIN_AFTER));
  }
}
