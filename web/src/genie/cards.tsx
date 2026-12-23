/** What Genie shows with its words. It all comes straight from the tools, never from a model. */

import { Clock, Plus } from "lucide-react";
import { Link } from "react-router";

import { useCart } from "../api/queries";
import type { CardDish, Order, Preview } from "../api/types";
import { DishArt } from "../art/DishArt";
import { Receipt } from "../cart/ReviewOrder";
import { isWarning } from "../dishes/DishCard";
import { DishLink } from "../dishes/DishLink";
import { isOver, useLiveOrder } from "../orders/live";
import { Road } from "../orders/Road";
import { Button } from "../ui/Button";
import { count, rupees, stageOf } from "../ui/format";
import { Spice, VegMark } from "../ui/marks";
import { ask } from "./chat";

interface DishesProps {
  dishes: CardDish[];
  /** Only the newest cards can be chosen from. Genie has moved on from the others. */
  canChoose: boolean;
}

export const DishChoices = ({ dishes, canChoose }: DishesProps) => (
  <ol className="space-y-2">
    {dishes.map((dish, i) => {
      const isOnlyOne = dishes.filter(({ name }) => name === dish.name).length === 1;
      return (
        <li
          key={dish.dish_id}
          className="flex animate-rise items-center gap-3 rounded-2xl bg-white p-2.5 text-ink"
        >
          <DishArt name={dish.name} className="size-14 shrink-0" />
          <div className="min-w-0 flex-1 leading-tight">
            <p className="flex items-start gap-1.5 font-semibold">
              <VegMark type={dish.veg_type} className="mt-0.5 size-3.5" />
              <span>
                <span className="text-muted">{i + 1}.</span>{" "}
                <DishLink id={dish.dish_id} className="underline-offset-2 hover:underline">
                  {dish.name}
                </DishLink>
              </span>
            </p>
            <Link
              to={`/restaurants/${dish.restaurant_id}`}
              className="block truncate text-sm text-muted hover:underline"
            >
              {dish.restaurant_name}
            </Link>
            <p className="flex flex-wrap items-center gap-x-2.5 text-sm text-muted">
              <strong className="text-ink">{rupees(dish.price)}</strong>
              <span className="inline-flex items-center gap-1">
                <Clock className="size-3.5" aria-hidden />
                {dish.eta_minutes} min
              </span>
              <Spice level={dish.spice_level} />
            </p>
            {dish.why?.[0] && (
              <p
                className={`text-sm font-semibold ${isWarning(dish.why[0]) ? "" : "text-leaf-700"}`}
              >
                {dish.why[0]}
              </p>
            )}
          </div>
          {canChoose && (
            <button
              type="button"
              aria-label={`Choose ${dish.name} from ${dish.restaurant_name}`}
              onClick={() => ask(isOnlyOne ? dish.name : `Option ${i + 1}`)}
              className="flex size-10 shrink-0 items-center justify-center rounded-full bg-turmeric-400 transition hover:bg-turmeric-300 active:scale-95"
            >
              <Plus className="size-5" aria-hidden />
            </button>
          )}
        </li>
      );
    })}
  </ol>
);

/** The buttons only say yes or no for the person. The server reads the word and decides. */
export const PreviewCard = ({ preview, canAnswer }: { preview: Preview; canAnswer: boolean }) => (
  <div className="animate-rise rounded-2xl bg-white p-4 text-ink">
    <Receipt preview={preview} />
    <p className="mt-3 font-semibold">
      {preview.is_second_check
        ? "This is a big order, so I ask twice. Are you sure?"
        : "Shall I place this order?"}
    </p>
    {canAnswer && (
      <div className="mt-3 flex flex-wrap gap-2">
        <Button look="main" className="flex-1" onClick={() => ask("Yes")}>
          Yes, order for {rupees(preview.total)}
        </Button>
        <Button onClick={() => ask("Not now")}>Not now</Button>
      </div>
    )}
    {canAnswer && !preview.is_second_check && <QuickChanges />}
  </div>
);

/** What people most often want to change. Each button says it for them. */
function QuickChanges() {
  const { data: cart } = useCart();
  if (!cart?.items.length) return null;
  const only = cart.items.length === 1 ? cart.items[0]! : null;
  const changes = [
    only?.quantity === 1 && "Make it two",
    cart.items.some((line) => line.spice_level > 1) && "Make it less spicy",
    (only || cart.over_budget_by > 0) && "Something cheaper",
    only && "Something else",
  ].filter((change) => typeof change === "string");
  return (
    <div
      role="group"
      aria-label="Change the order"
      className="mt-4 flex flex-wrap gap-2 border-t border-line pt-3"
    >
      {changes.map((change) => (
        <button
          key={change}
          type="button"
          onClick={() => ask(change)}
          className="min-h-9 rounded-full border border-line px-3.5 text-sm font-semibold text-leaf-700 transition hover:border-leaf-500 hover:bg-leaf-50 active:scale-95"
        >
          {change}
        </button>
      ))}
    </div>
  );
}

export const OrderCard = ({ order }: { order: Order }) => {
  const { data: now = order } = useLiveOrder(order.order_id);
  return (
    <Link
      to={`/orders/${now.order_id}`}
      className="block animate-rise rounded-2xl bg-leaf-800 p-4 transition hover:bg-leaf-700"
    >
      <p className="flex items-baseline justify-between gap-3">
        <strong>{now.order_id}</strong>
        <span className="text-sm">{rupees(now.total)}</span>
      </p>
      <p className="mb-3 text-sm text-leaf-200">
        {stageOf(now)}
        {!isOver(now) && `, about ${count(now.minutes_left, "minute")} to go`}
      </p>
      {now.status !== "CANCELLED" && <Road order={now} />}
    </Link>
  );
};
