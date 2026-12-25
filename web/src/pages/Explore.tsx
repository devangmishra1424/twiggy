import { MapPin } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";

import { useCatalogue, useDishSearch, useIdeas, useMe, useOrders } from "../api/queries";
import { AskBar } from "../ask/AskBar";
import { useSearch } from "../ask/search";
import { seeTheSky, skyBar } from "../ask/where";
import type { Profile } from "../api/types";
import lamp from "../assets/3d/lamp.webp";
import { DishArt } from "../art/DishArt";
import { Leaf } from "../art/Leaf";
import { HeroCity } from "../city/HeroCity";
import { useHasCity } from "../city/support";
import { LoadingDishes } from "../dishes/DishCard";
import { Results } from "../dishes/Results";
import { TryThis } from "../dishes/TryThis";
import { useSky, type Sky } from "../sky/sky";
import { SkyScene } from "../sky/SkyScene";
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
            <Link to="/photos" className="underline underline-offset-2 hover:text-brand">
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

/** The greeting, and the one bar that searches or asks Genie. Behind them the city of the
 * person's restaurants, or, where that can't be drawn, a sky with the lamp. */
function Hero({ me, words }: { me?: Profile; words: string }) {
  const { search } = useSearch();
  const canShowCity = useHasCity();
  const [hasFailed, setHasFailed] = useState(false);
  const isCity = canShowCity && !hasFailed && !words;
  return (
    <div className="@container relative z-10 mb-6">
      <section
        aria-label="Find food"
        className={`bg-sky relative rounded-[2rem] px-5 text-white shadow-card sm:px-8 ${words ? "py-4 sm:py-5" : "py-6 sm:py-9"}`}
      >
        {isCity ? <HeroCity onFail={() => setHasFailed(true)} /> : <SkyScene />}
        {!words && !isCity && (
          <img
            src={lamp}
            alt=""
            aria-hidden
            className="pointer-events-none absolute right-4 bottom-8 hidden w-44 animate-float drop-shadow-[0_10px_18px_rgb(255_190_70/0.25)] sm:block xl:right-8 xl:w-56"
          />
        )}
        {/* Above the island on a phone, and beside it on a wide screen. */}
        <div
          className={`relative ${isCity ? "mt-48 @3xl:mt-0 @3xl:flex @3xl:min-h-80 @3xl:max-w-[50%] @3xl:flex-col @3xl:justify-center" : ""}`}
        >
          <Greeting
            me={me}
            isSmall={Boolean(words)}
            isBesideLamp={!words && !isCity}
            isBesideCity={isCity}
          />
          <search className={`block ${words || isCity ? "" : "sm:max-w-[68%]"}`}>
            <HeroBar words={words} />
            {!words && <TryThis search={search} />}
          </search>
        </div>
      </section>
    </div>
  );
}

/** Scrolled past, the bar moves up into the header, and its place stays here. */
function HeroBar({ words }: { words: string }) {
  const place = useRef<HTMLDivElement>(null);
  const isShown = skyBar.use() !== false;
  useEffect(() => seeTheSky(place.current!), []);
  return (
    <div ref={place} className="min-h-14">
      {isShown && <AskBar place="sky" words={words} />}
    </div>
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

/** Of the hour in India, or of the sky that the user has held, so that the two agree. */
function partOfDay({ isHeld, phase }: Sky) {
  if (isHeld) return HELD_PARTS[phase];
  const hour = hourNow();
  if (hour < 5) return "night";
  if (hour < 12) return "morning";
  return hour < 17 ? "afternoon" : "evening";
}

const HELD_PARTS = {
  dawn: "morning",
  day: "afternoon",
  golden: "evening",
  dusk: "evening",
  night: "night",
};

function Greeting({
  me,
  isSmall,
  isBesideLamp,
  isBesideCity,
}: {
  me?: Profile;
  isSmall: boolean;
  isBesideLamp: boolean;
  isBesideCity: boolean;
}) {
  const part = partOfDay(useSky());
  return (
    <header
      className={`flex flex-col gap-1.5 ${isSmall ? "mb-3" : "mb-5"} ${isBesideLamp ? "max-sm:pr-20" : ""}`}
    >
      <h1
        className={`font-bold wrap-anywhere ${isSmall ? "text-xl sm:text-2xl" : `text-2xl sm:text-4xl ${isBesideCity ? "" : "xl:text-5xl"}`}`}
      >
        {part === "night" ? "Still up" : `Good ${part}`}
        {me && `, ${me.name.split(" ")[0]}`}
      </h1>
      {me ? (
        <Link
          to="/profile"
          className="flex w-fit gap-1.5 text-sm text-white/80 underline-offset-2 hover:text-white hover:underline"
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
