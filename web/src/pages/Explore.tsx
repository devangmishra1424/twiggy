import { MapPin } from "lucide-react";
import { Link, useSearchParams } from "react-router";

import { useCatalogue, useDishSearch, useIdeas, useMe, useOrders } from "../api/queries";
import type { Profile } from "../api/types";
import { DishArt } from "../art/DishArt";
import { Leaf } from "../art/Leaf";
import { LoadingDishes } from "../dishes/DishCard";
import { Results } from "../dishes/Results";
import { SearchBox } from "../dishes/SearchBox";
import { OrderAgain } from "../orders/Again";
import { Underway } from "../orders/Underway";
import { DIETS, hourNow, listed, rupees } from "../ui/format";
import { Loading, Problem } from "../ui/States";
import { useTitle } from "../ui/useTitle";

export function Explore() {
  const { data: me } = useMe();
  const { data: catalogue, error, refetch } = useCatalogue();
  const [address] = useSearchParams();
  const words = address.get("q") ?? "";
  useTitle(words || "Explore");
  const search = useDishSearch(words);
  const problem = error ?? search.error;
  const { isPending: ordersArePending } = useOrders();
  const { isPending: ideasArePending } = useIdeas();
  // What stands above the dishes comes first, so that nothing jumps later.
  const isAbove = !ordersArePending && (words || !ideasArePending);
  const isKnown = catalogue && isAbove && (!words || search.data);

  return (
    <div className="mx-auto max-w-6xl">
      <Greeting me={me} />
      <Underway />
      <SearchBox words={words} />
      {isKnown ? (
        <>
          {!words && <OrderAgain />}
          {!words && <PlanAMeal />}
          <Results
            dishes={catalogue.dishes}
            restaurants={catalogue.restaurants}
            matches={words ? search.data : undefined}
          />
        </>
      ) : problem ? (
        <Problem
          error={problem}
          onRetry={() => {
            void refetch();
            if (words) void search.refetch();
          }}
        />
      ) : (
        <Loading>
          <LoadingDishes />
        </Loading>
      )}
    </div>
  );
}

/** The way to a meal for several people. */
const PlanAMeal = () => (
  <Link
    to="/plan"
    className="group relative mb-6 flex items-center gap-4 overflow-hidden rounded-3xl bg-leaf-800 py-4 pr-4 pl-5 text-white shadow-card transition hover:shadow-lift sm:pl-6"
  >
    <Leaf className="absolute top-1/2 right-0 w-96 max-w-none translate-x-3/5 -translate-y-1/2 -rotate-12 sm:translate-x-1/4" />
    <span className="relative min-w-0 flex-1 leading-snug">
      <strong className="block font-display text-xl">Eating together?</strong>
      Plan a meal with something for everyone, within one budget.
    </span>
    <span className="relative -my-2 flex shrink-0">
      {["Dal Makhani", "Masala Dosa", "Prawn Curry"].map((name, i) => (
        <DishArt
          key={name}
          name={name}
          className={`w-16 transition group-hover:rotate-6 sm:w-20 ${i ? "-ml-6 sm:-ml-3" : ""} ${i === 2 ? "max-sm:hidden" : ""}`}
        />
      ))}
    </span>
  </Link>
);

function partOfDay() {
  const hour = hourNow();
  if (hour < 5) return "night";
  if (hour < 12) return "morning";
  return hour < 17 ? "afternoon" : "evening";
}

function Greeting({ me }: { me?: Profile }) {
  const part = partOfDay();
  return (
    <header className="mb-4 flex flex-wrap items-end justify-between gap-x-6 gap-y-2">
      <h1 className="text-3xl font-bold wrap-anywhere sm:text-4xl">
        {part === "night" ? "Still up" : `Good ${part}`}
        {me && `, ${me.name.split(" ")[0]}`}
      </h1>
      {me ? (
        <Link
          to="/profile"
          className="flex gap-1.5 text-sm text-muted underline-offset-2 hover:text-leaf-700 hover:underline"
        >
          <MapPin className="mt-0.5 size-4 shrink-0" aria-hidden />
          <span>
            {me.area ? `${me.area}, ${me.city}` : me.city}. {DIETS[me.diet].name}
            {me.allergens.length > 0 && `, no ${listed(me.allergens, "or")}`}
            {me.budget && `, usually up to ${rupees(me.budget)}`}.
          </span>
        </Link>
      ) : (
        <div className="loading h-5 w-72" />
      )}
    </header>
  );
}
