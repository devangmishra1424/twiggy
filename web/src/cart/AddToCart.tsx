import { Minus, Plus } from "lucide-react";
import { useRef } from "react";

import { MOST_PORTIONS, useCartChange, useQuantity } from "./change";

interface Props {
  dish: { dish_id: string; name: string };
  size?: keyof typeof ADD;
}

const ADD = {
  small: "size-9 border border-leaf-600 bg-white text-leaf-700 hover:bg-leaf-600 hover:text-white",
  normal:
    "min-h-11 px-4 border border-leaf-600 bg-white text-leaf-700 hover:bg-leaf-600 hover:text-white",
  large: "min-h-12 px-6 bg-turmeric-400 text-ink shadow-card hover:bg-turmeric-300",
};

/** "Add", and once the dish is in the cart, fewer and more. */
export function AddToCart({ dish, size = "normal" }: Props) {
  const quantity = useQuantity(dish.dish_id);
  const change = useCartChange();
  const add = useRef<HTMLButtonElement>(null);
  const words = { small: "", normal: "Add", large: "Add to cart" }[size];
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
        aria-label={quantity ? `One more ${dish.name}` : `${words || "Add"} ${dish.name}`}
        disabled={quantity >= MOST_PORTIONS}
        className={
          quantity
            ? `${button} hover:bg-leaf-700`
            : `inline-flex items-center justify-center gap-1.5 rounded-full transition active:scale-95 ${ADD[size]}`
        }
        onClick={() => set(quantity + 1)}
      >
        <Plus className="size-4" aria-hidden />
        {!quantity && words}
      </button>
    </div>
  );
}
