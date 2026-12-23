import { ChevronDown, SlidersHorizontal, X } from "lucide-react";
import { useRef, useState, type ReactNode } from "react";

import { useMe } from "../api/queries";
import type { CatalogueDish, VegType } from "../api/types";
import { count, rupees } from "../ui/format";
import { VegMark } from "../ui/marks";
import { Button } from "../ui/Button";
import { OneOf, Several, Toggle } from "../ui/Toggle";
import {
  howMany,
  readFilters,
  readSort,
  SORTS,
  SPICE,
  toggled,
  useAddress,
  withFilters,
  withoutFilters,
  type Filters,
  type Sort,
  type SpiceRange,
} from "./filters";

const TYPES: { value: VegType; name: ReactNode }[] = [
  {
    value: "veg",
    name: (
      <>
        <VegMark type="veg" className="size-3.5" /> Veg
      </>
    ),
  },
  {
    value: "egg",
    name: (
      <>
        <VegMark type="egg" className="size-3.5" /> Egg
      </>
    ),
  },
  {
    value: "nonveg",
    name: (
      <>
        <VegMark type="nonveg" className="size-3.5" /> Non-veg
      </>
    ),
  },
];
const SPICE_OPTIONS = (Object.keys(SPICE) as SpiceRange[]).map((range) => ({
  value: range,
  name: SPICE[range].name,
}));

interface Props {
  /** All dishes to choose from, before any filter. */
  dishes: CatalogueDish[];
  /** How many are left. */
  left: number;
  children?: ReactNode;
}

export function FilterBar({ dishes, left, children }: Props) {
  const { data: me } = useMe();
  const [address, changeAddress] = useAddress();
  const [isOpen, setOpen] = useState(false);
  const filters = readFilters(address);
  const on = howMany(filters);
  const change = (next: (now: Filters) => Partial<Filters>) =>
    changeAddress((now) => withFilters(now, next(readFilters(now))));

  const budget = me?.budget ?? 0;
  const prices = dishes.map((dish) => dish.price);
  const types = TYPES.filter(({ value }) => dishes.some((dish) => dish.veg_type === value));

  return (
    <section aria-label="Filters">
      <div className="scroll-row -mx-4 flex items-center gap-2 px-4 py-1 sm:-mx-7 sm:px-7">
        {children}
        <Toggle on={isOpen} onChange={setOpen}>
          <SlidersHorizontal className="size-4" aria-hidden />
          Filters{on > 0 && ` (${on})`}
        </Toggle>
        <SortBy
          value={readSort(address)}
          onChange={(sort) => changeAddress((now) => withFilters(now, { sort }))}
        />
        {budget > 0 && (
          <Toggle
            on={filters.under === budget}
            onChange={() => change(({ under }) => ({ under: under === budget ? 0 : budget }))}
          >
            Up to {rupees(budget)}
          </Toggle>
        )}
        <Toggle
          on={filters.within === 30}
          onChange={() => change(({ within }) => ({ within: within === 30 ? 0 : 30 }))}
        >
          In 30 min
        </Toggle>
        <Toggle
          on={filters.rating === 4}
          onChange={() => change(({ rating }) => ({ rating: rating === 4 ? 0 : 4 }))}
        >
          Rated 4+
        </Toggle>
        {on > 0 && (
          <Button
            look="quiet"
            className="shrink-0 px-3 text-sm"
            onClick={() => changeAddress(withoutFilters)}
          >
            <X className="size-4" aria-hidden />
            Clear
          </Button>
        )}
      </div>

      {isOpen && (
        <div className="mt-3 animate-rise rounded-3xl bg-white p-5 shadow-card">
          <div className="grid gap-x-10 gap-y-6 md:grid-cols-2">
            <Group name="Price of a dish">
              <PriceSlider
                value={filters.under}
                min={Math.min(...prices)}
                max={Math.max(...prices)}
                onChange={(under) => change(() => ({ under }))}
              />
            </Group>
            <Group name="Spice">
              <Several
                chosen={filters.spice}
                options={SPICE_OPTIONS}
                onToggle={(range) => change(({ spice }) => ({ spice: toggled(spice, range) }))}
              />
            </Group>
            <Group name="Arrives within">
              <OneOf
                label="Arrives within"
                value={filters.within}
                options={[0, 20, 30, 45].map((minutes) => ({
                  value: minutes,
                  name: minutes ? `${minutes} min` : "Any time",
                }))}
                onChange={(within) => change(() => ({ within }))}
              />
            </Group>
            <Group name="Rating of a dish">
              <OneOf
                label="Rating of a dish"
                value={filters.rating}
                options={[0, 3.5, 4, 4.5].map((rating) => ({
                  value: rating,
                  name: rating ? `${rating}+` : "Any",
                }))}
                onChange={(rating) => change(() => ({ rating }))}
              />
            </Group>
            <Group name="Kind of food">
              {types.length > 1 && (
                <Several
                  chosen={filters.types}
                  options={types}
                  onToggle={(type) => change((now) => ({ types: toggled(now.types, type) }))}
                />
              )}
              <Toggle on={filters.jain} onChange={() => change(({ jain }) => ({ jain: !jain }))}>
                Jain-friendly
              </Toggle>
            </Group>
          </div>
          <Button look="leaf" className="mt-6 w-full sm:w-auto" onClick={() => setOpen(false)}>
            Show {count(left, "dish", "dishes")}
          </Button>
        </div>
      )}
    </section>
  );
}

const Group = ({ name, children }: { name: string; children: ReactNode }) => (
  <fieldset>
    <legend className="mb-2 font-semibold">{name}</legend>
    <div className="flex flex-wrap gap-2">{children}</div>
  </fieldset>
);

function SortBy({ value, onChange }: { value: Sort; onChange: (sort: Sort) => void }) {
  return (
    <label className="relative inline-flex shrink-0 items-center">
      <span className="sr-only">Sort by</span>
      <select
        value={value}
        onChange={(event) => onChange(event.target.value as Sort)}
        className="min-h-10 cursor-pointer appearance-none rounded-full border border-line bg-white pr-9 pl-4 text-sm font-semibold hover:border-leaf-500 pointer-coarse:text-base" // iPhones zoom in on smaller letters
      >
        {Object.entries(SORTS).map(([sort, name]) => (
          <option key={sort} value={sort}>
            {name}
          </option>
        ))}
      </select>
      <ChevronDown className="pointer-events-none absolute right-3 size-4" aria-hidden />
    </label>
  );
}

interface SliderProps {
  value: number;
  min: number;
  max: number;
  onChange: (value: number) => void;
}

function PriceSlider({ value, min, max, onChange }: SliderProps) {
  const bottom = Math.floor(min / 10) * 10;
  const top = Math.ceil(max / 10) * 10;
  const [dragged, setDragged] = useState<number | null>(null);
  const timer = useRef(0);
  const now = dragged ?? (value || top);
  const text = now >= top ? "Any price" : `Up to ${rupees(now)}`;

  function slide(next: number) {
    setDragged(next);
    // Browsers limit how often an address may change, so only once the finger rests.
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => {
      setDragged(null);
      onChange(next >= top ? 0 : next);
    }, 120);
  }

  return (
    <label className="flex w-full items-center gap-4">
      <input
        type="range"
        aria-label="Highest price"
        aria-valuetext={text}
        min={bottom}
        max={top}
        step={10}
        value={now}
        onChange={(event) => slide(Number(event.target.value))}
        className="h-10 min-w-0 flex-1 accent-leaf-600"
      />
      <span className="w-24 text-right font-semibold tabular-nums">{text}</span>
    </label>
  );
}
