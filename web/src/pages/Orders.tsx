import { RotateCcw } from "lucide-react";
import { Link } from "react-router";

import { useOrders } from "../api/queries";
import type { Order } from "../api/types";
import { DishArt } from "../art/DishArt";
import { useOrderAgain } from "../cart/change";
import { isOver } from "../orders/live";
import { Button } from "../ui/Button";
import { count, inWords, rupees, STATUS, when } from "../ui/format";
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
            className="rounded-full bg-turmeric-400 px-5 py-2.5 font-semibold text-on-accent shadow-card hover:bg-turmeric-300"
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

function OrderRow({ order }: { order: Order }) {
  const again = useOrderAgain();
  return (
    <article className="relative flex items-center gap-4 rounded-3xl bg-surface p-4 shadow-card transition hover:shadow-lift">
      <DishArt name={order.items[0]?.name ?? ""} className="size-16 shrink-0 max-sm:self-start" />
      <div className="min-w-0 flex-1">
        <p className="flex items-baseline justify-between gap-3">
          <Link
            viewTransition
            to={`/orders/${order.order_id}`}
            className="text-lg leading-tight font-bold after:absolute after:inset-0 after:rounded-3xl"
          >
            {order.restaurant_name}
          </Link>
          <strong className="font-display text-lg tabular-nums">{rupees(order.total)}</strong>
        </p>
        <p className="truncate text-muted">{inWords(order.items)}</p>
        <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-2 text-sm text-muted">
          <span
            className={`rounded-full px-2.5 font-semibold ${isOver(order) ? "bg-wash" : "bg-warm text-on-warm"}`}
          >
            {STATUS[order.status]}
            {!isOver(order) && `, ${count(order.minutes_left, "minute")} left`}
          </span>
          {when(order.placed_at)}
          {isOver(order) && (
            <Button
              className="z-10 ml-auto min-h-10 px-4 max-sm:size-10 max-sm:px-0"
              busy={again.isPending}
              onClick={() => again.mutate({ order, start_new_cart: false })}
            >
              {!again.isPending && <RotateCcw className="size-5 sm:hidden" aria-hidden />}
              <span className="max-sm:sr-only">Order again</span>
            </Button>
          )}
        </div>
      </div>
    </article>
  );
}
