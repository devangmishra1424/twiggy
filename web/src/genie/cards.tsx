/** What Genie shows with its words. It all comes straight from the tools, never from a model. */

import { Check, Clock, Plus, QrCode } from "lucide-react";
import { Link } from "react-router";

import { useCart, useTogether } from "../api/queries";
import type { CardDish, Order, Person, PlanChoice, PlannedDish, Preview } from "../api/types";
import { DishArt } from "../art/DishArt";
import { Photo } from "../art/Photo";
import { Leaf } from "../art/Leaf";
import { isSame, reviewing } from "../cart/change";
import { Receipt } from "../cart/ReviewOrder";
import { isWarning } from "../dishes/DishFrame";
import { DishLink } from "../dishes/DishLink";
import { isOver, useLiveOrder } from "../orders/live";
import { Road } from "../orders/Road";
import { SendLink } from "../together/SendLink";
import { sharing } from "../together/share";
import { Strip } from "../together/Strip";
import { Button } from "../ui/Button";
import { Carousel } from "../ui/Carousel";
import { count, DIETS, rupees, stageOf } from "../ui/format";
import { Spice, VegMark } from "../ui/marks";
import { ask } from "./chat";

interface DishesProps {
  dishes: CardDish[];
  /** Nothing is quite what they asked for: these only come close. */
  isNear: boolean;
  /** Only the newest cards can be chosen from. Genie has moved on from the others. */
  canChoose: boolean;
  /** The order stands below them, so they make way for it. */
  order?: Preview;
}

/** What is in the order: of the newest cards in the cart, of older ones in the order below them. */
function useTaken(canChoose: boolean, order?: Preview) {
  const { data: cart } = useCart();
  return new Set(((canChoose ? cart : order)?.items ?? []).map((line) => line.dish_id));
}

/** Every dish that fits, side by side. Once one is in the order, the others stay one tap away. */
export function DishChoices({ dishes, isNear, canChoose, order }: DishesProps) {
  const taken = useTaken(canChoose, order);
  const isCompact = Boolean(order);
  const others = canChoose ? "Or take one of these instead" : "All that fit";
  const heading = isNear ? "Closest to what you asked" : isCompact && others;
  return (
    <div>
      {heading && <p className="mb-2 text-sm text-leaf-200">{heading}</p>}
      <Carousel isDark className="gap-2.5 pb-1">
        <ol className="contents">
          {dishes.map((dish, i) => {
            const isOnlyOne = dishes.filter(({ name }) => name === dish.name).length === 1;
            const isTaken = taken.has(dish.dish_id);
            const choose = canChoose && !isTaken && (
              <Choose
                what={`${dish.name} from ${dish.restaurant_name}`}
                onClick={() => ask(isOnlyOne ? dish.name : `Option ${i + 1}`)}
              />
            );
            return (
              <li
                key={dish.dish_id}
                data-dish
                className={`relative flex shrink-0 snap-start flex-col overflow-hidden rounded-2xl bg-surface text-ink ${isCompact ? "w-30" : "w-46"} ${isTaken ? "ring-3 ring-turmeric-400 ring-inset" : ""}`}
              >
                <div className="relative">
                  <Photo name={dish.name} className={isCompact ? "h-19" : "h-30"} />
                  <VegMark type={dish.veg_type} className="absolute top-2 left-2 size-4" />
                  {isTaken && <InOrder />}
                  <span className="absolute right-1.5 bottom-1.5">{choose}</span>
                </div>
                <div className="flex flex-1 flex-col gap-0.5 p-2.5 leading-tight">
                  <p className={`font-semibold ${isCompact ? "line-clamp-2 text-sm" : ""}`}>
                    <span className="text-muted">{i + 1}.</span>{" "}
                    <DishLink id={dish.dish_id} className="underline-offset-2 hover:underline">
                      {dish.name}
                    </DishLink>
                  </p>
                  {!isCompact && (
                    <Link
                      viewTransition
                      to={`/restaurants/${dish.restaurant_id}`}
                      className="truncate text-sm text-muted hover:underline"
                    >
                      {dish.restaurant_name}
                    </Link>
                  )}
                  <p className="mt-auto flex items-center justify-between gap-2 pt-1 text-sm text-muted">
                    <strong className="text-ink">{rupees(dish.price)}</strong>
                    <span className="inline-flex items-center gap-1 whitespace-nowrap">
                      <Clock className="size-3.5" aria-hidden />
                      {dish.eta_minutes} min
                    </span>
                  </p>
                  {!isCompact && (
                    <>
                      <Spice level={dish.spice_level} />
                      {dish.why?.[0] && (
                        <p
                          className={`line-clamp-2 text-sm font-semibold ${isWarning(dish.why[0]) ? "text-on-warm" : "text-brand"}`}
                        >
                          {dish.why[0]}
                        </p>
                      )}
                    </>
                  )}
                </div>
              </li>
            );
          })}
        </ol>
      </Carousel>
    </div>
  );
}

const InOrder = () => (
  <span className="absolute top-1.5 right-1.5 flex animate-pop items-center gap-1 rounded-full bg-turmeric-400 px-2 py-0.5 text-xs font-bold text-on-accent">
    <Check className="size-3" aria-hidden />
    <span>
      In <span className="sr-only">your </span>order
    </span>
  </span>
);

const Choose = ({ what, onClick }: { what: string; onClick: () => void }) => (
  <button
    type="button"
    aria-label={`Choose ${what}`}
    onClick={onClick}
    className="flex size-10 shrink-0 items-center justify-center rounded-full bg-turmeric-400 text-on-accent shadow-lift transition hover:bg-turmeric-300 active:scale-95"
  >
    <Plus className="size-5" aria-hidden />
  </button>
);

interface MealsProps {
  meals: PlanChoice[];
  canChoose: boolean;
  order?: Preview;
}

/** Whole meals for several people, each from one kitchen. */
export function MealChoices({ meals, canChoose, order }: MealsProps) {
  const { data: cart } = useCart();
  const taken = (canChoose ? cart : order)?.restaurant_id;
  return (
    <ol className="space-y-2">
      {meals.map((meal, i) => {
        const diets = new Set(meal.dishes.map((dish) => dish.picked_for));
        const isTaken = Boolean(order) && taken === meal.restaurant_id;
        return (
          <li
            key={meal.restaurant_id}
            className={`animate-rise rounded-2xl bg-surface p-2.5 text-ink ${isTaken ? "ring-3 ring-turmeric-400" : ""}`}
          >
            <div className="flex items-center gap-3">
              <OnALeaf dishes={meal.dishes} />
              <div className="min-w-0 flex-1 leading-tight">
                <p className="font-semibold">
                  <span className="text-muted">{i + 1}.</span>{" "}
                  <Link
                    viewTransition
                    to={`/restaurants/${meal.restaurant_id}`}
                    className="underline-offset-2 hover:underline"
                  >
                    {meal.restaurant_name}
                  </Link>
                </p>
                <p className="flex flex-wrap items-center gap-x-2.5 text-sm text-muted">
                  <strong className="text-ink">{rupees(meal.total)}</strong>
                  {rupees(meal.each)} each
                  <span className="inline-flex items-center gap-1">
                    <Clock className="size-3.5" aria-hidden />
                    {meal.eta_minutes} min
                  </span>
                </p>
                {(meal.best_at[0] ?? meal.why[0]) && (
                  <p className="text-sm font-semibold text-brand">
                    {meal.best_at[0] ?? meal.why[0]}
                  </p>
                )}
              </div>
              {canChoose && !isTaken && (
                <Choose
                  what={`the meal from ${meal.restaurant_name}`}
                  onClick={() => ask(`The meal from ${meal.restaurant_name}`)}
                />
              )}
            </div>
            {!order && (
              <ul className="mt-2 space-y-0.5 text-sm leading-snug">
                {meal.dishes.map((dish) => (
                  <li key={dish.dish_id} className="flex items-start gap-1.5">
                    <VegMark type={dish.veg_type} className="mt-0.5 size-3.5" />
                    <span className="min-w-0 flex-1">
                      {dish.quantity} x{" "}
                      <DishLink id={dish.dish_id} className="underline-offset-2 hover:underline">
                        {dish.name}
                      </DishLink>
                    </span>
                    {diets.size > 1 && dish.picked_for !== "nonveg" && (
                      <span className="rounded-md bg-tint px-1.5 text-brand">
                        {DIETS[dish.picked_for].name}
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </li>
        );
      })}
    </ol>
  );
}

const OnALeaf = ({ dishes }: { dishes: PlannedDish[] }) => (
  <div className="relative flex size-20 shrink-0 flex-wrap items-center justify-center overflow-hidden rounded-xl bg-leaf-900">
    <Leaf className="absolute w-56 max-w-none -rotate-12" />
    {dishes.slice(0, 4).map((dish) => (
      <DishArt key={dish.dish_id} name={dish.name} className="relative size-9" />
    ))}
  </div>
);

/** The buttons only say yes or no for the person. The server reads the word and decides. */
export function PreviewCard({ preview, canAnswer }: { preview: Preview; canAnswer: boolean }) {
  const together = useTogether();
  const { data: cart } = useCart();
  // A yes is for the cart as it was shown. Once that has changed, it needs another look.
  if (canAnswer && cart && !isSame(preview.items, cart.items))
    return <Outdated preview={preview} total={cart.items.length ? cart.total : null} />;
  return (
    <div data-preview className="animate-rise rounded-2xl bg-surface p-4 text-ink">
      <Receipt preview={preview} people={canAnswer ? together?.people : undefined} />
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
}

function Outdated({ preview, total }: { preview: Preview; total: number | null }) {
  return (
    <div data-preview className="animate-rise rounded-2xl bg-surface p-4 text-ink">
      <div className="opacity-60">
        <Receipt preview={preview} />
      </div>
      <p className="mt-3 font-semibold">Your cart has changed since.</p>
      {total !== null && (
        <Button look="main" className="mt-3 w-full" onClick={() => reviewing.set({ leftOut: [] })}>
          Review order for {rupees(total)}
        </Button>
      )}
    </div>
  );
}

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
      className="mt-3 flex flex-wrap gap-1.5 border-t border-line pt-3"
    >
      {changes.map((change) => (
        <button
          key={change}
          type="button"
          onClick={() => ask(change)}
          className="min-h-9 rounded-full border border-line px-3.5 text-sm font-semibold text-brand transition hover:border-leaf-500 hover:bg-wash active:scale-95"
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
      viewTransition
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

/** The link to the cart, and what everyone takes, as it is now and not as it was then. */
export function FriendsCard() {
  const together = useTogether();
  const { data: cart } = useCart();
  if (!together) return null;
  const { people, is_open } = together;
  return (
    <div className="flex animate-rise flex-col rounded-2xl bg-surface pt-1 pb-3 text-ink">
      <Strip together={together} />
      {people.length > 1 && (
        <ul aria-label="Who takes what" className="space-y-1 px-5 pt-3 text-sm leading-snug">
          {people.map((person) => (
            <li key={person.name} className="wrap-anywhere">
              <strong>{person.is_you ? "You" : person.name}</strong>{" "}
              <span className="text-muted">{whatTheyTake(person)}</span>
            </li>
          ))}
        </ul>
      )}
      {is_open && (
        <div className="px-3 pt-3">
          <SendLink together={together} place={cart?.restaurant_name ?? "Twiggy"}>
            <Button onClick={() => sharing.set(true)}>
              <QrCode className="size-4" aria-hidden /> Show the code
            </Button>
          </SendLink>
        </div>
      )}
    </div>
  );
}

const whatTheyTake = ({ dishes }: Person) =>
  dishes.map((dish) => `${dish.quantity} x ${dish.name}`).join(", ") || "Nothing yet";
