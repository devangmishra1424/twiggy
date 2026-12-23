import { useMutation } from "@tanstack/react-query";
import { ArrowLeft, Check, MapPin } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router";

import { ApiError, call } from "../api/client";
import { showOrder } from "../api/queries";
import type { Order } from "../api/types";
import { isOver, useLiveOrder } from "../orders/live";
import { Road } from "../orders/Road";
import { Button } from "../ui/Button";
import { Dialog } from "../ui/Dialog";
import { count, rupees, stageOf, STATUS, when } from "../ui/format";
import { VegMark } from "../ui/marks";
import { Empty, Loading, Problem } from "../ui/States";
import { useTitle } from "../ui/useTitle";

export function OrderPage() {
  const { id = "" } = useParams();
  const { data: order, error, refetch } = useLiveOrder(id);
  useTitle(order ? headline(order) : "Your order"); // so the tab says how long it still takes

  return (
    <div className="mx-auto max-w-3xl">
      <Link
        to="/orders"
        className="mb-3 inline-flex items-center gap-1 py-1 font-semibold text-leaf-700 hover:underline"
      >
        <ArrowLeft className="size-4" aria-hidden /> All orders
      </Link>
      {order ? (
        <Details order={order} />
      ) : error instanceof ApiError && !error.isTemporary ? (
        <Empty heading="h1" title="There is no such order" text={error.message} />
      ) : error ? (
        <Problem error={error} onRetry={refetch} />
      ) : (
        <Loading>
          <div className="loading mb-4 h-52" />
          <div className="loading h-64" />
        </Loading>
      )}
    </div>
  );
}

function headline({ status, minutes_left }: Order) {
  if (status === "DELIVERED") return "Enjoy your meal!";
  if (status === "CANCELLED") return "This order was cancelled";
  return minutes_left > 0 ? `About ${count(minutes_left, "minute")} to go` : "Any moment now";
}

function Details({ order }: { order: Order }) {
  return (
    <>
      <header
        className={`rounded-3xl p-6 text-white shadow-card sm:p-8 ${order.status === "CANCELLED" ? "bg-ink" : "bg-leaf-800"}`}
      >
        <p className="text-sm text-white/80">
          Order {order.order_id}. {when(order.placed_at)}.
        </p>
        <h1 className="mt-1 text-3xl font-bold sm:text-4xl">{headline(order)}</h1>
        <p role="status" className="mt-1 mb-6 text-lg text-white/90">
          {stageOf(order)}
        </p>
        {order.status !== "CANCELLED" && <Road order={order} />}
      </header>

      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        <section aria-label="Progress" className="rounded-3xl bg-white p-6 shadow-card">
          <Timeline order={order} />
          {order.can_cancel && <CancelOrder order={order} />}
        </section>
        <section aria-label="What you ordered" className="rounded-3xl bg-white p-6 shadow-card">
          <Link
            to={`/restaurants/${order.restaurant_id}`}
            className="font-display text-xl font-bold hover:underline"
          >
            {order.restaurant_name}
          </Link>
          <ul className="mt-3 space-y-1.5">
            {order.items.map((line) => (
              <li key={line.dish_id} className="flex items-start gap-2">
                <VegMark type={line.veg_type} className="mt-1 size-3.5" />
                <span className="flex-1 leading-snug">
                  {line.quantity} x {line.name}
                </span>
                <span className="tabular-nums">{rupees(line.line_total)}</span>
              </li>
            ))}
          </ul>
          <p className="my-3 flex items-baseline justify-between border-t border-dashed border-leaf-300 pt-3">
            <span>Total</span>
            <strong className="font-display text-xl tabular-nums">{rupees(order.total)}</strong>
          </p>
          <p className="flex gap-2 text-sm wrap-anywhere text-muted">
            <MapPin className="mt-0.5 size-4 shrink-0" aria-hidden />
            {order.delivery_address}
          </p>
        </section>
      </div>
      {!isOver(order) && (
        <p className="mt-4 text-center text-sm text-muted">
          This page follows your order by itself. Twiggy is a demo, so its clock runs faster.
        </p>
      )}
    </>
  );
}

const Timeline = ({ order }: { order: Order }) => (
  <ol>
    {order.timeline.map((step, i) => {
      const isNow = step.status === order.status;
      const isLast = i === order.timeline.length - 1;
      return (
        <li
          key={step.status}
          aria-current={isNow ? "step" : undefined}
          className="relative flex gap-3 pb-5 last:pb-0"
        >
          {!isLast && (
            <span
              className={`absolute top-6 bottom-0 left-3 w-0.5 -translate-x-1/2 ${order.timeline[i + 1]!.reached ? "bg-leaf-600" : "bg-line"}`}
            />
          )}
          <span
            className={`z-10 flex size-6 shrink-0 items-center justify-center rounded-full ${step.reached ? "bg-leaf-600 text-white" : "border-2 border-line bg-white"} ${isNow && !isOver(order) ? "ring-4 ring-leaf-200" : ""}`}
          >
            {step.reached && <Check className="size-4" aria-hidden />}
          </span>
          <span className={step.reached ? (isNow ? "font-bold" : "") : "text-muted"}>
            {STATUS[step.status]}
            <span className="sr-only">{step.reached ? "" : ", not yet"}</span>
          </span>
        </li>
      );
    })}
  </ol>
);

function CancelOrder({ order }: { order: Order }) {
  const [isAsking, setAsking] = useState(false);
  const cancel = useMutation({
    mutationFn: () => call<Order>("POST", `/api/orders/${order.order_id}/cancel`),
    onSuccess: showOrder,
  });
  return (
    <>
      <Button look="danger" className="mt-5 w-full" onClick={() => setAsking(true)}>
        Cancel order
      </Button>
      {isAsking && (
        <Dialog
          title="Cancel this order?"
          onClose={() => setAsking(false)}
          actions={
            <>
              <Button look="danger" busy={cancel.isPending} onClick={() => cancel.mutate()}>
                Yes, cancel it
              </Button>
              <Button onClick={() => setAsking(false)}>Keep it</Button>
            </>
          }
        >
          {cancel.error ? (
            <p role="alert" className="text-chilli-600">
              {cancel.error.message}
            </p>
          ) : (
            <p className="text-muted">
              {order.restaurant_name} will stop cooking it. This can't be undone.
            </p>
          )}
        </Dialog>
      )}
    </>
  );
}
