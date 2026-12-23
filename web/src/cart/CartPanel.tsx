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
import { useCartChange } from "./change";
import { ReviewOrder } from "./ReviewOrder";

interface Props {
  /** The page of the cart has this heading already. */
  hasTitle?: boolean;
}

/** The same cart that Genie and every MCP client work on. */
export function CartPanel({ hasTitle = true }: Props) {
  const { data: cart, error, refetch } = useCart();
  const [isReviewing, setReviewing] = useState(false);
  const change = useCartChange();

  return (
    <section
      aria-label="Your cart"
      className="flex min-h-0 flex-col overflow-hidden rounded-3xl bg-white shadow-card"
    >
      {error ? (
        <Problem error={error} onRetry={refetch} />
      ) : !cart ? (
        <div className="loading m-4 h-16" />
      ) : cart.items.length === 0 ? (
        <p className="flex items-center gap-3 px-5 py-4 text-muted">
          <ShoppingBag className="size-5 text-leaf-600" aria-hidden />
          Your cart is empty.
        </p>
      ) : (
        <>
          <header className="flex items-start justify-between gap-3 px-5 pt-4 pb-2">
            <div className="min-w-0">
              {hasTitle && <h2 className="text-lg font-bold">Your cart</h2>}
              <p className="truncate">{cart.restaurant_name}</p>
              <Link
                to={`/restaurants/${cart.restaurant_id}`}
                className="inline-flex items-center gap-1 text-sm font-semibold text-leaf-700 hover:underline"
              >
                <Plus className="size-3.5" aria-hidden />
                Add more from here
              </Link>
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
      {isReviewing && <ReviewOrder onClose={() => setReviewing(false)} />}
    </section>
  );
}

const Lines = ({ cart }: { cart: Cart }) => (
  <ul className="min-h-0 flex-1 divide-y divide-line overflow-y-auto px-5">
    {cart.items.map((line) => (
      <li key={line.dish_id} className="flex items-center gap-3 py-2.5">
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
    <footer className="border-t border-dashed border-leaf-300 bg-leaf-50 px-5 py-4">
      {cart.note && (
        <p className="mb-3 rounded-xl bg-turmeric-100 px-3 py-2 text-sm text-turmeric-800">
          {cart.note}
        </p>
      )}
      <p className="flex items-baseline justify-between">
        <span className="text-muted">{count(portions, "portion")}</span>
        <strong className="font-display text-2xl tabular-nums">{rupees(cart.total)}</strong>
      </p>
      <p className="mb-3 text-sm text-muted">
        About {cart.eta_minutes} min.{" "}
        {cart.contains.length > 0 ? `Contains ${listed(cart.contains)}.` : "No listed allergens."}
      </p>
      <Button look="main" className="w-full" onClick={onReview}>
        Review order
      </Button>
    </footer>
  );
}
