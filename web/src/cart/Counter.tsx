import { Minus, Plus } from "lucide-react";
import { useRef } from "react";

import { flyToCart } from "../ui/motion";

export const MOST_PORTIONS = 50;

const ADD = {
  small: "size-9 border border-leaf-600 bg-surface text-brand hover:bg-leaf-600 hover:text-white",
  normal:
    "min-h-11 px-4 border border-leaf-600 bg-surface text-brand hover:bg-leaf-600 hover:text-white",
  large: "min-h-12 px-6 bg-turmeric-400 text-on-accent shadow-card hover:bg-turmeric-300",
};
export type Size = keyof typeof ADD;

interface Props {
  dish: string;
  quantity: number;
  onChange: (quantity: number) => void;
  size?: Size;
}

/** "Add", and once there is a portion, fewer and more. */
export function Counter({ dish, quantity, onChange, size = "normal" }: Props) {
  const add = useRef<HTMLButtonElement>(null);
  const words = { small: "", normal: "Add", large: "Add to cart" }[size];
  const button = `flex items-center justify-center rounded-full transition active:scale-95 disabled:opacity-40 ${size === "small" ? "size-9" : "size-11"}`;

  return (
    <div
      role="group"
      aria-label={`Portions of ${dish}`}
      className={`inline-flex items-center rounded-full font-semibold transition ${quantity ? "bg-leaf-600 text-white" : ""}`}
    >
      {quantity > 0 && (
        <>
          <button
            type="button"
            aria-label={quantity === 1 ? `Remove ${dish}` : `One less ${dish}`}
            className={`${button} hover:bg-leaf-700`}
            onClick={() => {
              if (quantity === 1) add.current?.focus(); // this button is about to go away
              onChange(quantity - 1);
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
        aria-label={quantity ? `One more ${dish}` : `${words || "Add"} ${dish}`}
        disabled={quantity >= MOST_PORTIONS}
        className={
          quantity
            ? `${button} hover:bg-leaf-700`
            : `inline-flex items-center justify-center gap-1.5 rounded-full transition active:scale-95 ${ADD[size]}`
        }
        onClick={(event) => {
          flyToCart(event.currentTarget);
          onChange(quantity + 1);
        }}
      >
        <Plus className="size-4" aria-hidden />
        {!quantity && words}
      </button>
    </div>
  );
}
