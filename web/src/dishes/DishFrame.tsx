import { Clock } from "lucide-react";
import type { ReactNode } from "react";

import type { CatalogueDish } from "../api/types";
import { DishArt } from "../art/DishArt";
import { listed, rupees } from "../ui/format";
import { Rating, Spice, VegMark } from "../ui/marks";
import { tintOf } from "./tints";

/** "₹40 over the usual budget" is no reason to take it. */
export const isWarning = (why: string) => why.includes(" over ");

/** The first reason that is not just as true for everything on the same menu. */
export const ownReason = (dish: CatalogueDish) =>
  dish.why.find((one) => !/^(You order|Good for) /.test(one));

interface Props {
  dish: CatalogueDish;
  cuisine: string;
  /** Why it can't be ordered, if it can't. */
  problem?: ReactNode;
  isGrey: boolean;
  why?: string;
  /** Its name, perhaps as a link, and what stands under it. */
  name: ReactNode;
  place?: ReactNode;
  /** The button to add it. */
  children?: ReactNode;
}

/** What every card of a dish looks like. */
export const DishFrame = ({
  dish,
  cuisine,
  problem,
  isGrey,
  why,
  name,
  place,
  children,
}: Props) => (
  <article
    aria-label={`${dish.name}, ${rupees(dish.price)}`} // a menu can have the same name twice
    className="group relative flex flex-row-reverse overflow-hidden rounded-3xl bg-white shadow-card sm:flex-col"
  >
    <div
      className={`relative w-32 shrink-0 overflow-hidden sm:h-40 sm:w-full ${tintOf(cuisine)} ${isGrey ? "opacity-50 grayscale" : ""}`}
    >
      <DishArt
        name={dish.name}
        className="absolute top-1/2 left-1/2 w-36 -translate-1/2 transition duration-500 group-hover:rotate-6 sm:w-44"
      />
      {!isGrey && why && (
        <p
          className={`absolute inset-x-0 bottom-0 px-2 py-0.5 text-center text-xs leading-snug font-semibold ${isWarning(why) ? "bg-turmeric-300" : "bg-white/85 text-leaf-700"}`}
        >
          {why}
        </p>
      )}
    </div>

    <div className="flex min-w-0 flex-1 flex-col gap-1 p-4">
      <h3 className="flex items-start gap-2 text-lg leading-snug font-semibold">
        <VegMark type={dish.veg_type} className="mt-1 size-4" />
        {name}
      </h3>
      {place}
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted">
        <Rating value={dish.rating} />
        <span className="inline-flex items-center gap-1">
          <Clock className="size-3.5" aria-hidden />
          {dish.eta_minutes} min
        </span>
        <Spice level={dish.spice_level} />
      </div>
      <p className="text-sm text-muted">
        {problem ? (
          <span className="font-semibold text-chilli-600">{problem}</span>
        ) : dish.allergens.length ? (
          `Contains ${listed(dish.allergens)}`
        ) : (
          "No listed allergens"
        )}
      </p>

      <div className="mt-auto flex items-center justify-between gap-2 pt-2">
        <span className="font-display text-xl font-bold">{rupees(dish.price)}</span>
        {children}
      </div>
    </div>
  </article>
);
