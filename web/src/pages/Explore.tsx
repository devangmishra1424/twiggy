import { MapPin } from "lucide-react";
import { Link, useSearchParams } from "react-router";

import { useCatalogue, useDishSearch, useMe, useOrders } from "../api/queries";
import type { Profile } from "../api/types";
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
  const { isPending: ordersArePending } = useOrders(); // they come first, so nothing jumps later
  const isKnown = catalogue && !ordersArePending && (!words || search.data);

  return (
    <div className="mx-auto max-w-6xl">
      <Greeting me={me} />
      <Underway />
      <SearchBox words={words} />
      {isKnown ? (
        <>
          {!words && <OrderAgain />}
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
