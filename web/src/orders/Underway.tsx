import { Bike, ChevronRight } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { useOrders } from "../api/queries";
import type { Order } from "../api/types";
import { headline, stageOf } from "../ui/format";
import { isOver, useLiveOrder } from "./live";
import { Road } from "./Road";

/** An order that is still coming, above the food. Once it is there it stays until the page is left,
 * so that nothing jumps under the finger. */
export function Underway() {
  const { data: orders = [] } = useOrders();
  const [followed, follow] = useState("");
  const coming = orders.find((order) => !isOver(order));
  if (coming && coming.order_id !== followed) follow(coming.order_id);
  const order = orders.find((one) => one.order_id === followed);
  return order ? <Strip key={followed} order={order} /> : null;
}

function Strip({ order }: { order: Order }) {
  const { data: now = order } = useLiveOrder(order.order_id);
  const isCancelled = now.status === "CANCELLED";
  return (
    <Link
      to={`/orders/${now.order_id}`}
      className="mb-5 flex items-center gap-4 rounded-3xl bg-leaf-800 px-5 py-3 text-white shadow-card transition hover:bg-leaf-700"
    >
      {!isCancelled && (
        <span className="flex size-11 shrink-0 items-center justify-center rounded-full bg-turmeric-400 text-leaf-900 sm:hidden">
          <Bike aria-hidden />
        </span>
      )}
      <span className="min-w-0 flex-1 leading-tight">
        <strong className="block font-display text-lg">{headline(now)}</strong>
        <span className="text-sm text-leaf-200">{stageOf(now)}</span>
      </span>
      {!isCancelled && (
        <span className="w-1/2 max-w-xs max-sm:hidden">
          <Road order={now} />
        </span>
      )}
      <ChevronRight className="shrink-0 text-leaf-300" aria-hidden />
    </Link>
  );
}
