import { Plus, ShoppingBag, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { useCart } from "../api/queries";
import type { Cart } from "../api/types";
import { Button } from "../ui/Button";
import { count, listed, rupees } from "../ui/format";
import { VegMark } from "../ui/marks";
import { Problem } from "../ui/States";
import { AddToCart } from "./AddToCart";
import { switching, useCartChange } from "./change";
import { ReviewOrder } from "./ReviewOrder";

interface Props {
  /** Beside another page, where it has less room and needs a heading. */
  isAside?: boolean;
}

/** The same cart that Genie and every MCP client work on. */
export function CartPanel({ isAside = false }: Props) {
  const { data: cart, error, refetch } = useCart();
  const [isReviewing, setReviewing] = useState(false);
  const change = useCartChange();
  const isAsking = switching.use() !== null; // which of two restaurants. One question at a time.

  return (
    <section
      aria-label="Your cart"
      className="flex min-h-0 flex-col overflow-hidden rounded-3xl bg-white shadow-card"
    >
      {!cart ? (
        error ? (
          <Problem error={error} onRetry={refetch} />
        ) : (
          <div className="loading m-4 h-6" />
        )
      ) : cart.items.length === 0 ? (
        <p className="flex items-center gap-3 px-5 py-4 text-muted">
          <ShoppingBag className="size-5 text-leaf-600" aria-hidden />
          Your cart is empty.
        </p>
      ) : (
        <>
          <header className="flex items-start gap-3 pt-3 pr-3 pl-5">
            <div className="min-w-0 flex-1 pt-0.5">
              {isAside && (
                <h2 className="text-lg font-bold">
                  <Link to="/cart" className="hover:underline">
                    Your cart
                  </Link>
                </h2>
              )}
              <p className="flex flex-wrap items-baseline gap-x-4">
                <span className={isAside ? "" : "font-display text-lg font-bold"}>
                  {cart.restaurant_name}
                </span>
                <Link
                  to={`/restaurants/${cart.restaurant_id}`}
                  className="inline-flex items-center gap-1 text-sm font-semibold text-leaf-700 hover:underline"
                >
                  <Plus className="size-3.5" aria-hidden />
                  Add more
                </Link>
              </p>
            </div>
            <button
              type="button"
              aria-label="Empty the cart"
              title="Empty the cart"
              onClick={() => {
                for (const { dish_id } of cart.items) change({ dish_id, quantity: 0 });
              }}
              className="rounded-full p-2 text-muted hover:bg-chilli-50 hover:text-chilli-600"
            >
              <Trash2 className="size-4" aria-hidden />
            </button>
          </header>
          <Lines cart={cart} />
          <Total cart={cart} onReview={() => setReviewing(true)} />
        </>
      )}
      {isReviewing && !isAsking && <ReviewOrder onClose={() => setReviewing(false)} />}
    </section>
  );
}

const Lines = ({ cart }: { cart: Cart }) => (
  <ul className="min-h-0 flex-1 divide-y divide-line overflow-y-auto px-5 [@container(height<31rem)]:hidden">
    {cart.items.map((line) => (
      <li key={line.dish_id} className="flex items-center gap-3 py-2">
        <VegMark type={line.veg_type} />
        <div className="min-w-0 flex-1 leading-tight">
          <p className="font-semibold">{line.name}</p>
          <p className="text-sm text-muted tabular-nums">{rupees(line.line_total)}</p>
        </div>
        <AddToCart dish={line} size="small" />
      </li>
    ))}
  </ul>
);

function Total({ cart, onReview }: { cart: Cart; onReview: () => void }) {
  const portions = cart.items.reduce((sum, line) => sum + line.quantity, 0);
  return (
    <footer className="border-t border-dashed border-leaf-300 bg-leaf-50 px-5 py-3">
      {cart.note && (
        <p className="mb-2 rounded-xl bg-turmeric-100 px-3 py-1.5 text-sm leading-snug text-turmeric-800">
          {cart.note}
        </p>
      )}
      <div className="flex items-center justify-between gap-4">
        <div>
          <strong className="font-display text-2xl leading-7 tabular-nums">
            {rupees(cart.total)}
          </strong>
          <p className="text-sm leading-tight text-muted">
            {count(portions, "portion")}, about {cart.eta_minutes} min
          </p>
        </div>
        <Button look="main" onClick={onReview}>
          Review order
        </Button>
      </div>
      <p className="mt-1.5 text-sm leading-snug text-muted">
        {cart.contains.length > 0 ? `Contains ${listed(cart.contains)}` : "No listed allergens"}
      </p>
    </footer>
  );
}
