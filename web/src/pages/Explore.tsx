import { MapPin } from "lucide-react";
import { Link, useSearchParams } from "react-router";

import { useCatalogue, useDishSearch, useIdeas, useMe, useOrders } from "../api/queries";
import type { Profile } from "../api/types";
import lamp from "../assets/3d/lamp.webp";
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
      <Hero me={me} words={words} />
      <Underway />
      {isKnown ? (
        <>
          {!words && <OrderAgain />}
          <Results
            dishes={catalogue.dishes}
            restaurants={catalogue.restaurants}
            matches={words ? search.data : undefined}
          />
          {!words && <PlanAMeal />}
          <p className="mt-10 text-center text-sm text-muted">
            <Link to="/photos" className="underline underline-offset-2 hover:text-leaf-700">
              Photo credits
            </Link>
          </p>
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

/** The greeting, and one box that searches or asks Genie. The lamp stands beside it. */
function Hero({ me, words }: { me?: Profile; words: string }) {
  return (
    <section
      aria-label="Find food"
      className={`relative z-10 mb-6 rounded-[2rem] bg-leaf-950 px-5 text-white shadow-card sm:px-8 ${words ? "py-4 sm:py-5" : "py-6 sm:py-8"}`}
    >
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0 overflow-hidden rounded-[2rem]"
      >
        <div className="absolute -top-24 -right-16 size-96 rounded-full bg-[radial-gradient(closest-side,rgb(255_180_60/0.28),transparent)]" />
        <div className="absolute -bottom-40 left-1/4 size-96 rounded-full bg-[radial-gradient(closest-side,rgb(59_143_90/0.35),transparent)]" />
        {!words && (
          <img
            src={lamp}
            alt=""
            className="absolute top-4 right-1 w-24 animate-float sm:top-6 sm:right-4 sm:w-56 xl:right-10 xl:w-72"
          />
        )}
      </div>
      <div className="relative">
        <Greeting me={me} isSmall={Boolean(words)} />
        <div className={words ? "" : "sm:max-w-[68%]"}>
          <SearchBox words={words} />
        </div>
      </div>
    </section>
  );
}

/** The way to a meal for several people. */
const PlanAMeal = () => (
  <Link
    to="/plan"
    className="group relative mt-8 flex items-center gap-4 overflow-hidden rounded-3xl bg-leaf-800 py-4 pr-4 pl-5 text-white shadow-card transition hover:shadow-lift sm:pl-6"
  >
    <Leaf className="absolute top-1/2 right-0 w-96 max-w-none translate-x-2/3 -translate-y-1/2 -rotate-12 sm:translate-x-1/4" />
    <span className="relative min-w-0 flex-1 leading-snug">
      <strong className="block font-display text-xl">Eating together?</strong>
      Plan a meal with something for everyone, within one budget.
    </span>
    <span className="relative -my-2 flex shrink-0">
      {["Dal Makhani", "Masala Dosa", "Prawn Curry"].map((name, i) => (
        <DishArt
          key={name}
          name={name}
          className={`w-14 ring-3 ring-leaf-800 transition group-hover:rotate-6 sm:w-20 ${i ? "-ml-6 sm:-ml-3" : ""} ${i === 2 ? "max-sm:hidden" : ""}`}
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

function Greeting({ me, isSmall }: { me?: Profile; isSmall: boolean }) {
  const part = partOfDay();
  return (
    <header className={`flex flex-col gap-1.5 ${isSmall ? "mb-3" : "mb-5 max-sm:pr-20"}`}>
      <h1
        className={`font-bold wrap-anywhere ${isSmall ? "text-xl sm:text-2xl" : "text-2xl sm:text-4xl xl:text-5xl"}`}
      >
        {part === "night" ? "Still up" : `Good ${part}`}
        {me && `, ${me.name.split(" ")[0]}`}
      </h1>
      {me ? (
        <Link
          to="/profile"
          className="flex w-fit gap-1.5 text-sm text-leaf-200 underline-offset-2 hover:text-white hover:underline"
        >
          <MapPin className="mt-0.5 size-4 shrink-0" aria-hidden />
          <span>
            {me.area ? `${me.area}, ${me.city}` : me.city}. {DIETS[me.diet].name}
            {me.allergens.length > 0 && `, no ${listed(me.allergens, "or")}`}
            {me.budget && `, usually up to ${rupees(me.budget)}`}.
          </span>
        </Link>
      ) : (
        <div className="h-5 w-72 rounded-full bg-white/10" />
      )}
    </header>
  );
}
