import { useMutation } from "@tanstack/react-query";
import { ArrowLeft, Check, MapPin } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router";

import { ApiError, call } from "../api/client";
import { queries, showCart, showOrder, useCart, usePeople } from "../api/queries";
import type { Order, Refilled } from "../api/types";
import { Photo } from "../art/Photo";
import { IN_TURN, useOrderAgain } from "../cart/change";
import { OrderCity } from "../city/OrderCity";
import { isOver, useLiveOrder } from "../orders/live";
import { Places } from "../together/Places";
import { AskFirst } from "../ui/AskFirst";
import { Button } from "../ui/Button";
import { headline, rupees, stageOf, STATUS, when } from "../ui/format";
import { VegMark } from "../ui/marks";
import { say } from "../ui/notice";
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
        className="mb-3 inline-flex items-center gap-1 py-1 font-semibold text-brand hover:underline"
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

function Details({ order }: { order: Order }) {
  return (
    <>
      <header
        className={`rounded-3xl p-6 text-white shadow-card sm:p-8 ${order.status === "CANCELLED" ? "bg-onyx" : "bg-leaf-800"}`}
      >
        <p className="text-sm text-white/80">
          Order {order.order_id}. {when(order.placed_at)}.
        </p>
        <h1 className="mt-1 text-3xl font-bold sm:text-4xl">{headline(order)}</h1>
        <p role="status" className="mt-1 mb-6 text-lg text-white/90">
          {stageOf(order)}
        </p>
        {order.status !== "CANCELLED" && <OrderCity key={order.order_id} order={order} />}
      </header>

      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        <section aria-label="Progress" className="rounded-3xl bg-surface p-6 shadow-card">
          <Timeline order={order} />
          {order.can_cancel && (
            <div className="mt-6 grid gap-3 sm:grid-cols-2">
              <ChangeOrder order={order} />
              <CancelOrder order={order} />
            </div>
          )}
        </section>
        <section aria-label="What you ordered" className="rounded-3xl bg-surface p-6 shadow-card">
          <Link
            viewTransition
            to={`/restaurants/${order.restaurant_id}`}
            className="font-display text-xl font-bold hover:underline"
          >
            {order.restaurant_name}
          </Link>
          <ul className="mt-3 space-y-1.5">
            {order.items.map((line) => (
              <li key={line.dish_id} className="flex items-start gap-2">
                <Photo name={line.name} className="size-10 shrink-0 rounded-lg" />
                <span className="flex-1 leading-snug">
                  <VegMark type={line.veg_type} className="mr-1.5 inline size-3.5 align-[-2px]" />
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
          {isOver(order) && <Again order={order} />}
        </section>
      </div>
      <WhoGetsWhat order={order} />
      {!isOver(order) && (
        <p className="mt-4 text-center text-sm text-muted">
          This page follows your order by itself. Twiggy is a demo, so its clock runs faster.
        </p>
      )}
    </>
  );
}

/** Only of an order that friends had a part in. */
function WhoGetsWhat({ order }: { order: Order }) {
  const { data: people } = usePeople(order.order_id);
  if (!people?.length) return null;
  return (
    <section
      aria-labelledby="who-gets-what"
      className="mt-4 overflow-hidden rounded-3xl bg-leaf-900 px-4 pt-6 pb-3 text-white shadow-card sm:px-7"
    >
      <h2 id="who-gets-what" className="mb-2 text-xl font-bold">
        Who gets what
      </h2>
      <Places people={people} isOpen={false} />
    </section>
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
            className={`z-10 flex size-6 shrink-0 items-center justify-center rounded-full ${step.reached ? "bg-leaf-600 text-white" : "border-2 border-line bg-surface"} ${isNow && !isOver(order) ? "ring-4 ring-tint-strong" : ""}`}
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
  const cancel = useMutation({
    mutationFn: () => call<Order>("POST", `/api/orders/${order.order_id}/cancel`),
    onSuccess: showOrder,
  });
  return (
    <AskFirst
      name="Cancel order"
      look="danger"
      title="Cancel this order?"
      text={`${order.restaurant_name} will stop cooking it. This can't be undone.`}
      yes="Yes, cancel it"
      no="Keep it"
      action={cancel}
    />
  );
}

/** Nobody can change what is being cooked. So this cancels it, and the cart has its dishes again. */
function ChangeOrder({ order }: { order: Order }) {
  const goTo = useNavigate();
  const { data: cart } = useCart();
  const change = useMutation({
    scope: IN_TURN,
    mutationFn: () =>
      call<Refilled>("POST", `/api/orders/${order.order_id}/change`, { start_new_cart: true }),
    onSuccess: (refilled) => {
      showCart(refilled.cart);
      void queries.invalidateQueries({ queryKey: ["order", order.order_id] });
      void queries.invalidateQueries({ queryKey: ["orders"] });
      say(refilled.left_out.join(" ") || "Back in your cart. Change it, then order again.");
      void goTo("/cart");
    },
  });
  return (
    <AskFirst
      name="Change it"
      look="line"
      title="Change this order?"
      text={
        <>
          {order.restaurant_name} stops cooking it, and everything goes back into your cart. There
          you can change it and order again.
          {!!cart?.items.length && " What is in your cart now makes room for it."}
        </>
      }
      yes="Yes, change it"
      no="Leave it as it is"
      action={change}
    />
  );
}

function Again({ order }: { order: Order }) {
  const again = useOrderAgain();
  return (
    <Button
      look="main"
      className="mt-5 w-full"
      busy={again.isPending}
      onClick={() => again.mutate({ order, start_new_cart: false })}
    >
      Order again
    </Button>
  );
}
