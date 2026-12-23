import { MapPin, Search, X } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { useCatalogue, useDishSearch, useMe, useOrders } from "../api/queries";
import type { Profile } from "../api/types";
import { LoadingDishes } from "../dishes/DishCard";
import { useAddress, withWord } from "../dishes/filters";
import { Results } from "../dishes/Results";
import { OrderAgain } from "../orders/Again";
import { Underway } from "../orders/Underway";
import { Button } from "../ui/Button";
import { DIETS, hourNow, listed, rupees } from "../ui/format";
import { Loading, Problem } from "../ui/States";
import { useTitle } from "../ui/useTitle";

export function Explore() {
  const { data: me } = useMe();
  const { data: catalogue, error, refetch } = useCatalogue();
  const [address, changeAddress] = useAddress();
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
      <SearchBox
        key={words}
        words={words}
        onSearch={(next) => changeAddress((now) => withWord(now, "q", next))}
      />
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

const IDEAS = ["spicy under 300", "a light lunch", "something sweet", "rice, in 25 minutes"];

function SearchBox({ words, onSearch }: { words: string; onSearch: (words: string) => void }) {
  const [text, setText] = useState(words);
  return (
    <search className="mb-6 block">
      <form
        onSubmit={(event) => {
          event.preventDefault();
          onSearch(text.trim());
        }}
        className="flex items-center gap-2 rounded-full bg-white p-1.5 pl-5 shadow-card focus-within:ring-3 focus-within:ring-turmeric-400"
      >
        <Search className="size-5 shrink-0 text-leaf-600" aria-hidden />
        <input
          type="search"
          enterKeyHint="search"
          aria-label="Search for food in your own words"
          placeholder="Search in your own words"
          maxLength={200}
          value={text}
          onChange={(event) => setText(event.target.value)}
          className="min-w-0 flex-1 bg-transparent py-2 text-lg outline-none [&::-webkit-search-cancel-button]:hidden"
        />
        {text && (
          <button
            type="button"
            aria-label="Clear the search"
            onClick={() => {
              setText("");
              onSearch("");
            }}
            className="rounded-full p-2 text-muted hover:bg-leaf-100"
          >
            <X className="size-5" aria-hidden />
          </button>
        )}
        <Button type="submit" look="main" className="max-sm:px-4">
          Search
        </Button>
      </form>
      {!words && (
        <p className="mt-2 flex flex-wrap items-center gap-x-3 pl-5 text-sm text-muted">
          Try
          {IDEAS.map((idea) => (
            <button
              key={idea}
              type="button"
              onClick={() => onSearch(idea)}
              className="py-1 font-semibold text-leaf-700 underline-offset-4 hover:underline"
            >
              {idea}
            </button>
          ))}
        </p>
      )}
    </search>
  );
}
