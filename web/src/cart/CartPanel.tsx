import {
  ChevronDown,
  ChevronUp,
  Plus,
  ShoppingBag,
  Trash2,
  UserRound,
  UsersRound,
} from "lucide-react";
import { useRef, useState } from "react";
import { Link, useMatch } from "react-router";

import { useCart, useTogether } from "../api/queries";
import type { Cart, CartLine, Person, Together } from "../api/types";
import { Photo } from "../art/Photo";
import { DishLink } from "../dishes/DishLink";
import { ForWhom } from "../together/ForWhom";
import { useShare } from "../together/share";
import { Strip } from "../together/Strip";
import { Button } from "../ui/Button";
import { count, listed, rupees } from "../ui/format";
import { VegMark } from "../ui/marks";
import { Problem } from "../ui/States";
import { AddToCart } from "./AddToCart";
import { reviewing, useCartChange } from "./change";

interface Props {
  /** Beside another page, where it has less room and needs a heading. */
  isAside?: boolean;
  /** Under Genie there is only room for the gist, until it is opened. */
  isBrief?: boolean;
  onShow?: () => void;
  onHide?: () => void;
}

/** The same cart that Genie and every MCP client work on. */
export function CartPanel({ isAside = false, isBrief = false, onShow, onHide }: Props) {
  const { data: cart, error, refetch } = useCart();
  const together = useTogether();
  const share = useShare();
  // A restaurant's page has a button of its own for this, which shares that menu.
  const isAtRestaurant = useMatch("/restaurants/:id") !== null;
  const change = useCartChange();
  const [emptied, setEmptied] = useState<CartLine[]>([]);
  if (emptied.length > 0 && cart?.items.length) setEmptied([]); // there is something new in it
  // The button that is pressed goes away, and the focus must not go with it.
  const panel = useRef<HTMLElement>(null);

  function empty(lines: CartLine[]) {
    panel.current?.focus();
    for (const { dish_id } of lines)
      change({ dish_id, quantity: 0 }, { onSuccess: () => setEmptied(lines) }); // after the last one
  }
  function undo() {
    panel.current?.focus();
    for (const { dish_id, quantity } of emptied) change({ dish_id, quantity });
  }

  return (
    <section
      ref={panel}
      tabIndex={-1}
      aria-label="Your cart"
      data-cart
      className="flex min-h-0 flex-col overflow-hidden rounded-3xl bg-surface shadow-card"
    >
      {!cart ? (
        error ? (
          <Problem error={error} onRetry={refetch} />
        ) : (
          <div className="loading m-4 h-6" />
        )
      ) : cart.items.length === 0 ? (
        <>
          <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 py-3 pr-3 pl-5 text-muted">
            <p className="flex items-center gap-3">
              <ShoppingBag className="size-5 text-leaf-600" aria-hidden />
              Your cart is empty.
            </p>
            <span className="flex flex-wrap items-center gap-1">
              {emptied.length > 0 && (
                <button
                  type="button"
                  onClick={undo}
                  className="rounded-full px-3 py-2 font-semibold text-brand underline underline-offset-2 hover:bg-tint"
                >
                  Undo
                </button>
              )}
              {!together && !isAtRestaurant && <Gather share={share} />}
            </span>
          </div>
          {together && (
            <div className="-mt-3 mb-3 flex flex-col">
              <Strip together={together} />
            </div>
          )}
        </>
      ) : isBrief ? (
        <Brief cart={cart} together={together} onShow={onShow!} />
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
                  viewTransition
                  to={`/restaurants/${cart.restaurant_id}`}
                  className="inline-flex items-center gap-1 text-sm font-semibold text-brand hover:underline"
                >
                  <Plus className="size-3.5" aria-hidden />
                  Add more
                </Link>
                {!together && (
                  <button
                    type="button"
                    aria-disabled={share.isPending}
                    onClick={() => share.isPending || share.mutate(undefined)}
                    className="inline-flex items-center gap-1 text-sm font-semibold text-brand hover:underline aria-disabled:opacity-60"
                  >
                    <UsersRound className="size-3.5" aria-hidden />
                    Order together
                  </button>
                )}
              </p>
            </div>
            <button
              type="button"
              aria-label="Empty the cart"
              title="Empty the cart"
              onClick={() => empty(cart.items)}
              className="rounded-full p-2 text-muted hover:bg-alert hover:text-danger"
            >
              <Trash2 className="size-4" aria-hidden />
            </button>
            {onHide && (
              <button
                type="button"
                aria-label="Hide the cart"
                title="Hide the cart"
                onClick={onHide}
                className="rounded-full p-2 text-muted hover:bg-tint"
              >
                <ChevronDown className="size-4" aria-hidden />
              </button>
            )}
          </header>
          {together && <Strip together={together} />}
          <Lines cart={cart} people={together?.people} />
          <Total cart={cart} />
        </>
      )}
    </section>
  );
}

/** A table with two free seats: a shared order can start before anything is in the cart. */
function Gather({ share }: { share: ReturnType<typeof useShare> }) {
  return (
    <button
      type="button"
      aria-disabled={share.isPending}
      onClick={() => share.isPending || share.mutate(undefined)}
      className="flex items-center gap-2 rounded-full py-1 pr-3 pl-1 font-semibold text-brand transition hover:bg-tint aria-disabled:opacity-60"
    >
      <span className="flex -space-x-1" aria-hidden>
        <span className="relative flex size-7 items-center justify-center rounded-full bg-leaf-600 text-white ring-2 ring-surface">
          <UserRound className="size-4" />
        </span>
        {[0, 1].map((seat) => (
          <span
            key={seat}
            className="flex size-7 items-center justify-center rounded-full border-2 border-dashed border-leaf-500 bg-surface"
          >
            <Plus className="size-3.5" />
          </span>
        ))}
      </span>
      Order together
    </button>
  );
}

interface BriefProps {
  cart: Cart;
  together?: Together | null;
  onShow: () => void;
}

/** What is in the cart, what it costs, and the way on. */
function Brief({ cart, together, onShow }: BriefProps) {
  const names = cart.items
    .map(({ name, quantity }) => (quantity > 1 ? `${quantity} x ${name}` : name))
    .join(", ");
  const portions = cart.items.reduce((sum, line) => sum + line.quantity, 0);
  return (
    <>
      {together && <Strip together={together} />}
      <div className="flex items-center gap-2 p-2">
        <button
          type="button"
          onClick={onShow}
          aria-expanded={false}
          className="flex min-w-0 flex-1 items-center gap-3 rounded-2xl p-1.5 text-left hover:bg-wash"
        >
          <span className="flex shrink-0 -space-x-4">
            {cart.items.slice(0, 2).map((line) => (
              <Photo
                key={line.dish_id}
                name={line.name}
                className="size-10 rounded-full ring-2 ring-surface"
              />
            ))}
          </span>
          <span className="min-w-0 flex-1 leading-tight">
            <span className="sr-only">Show your cart: </span>
            <span className="block truncate text-sm font-semibold">{names}</span>
            <span className="block truncate text-sm text-muted tabular-nums">
              <strong className="text-ink">{rupees(cart.total)}</strong>,{" "}
              {count(portions, "portion")}
            </span>
          </span>
          <ChevronUp className="size-5 shrink-0 text-muted" aria-hidden />
        </button>
        <Button
          look="main"
          className="shrink-0 !px-4"
          onClick={() => reviewing.set({ leftOut: [] })}
        >
          Review order
        </Button>
      </div>
      {cart.note && (
        <p className="mx-2 mb-2 line-clamp-2 rounded-xl bg-warm px-3 py-1.5 text-sm leading-snug text-on-warm">
          {cart.note}
        </p>
      )}
    </>
  );
}

const Lines = ({ cart, people }: { cart: Cart; people?: Person[] }) => (
  <ul className="min-h-0 flex-1 divide-y divide-line overflow-y-auto overscroll-contain px-5 [@container(height<31rem)]:hidden">
    {cart.items.map((line) => (
      <li key={line.dish_id} className="flex items-center gap-3 py-2">
        <Photo name={line.name} className="size-12 shrink-0 rounded-xl" />
        <div className="min-w-0 flex-1 leading-tight">
          <VegMark type={line.veg_type} className="mr-1.5 inline size-3.5 align-[-2px]" />
          <DishLink id={line.dish_id} className="font-semibold underline-offset-2 hover:underline">
            {line.name}
          </DishLink>
          <ForWhom dishId={line.dish_id} people={people} />
          <p className="text-sm text-muted tabular-nums">{rupees(line.line_total)}</p>
        </div>
        <AddToCart dish={line} size="small" />
      </li>
    ))}
  </ul>
);

/** How much of the usual budget is taken, and what goes beyond it. That is said in the note above. */
function BudgetLine({ total, budget }: { total: number; budget: number }) {
  const isOver = total > budget;
  const taken = isOver ? budget / total : total / budget;
  return (
    <div className="mb-2">
      <div
        aria-hidden
        className={`flex h-1.5 gap-0.5 overflow-hidden rounded-full ${isOver ? "" : "bg-tint-strong"}`}
      >
        <span
          className="bg-leaf-600 transition-[width] duration-300"
          style={{ width: `${100 * taken}%` }}
        />
        {isOver && <span className="flex-1 bg-turmeric-500" />}
      </div>
      {!isOver && (
        <p className="mt-1 text-sm leading-tight text-muted">
          {rupees(budget - total)} left of your usual {rupees(budget)}
        </p>
      )}
    </div>
  );
}

function Total({ cart }: { cart: Cart }) {
  const portions = cart.items.reduce((sum, line) => sum + line.quantity, 0);
  return (
    <footer className="border-t border-dashed border-leaf-300 bg-wash px-5 py-3">
      {cart.note && (
        <p className="mb-2 rounded-xl bg-warm px-3 py-1.5 text-sm leading-snug text-on-warm">
          {cart.note}
        </p>
      )}
      {cart.budget && <BudgetLine total={cart.total} budget={cart.budget} />}
      <div className="flex items-center justify-between gap-4">
        <div>
          <strong className="font-display text-2xl leading-7 tabular-nums">
            {rupees(cart.total)}
          </strong>
          <p className="text-sm leading-tight text-muted">
            {count(portions, "portion")}, about {cart.eta_minutes} min
          </p>
        </div>
        <Button look="main" onClick={() => reviewing.set({ leftOut: [] })}>
          Review order
        </Button>
      </div>
      <p className="mt-1.5 text-sm leading-snug text-muted">
        {cart.contains.length > 0 ? `Contains ${listed(cart.contains)}` : "No listed allergens"}
      </p>
    </footer>
  );
}
