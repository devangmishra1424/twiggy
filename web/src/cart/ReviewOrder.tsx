import { useMutation } from "@tanstack/react-query";
import { Check, Clock, MapPin, TriangleAlert } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router";

import { ApiError, call } from "../api/client";
import { queries, showOrder, useCart, useTogether } from "../api/queries";
import type { CartLine, Person, PlacedOrder, Preview } from "../api/types";
import { Photo } from "../art/Photo";
import { ForWhom } from "../together/ForWhom";
import { Button } from "../ui/Button";
import { Dialog } from "../ui/Dialog";
import { listed, rupees } from "../ui/format";
import { VegMark } from "../ui/marks";
import { Problem } from "../ui/States";
import { shower } from "../ui/motion";
import { IN_TURN } from "./change";

/** The same id can be sent again. */
const canRepeat = (error: Error) => !(error instanceof ApiError) || error.isTemporary;

/** Whether both have the same portions of the same dishes. */
const isSame = (one: CartLine[], other: CartLine[]) =>
  one.length === other.length &&
  one.every((line) =>
    other.some((dish) => dish.dish_id === line.dish_id && dish.quantity === line.quantity),
  );

interface Props {
  /** What a past order had, and this one can't have. */
  leftOut: string[];
  onClose: () => void;
}

/** The last look before ordering. The server makes the preview, and its id works for exactly this
 * order: another cart, address or price needs a new look and a new yes. */
export function ReviewOrder({ leftOut, onClose }: Props) {
  const goTo = useNavigate();
  const preview = useMutation({
    scope: IN_TURN,
    mutationFn: () => call<Preview>("POST", "/api/orders/preview"),
  });
  const place = useMutation({
    mutationFn: (id: string) => call<PlacedOrder>("POST", "/api/orders", { confirmation_id: id }),
    onSuccess: ({ order }) => {
      if (!order)
        preview.mutate(); // above ₹2,000 it takes a second look and a second yes
      else {
        shower(order.order_id);
        open(order.order_id, () => showOrder(order));
      }
    },
    onError: (error) => {
      if (canRepeat(error)) return;
      if (error instanceof ApiError && error.orderId)
        open(error.orderId); // it was placed already, and the reply got lost
      else preview.mutate();
    },
  });

  function open(orderId: string, before = () => {}) {
    before();
    void queries.invalidateQueries({ queryKey: ["cart"] });
    onClose();
    void goTo(`/orders/${orderId}`, { viewTransition: true });
  }

  const { mutate: look } = preview;
  useEffect(() => look(), [look]);

  const shown = preview.data;
  const isBusy = place.isPending || preview.isPending;

  // A friend can add something at this very moment. The server would refuse the old order, but
  // nobody should have to press the button to learn that. One new look for each new cart, unless it
  // is only empty because the order was placed and the reply has not arrived.
  const mayBePlaced = place.isSuccess || (place.error && canRepeat(place.error));
  const { data: cart } = useCart();
  const together = useTogether();
  const [isChanged, setChanged] = useState(false);
  const lookedAt = useRef(0);
  const isOld = cart && shown && !isBusy && !mayBePlaced && !isSame(shown.items, cart.items);
  useEffect(() => {
    if (!isOld || lookedAt.current === cart.version) return;
    lookedAt.current = cart.version;
    setChanged(true);
    look();
  }, [isOld, cart, look]);

  return (
    <Dialog
      title={shown?.is_second_check ? "Are you sure?" : "Your order"}
      onClose={onClose}
      actions={
        shown &&
        !preview.error && (
          <>
            <Button
              look="main"
              busy={isBusy}
              className="flex-1"
              onClick={() => place.mutate(shown.confirmation_id)}
            >
              {shown.is_second_check
                ? `Yes, order for ${rupees(shown.total)}`
                : `Place order for ${rupees(shown.total)}`}
            </Button>
            <Button onClick={onClose}>Not yet</Button>
          </>
        )
      }
    >
      {preview.error ? (
        <Problem error={preview.error} onRetry={() => look()} />
      ) : !shown ? (
        <div className="loading h-64" />
      ) : (
        <>
          {place.error && (
            <p role="alert" className="mb-4 rounded-xl bg-alert px-4 py-3 text-danger">
              {place.error.message}{" "}
              {canRepeat(place.error)
                ? "You can press again. It never orders twice."
                : "This is the order as it is now."}
            </p>
          )}
          {isChanged && !place.error && (
            <p role="status" className="mb-4 rounded-xl bg-tint px-4 py-3">
              Your cart has just changed. This is the order as it is now.
            </p>
          )}
          {leftOut.length > 0 && (
            <p className="mb-4 rounded-xl bg-warm px-4 py-3 text-on-warm">
              Not like last time: {leftOut.join(" ")}
            </p>
          )}
          {shown.is_second_check && (
            <p className="mb-4 flex gap-3 rounded-xl bg-warm px-4 py-3 text-on-warm">
              <TriangleAlert className="size-5 shrink-0" aria-hidden />
              This is a big order, so we ask twice. Nothing is ordered yet.
            </p>
          )}
          <Receipt preview={shown} people={together?.people} onLeave={onClose} />
        </>
      )}
    </Dialog>
  );
}

interface ReceiptProps {
  preview: Preview;
  /** Only while the cart is shared. */
  people?: Person[];
  onLeave?: () => void;
}

/** What will be ordered. Genie shows the same. */
export const Receipt = ({ preview, people, onLeave }: ReceiptProps) => (
  <div>
    <p className="mb-2 font-semibold">{preview.restaurant_name}</p>
    <ul className="space-y-1.5">
      {preview.items.map((line) => (
        <li key={line.dish_id} className="flex items-start gap-2">
          <Photo name={line.name} className="size-10 shrink-0 rounded-lg" />
          <span className="flex-1 leading-snug">
            <VegMark type={line.veg_type} className="mr-1.5 inline size-3.5 align-[-2px]" />
            {line.quantity} x {line.name}
            <ForWhom dishId={line.dish_id} people={people} />
          </span>
          <span className="tabular-nums">{rupees(line.line_total)}</span>
        </li>
      ))}
    </ul>
    <p className="my-3 flex items-baseline justify-between border-t border-dashed border-leaf-300 pt-3">
      <span>Total</span>
      <strong className="font-display text-xl tabular-nums">{rupees(preview.total)}</strong>
    </p>
    <div className="space-y-1 text-sm text-muted">
      <p className="flex gap-2 wrap-anywhere">
        <MapPin className="mt-0.5 size-4 shrink-0" aria-hidden />
        <span>
          {preview.delivery_address}{" "}
          <Link
            to="/profile"
            onClick={onLeave}
            className="font-semibold text-brand underline underline-offset-2"
          >
            Change
            <span className="sr-only"> the address</span>
          </Link>
        </span>
      </p>
      <p className="flex gap-2">
        <Clock className="mt-0.5 size-4 shrink-0" aria-hidden />
        About {preview.eta_minutes} minutes
      </p>
      <p className="flex gap-2">
        {preview.contains.length ? (
          <>
            <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
            Contains {listed(preview.contains)}
          </>
        ) : (
          <>
            <Check className="mt-0.5 size-4 shrink-0" aria-hidden />
            No listed allergens
          </>
        )}
      </p>
      {preview.over_budget_by > 0 && (
        <p className="font-semibold text-on-warm">
          {rupees(preview.over_budget_by)} over your usual budget
        </p>
      )}
    </div>
  </div>
);
