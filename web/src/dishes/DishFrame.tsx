import { Clock } from "lucide-react";
import type { ReactNode } from "react";

import type { CatalogueDish } from "../api/types";
import { Photo } from "../art/Photo";
import { listed, rupees } from "../ui/format";
import { Rating, Spice, VegMark } from "../ui/marks";

/** "₹40 over the usual budget" is no reason to take it. */
export const isWarning = (why: string) => why.includes(" over ");

/** The first reason that is not just as true for everything on the same menu. */
export const ownReason = (dish: CatalogueDish) =>
  dish.why.find((one) => !/^(You order|Good for) /.test(one));

interface Props {
  dish: CatalogueDish;
  /** Why it can't be ordered, if it can't. */
  problem?: ReactNode;
  isGrey: boolean;
  why?: string;
  /** Its name, perhaps as a link, and what stands under it. */
  name: ReactNode;
  place?: ReactNode;
  /** The button to add it, which stands on the edge of the photo. */
  children?: ReactNode;
  /** More about it, below the price. */
  more?: ReactNode;
}

/** What every card of a dish looks like: its photo on top, or on a phone beside it. */
export const DishFrame = ({ dish, problem, isGrey, why, name, place, children, more }: Props) => (
  <article
    aria-label={`${dish.name}, ${rupees(dish.price)}`} // a menu can have the same name twice
    data-dish
    className="relative flex flex-row-reverse rounded-3xl bg-surface shadow-card sm:flex-col"
  >
    <div className="relative w-32 shrink-0 self-start p-2 pl-0 sm:w-full sm:self-stretch sm:p-0">
      <Photo
        name={dish.name}
        className={`h-32 rounded-2xl sm:h-44 sm:rounded-t-3xl sm:rounded-b-none ${isGrey ? "opacity-50 grayscale" : ""}`}
      />
      {!isGrey && why && (
        <p
          className={`absolute top-3 right-3 left-1 w-fit max-w-[calc(100%-1rem)] rounded-full px-2.5 py-0.5 text-xs leading-snug font-semibold shadow-card sm:right-auto sm:left-3 ${isWarning(why) ? "bg-turmeric-300 text-on-accent" : "bg-surface/92 text-brand-deep"}`}
        >
          {why}
        </p>
      )}
      {children && (
        <div className="relative z-10 -mt-5 flex justify-center pr-2 sm:absolute sm:right-3 sm:-bottom-5 sm:mt-0 sm:pr-0">
          {children}
        </div>
      )}
    </div>

    <div className="flex min-w-0 flex-1 flex-col gap-1 p-4 sm:pt-5">
      <h3 className="flex items-start gap-2 text-lg leading-snug font-semibold">
        <VegMark type={dish.veg_type} className="mt-0.5 size-4" />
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
          <span className="font-semibold text-danger">{problem}</span>
        ) : dish.allergens.length ? (
          `Contains ${listed(dish.allergens)}`
        ) : (
          "No listed allergens"
        )}
      </p>
      <p className="mt-auto pt-1 font-display text-xl font-bold">{rupees(dish.price)}</p>
      {more}
    </div>
  </article>
);
