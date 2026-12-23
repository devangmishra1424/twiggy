import { ChevronRight } from "lucide-react";
import { Link } from "react-router";

import { useOrders } from "../api/queries";
import type { Order } from "../api/types";
import { DishArt } from "../art/DishArt";
import { isOver } from "../orders/live";
import { count, rupees, STATUS, when } from "../ui/format";
import { Empty, Loading, Problem } from "../ui/States";
import { useTitle } from "../ui/useTitle";

export function Orders() {
  const { data: orders, error, refetch } = useOrders();
  useTitle("Your orders");
  return (
    <div className="mx-auto max-w-3xl">
      <h1 className="mb-5 text-3xl font-bold sm:text-4xl">Your orders</h1>
      {!orders ? (
        error ? (
          <Problem error={error} onRetry={refetch} />
        ) : (
          <Loading>
            {[1, 2, 3].map((n) => (
              <div key={n} className="loading mb-3 h-24" />
            ))}
          </Loading>
        )
      ) : orders.length === 0 ? (
        <Empty
          title="No orders yet"
          text="Find something yourself, or ask Genie for it."
          art={<DishArt name="Veg Thali" className="w-40" />}
        >
          <Link
            to="/"
            className="rounded-full bg-turmeric-400 px-5 py-2.5 font-semibold shadow-card hover:bg-turmeric-300"
          >
            Find food
          </Link>
        </Empty>
      ) : (
        <ul className="space-y-3">
          {orders.map((order) => (
            <li key={order.order_id}>
              <OrderRow order={order} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

const OrderRow = ({ order }: { order: Order }) => (
  <Link
    to={`/orders/${order.order_id}`}
    className="flex items-center gap-4 rounded-3xl bg-white p-4 shadow-card transition hover:shadow-lift"
  >
    <DishArt name={order.items[0]?.name ?? ""} className="size-16 shrink-0" />
    <div className="min-w-0 flex-1">
      <p className="flex items-baseline justify-between gap-3">
        <strong className="text-lg leading-tight">{order.restaurant_name}</strong>
        <strong className="font-display text-lg tabular-nums">{rupees(order.total)}</strong>
      </p>
      <p className="truncate text-muted">
        {order.items.map((line) => `${line.quantity} x ${line.name}`).join(", ")}
      </p>
      <p className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted">
        <span
          className={`rounded-full px-2.5 font-semibold ${isOver(order) ? "bg-leaf-50" : "bg-turmeric-100 text-turmeric-800"}`}
        >
          {STATUS[order.status]}
          {!isOver(order) && `, ${count(order.minutes_left, "minute")} left`}
        </span>
        {when(order.placed_at)}
      </p>
    </div>
    <ChevronRight className="shrink-0 text-muted max-sm:hidden" aria-hidden />
  </Link>
);
