import { Minus, Plus } from "lucide-react";
import { useRef } from "react";

import { MOST_PORTIONS, useCartChange, useQuantity } from "./change";

interface Props {
  dish: { dish_id: string; name: string };
  size?: "normal" | "small";
}

/** "Add", and once the dish is in the cart, fewer and more. */
export function AddToCart({ dish, size = "normal" }: Props) {
  const quantity = useQuantity(dish.dish_id);
  const change = useCartChange();
  const add = useRef<HTMLButtonElement>(null);
  const set = (next: number) => change({ dish_id: dish.dish_id, quantity: next });
  const button = `flex items-center justify-center rounded-full transition active:scale-95 disabled:opacity-40 ${size === "small" ? "size-9" : "size-11"}`;

  return (
    <div
      role="group"
      aria-label={`${dish.name} in your cart`}
      className={`inline-flex items-center rounded-full font-semibold transition ${quantity ? "bg-leaf-600 text-white" : ""}`}
    >
      {quantity > 0 && (
        <>
          <button
            type="button"
            aria-label={quantity === 1 ? `Remove ${dish.name}` : `One less ${dish.name}`}
            className={`${button} hover:bg-leaf-700`}
            onClick={() => {
              if (quantity === 1) add.current?.focus(); // this button is about to go away
              set(quantity - 1);
            }}
          >
            <Minus className="size-4" aria-hidden />
          </button>
          <output className="min-w-5 text-center tabular-nums">{quantity}</output>
        </>
      )}
      <button
        ref={add}
        type="button"
        aria-label={quantity ? `One more ${dish.name}` : `Add ${dish.name}`}
        disabled={quantity >= MOST_PORTIONS}
        className={
          quantity
            ? `${button} hover:bg-leaf-700`
            : "inline-flex min-h-11 items-center gap-1.5 rounded-full border border-leaf-600 bg-white px-4 text-leaf-700 transition hover:bg-leaf-600 hover:text-white active:scale-95"
        }
        onClick={() => set(quantity + 1)}
      >
        <Plus className="size-4" aria-hidden />
        {!quantity && "Add"}
      </button>
    </div>
  );
}
