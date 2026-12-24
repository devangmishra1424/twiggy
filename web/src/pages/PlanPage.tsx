import { ArrowLeft, Flame, SlidersHorizontal } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { useCatalogue, useMe, useMeals, useMeta } from "../api/queries";
import type { Diet, Profile } from "../api/types";
import { MealCard } from "../meals/MealCard";
import {
  dietsFor,
  MOST_PEOPLE,
  peopleIn,
  question,
  readWishes,
  withWishes,
  type Wishes,
} from "../meals/wishes";
import { toggled, useAddress } from "../dishes/filters";
import { Button } from "../ui/Button";
import { count, DIETS, listed, plain, rupees } from "../ui/format";
import { PriceSlider } from "../ui/PriceSlider";
import { Empty, Loading, Problem } from "../ui/States";
import { Stepper } from "../ui/Stepper";
import { OneOf, Toggle } from "../ui/Toggle";
import { useTitle } from "../ui/useTitle";

const AT_FIRST = 3;

/** A meal for people who don't all eat the same, from one kitchen and within one budget. */
export function PlanPage() {
  const { data: me } = useMe();
  useTitle("Plan a meal");
  return (
    <div className="mx-auto max-w-4xl">
      <Link
        to="/"
        className="mb-3 inline-flex items-center gap-1 py-1 font-semibold text-leaf-700 hover:underline"
      >
        <ArrowLeft className="size-4" aria-hidden /> All food
      </Link>
      <h1 className="text-3xl font-bold sm:text-4xl">Plan a meal</h1>
      <p className="mt-1 mb-5 text-muted">
        Different dishes from one kitchen, with something for everyone at the table. If your friends
        would rather choose for themselves, open a restaurant and tap Order together.
      </p>
      {me ? <Planner me={me} /> : <div className="loading h-96" />}
    </div>
  );
}

function Planner({ me }: { me: Profile }) {
  const [address, changeAddress] = useAddress();
  const wishes = readWishes(address, me.diet);
  const people = peopleIn(wishes);
  const change = (next: (now: Wishes) => Partial<Wishes>) =>
    changeAddress((now) => {
      const before = readWishes(now, me.diet);
      return withWishes(now, { ...before, ...next(before) });
    });
  return (
    <>
      <Form me={me} wishes={wishes} people={people} change={change} />
      {people > 0 ? (
        <Meals key={me.diet} wishes={wishes} change={change} />
      ) : (
        <Empty title="Nobody eats yet" text="Add at least one person above." />
      )}
    </>
  );
}

type Change = (next: (now: Wishes) => Partial<Wishes>) => void;

interface FormProps {
  me: Profile;
  wishes: Wishes;
  people: number;
  change: Change;
}

function Form({ me, wishes, people, change }: FormProps) {
  const { data: meta } = useMeta();
  const { data: catalogue } = useCatalogue();
  const [isOpen, setOpen] = useState(false); // on a phone, so that the meals are not far below
  const more = `${isOpen ? "" : "hidden"} md:block`;
  const on = [wishes.within, wishes.cuisine, wishes.without.length, wishes.mild].filter(Boolean);
  const open = catalogue?.restaurants.filter((place) => place.is_open) ?? [];
  const cuisines = [...new Set(open.map((place) => place.cuisine))].toSorted();
  const diets = dietsFor(me.diet);
  const set = (diet: Diet, value: number) =>
    change(({ eaters }) => ({ eaters: { ...eaters, [diet]: value } }));

  return (
    <section
      aria-label="Who eats, and what you wish for"
      className="mb-8 rounded-3xl bg-white p-5 shadow-card sm:p-7"
    >
      <fieldset>
        <legend className="mb-3 font-display text-xl font-bold">Who eats?</legend>
        <div className="grid gap-x-12 gap-y-3 md:grid-cols-2">
          {diets.map((diet) => (
            <div key={diet} className="flex items-center justify-between gap-3">
              <p className="min-w-0 leading-tight">
                <span className="font-semibold">
                  {diets.length > 1 ? DIETS[diet].name : "People"}
                </span>
                <span className="block text-sm text-muted">{DIETS[diet].meaning}</span>
              </p>
              <Stepper
                label={diets.length > 1 ? DIETS[diet].name : "People"}
                value={wishes.eaters[diet] ?? 0}
                max={(wishes.eaters[diet] ?? 0) + MOST_PEOPLE - people}
                onChange={(value) => set(diet, value)}
              />
            </div>
          ))}
        </div>
      </fieldset>

      <div className="mt-6 grid gap-x-12 gap-y-5 border-t border-line pt-5 md:grid-cols-2">
        <fieldset>
          <legend className="font-semibold">Budget for all of you</legend>
          <PriceSlider
            label="Budget for all of you"
            any="Any amount"
            step={50}
            value={wishes.upto}
            min={Math.min(100 * people, wishes.upto || Infinity)}
            max={Math.max(600 * people, wishes.upto + 50)}
            onChange={(upto) => change(() => ({ upto }))}
          />
          {wishes.upto > 0 && people > 1 && (
            <p className="text-sm text-muted">
              {rupees(Math.floor(wishes.upto / people))} for each of you
            </p>
          )}
        </fieldset>
        <div className="md:hidden">
          <Toggle on={isOpen} onChange={setOpen}>
            <SlidersHorizontal className="size-4" aria-hidden />
            More wishes{on.length > 0 && ` (${on.length})`}
          </Toggle>
        </div>
        <fieldset className={more}>
          <legend className="mb-2 font-semibold">Arrives within</legend>
          <OneOf
            label="Arrives within"
            value={wishes.within}
            options={[0, 30, 45, 60].map((minutes) => ({
              value: minutes,
              name: minutes ? `${minutes} min` : "Any time",
            }))}
            onChange={(within) => change(() => ({ within }))}
          />
        </fieldset>
        <fieldset className={more}>
          <legend className="mb-2 font-semibold">Kitchen</legend>
          <OneOf
            label="Kitchen"
            value={wishes.cuisine}
            options={["", ...cuisines].map((name) => ({ value: name, name: name || "Any" }))}
            onChange={(cuisine) => change(() => ({ cuisine }))}
          />
        </fieldset>
        <fieldset className={more}>
          <legend className="mb-2 font-semibold">Leave out for everyone</legend>
          <div className="flex flex-wrap gap-2">
            {meta?.allergens
              .filter((allergen) => !me.allergens.includes(allergen))
              .map((allergen) => (
                <Toggle
                  key={allergen}
                  on={wishes.without.includes(allergen)}
                  onChange={() =>
                    change(({ without }) => ({ without: toggled(without, allergen) }))
                  }
                >
                  <span className="first-letter:uppercase">{plain(allergen)}</span>
                </Toggle>
              ))}
            <Toggle on={wishes.mild} onChange={(mild) => change(() => ({ mild }))}>
              <Flame className="size-4" aria-hidden />
              Hot food
            </Toggle>
          </div>
          {me.allergens.length > 0 && (
            <p className="mt-2 text-sm text-muted">
              Dishes with {listed(me.allergens, "or")} are left out anyway, as in your profile.
            </p>
          )}
        </fieldset>
      </div>
    </section>
  );
}

function Meals({ wishes, change }: { wishes: Wishes; change: Change }) {
  const { data, error, refetch, isPlaceholderData } = useMeals(question(wishes));
  const [showsAll, setShowsAll] = useState(false);
  if (!data) {
    return error ? (
      <Problem error={error} onRetry={refetch} />
    ) : (
      <Loading>
        {[1, 2, 3].map((n) => (
          <div key={n} className="loading mb-5 h-72" />
        ))}
      </Loading>
    );
  }
  const { meals, people, note } = data;
  if (!meals.length) {
    return (
      <Empty title="Nothing fits all of you" text={note}>
        {wishes.cuisine && (
          <Button look="main" onClick={() => change(() => ({ cuisine: "" }))}>
            Try any kitchen
          </Button>
        )}
      </Empty>
    );
  }
  return (
    <section aria-label="Meals" className={isPlaceholderData ? "opacity-60 transition" : ""}>
      <h2 className="mb-1 text-2xl font-bold">
        {people === 1 ? "For one person" : `For ${people} people`}
      </h2>
      <p role="status" className="mb-4 text-muted">
        {note ?? `${count(meals.length, "meal")} to choose from`}
      </p>
      <div className="space-y-5">
        {meals.slice(0, showsAll ? undefined : AT_FIRST).map((meal) => (
          <MealCard key={meal.restaurant_id} meal={meal} people={people} />
        ))}
      </div>
      {!showsAll && meals.length > AT_FIRST && (
        <div className="mt-6 text-center">
          <Button onClick={() => setShowsAll(true)}>Show {meals.length - AT_FIRST} more</Button>
        </div>
      )}
    </section>
  );
}
