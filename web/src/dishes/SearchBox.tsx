/** Search in one's own words, with ideas while typing: a dish, a cuisine or a restaurant. */

import { Search, Sparkles, X } from "lucide-react";
import { useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { useNavigate } from "react-router";

import { useCatalogue } from "../api/queries";
import type { Catalogue } from "../api/types";
import { DishArt } from "../art/DishArt";
import { Lamp } from "../genie/Lamp";
import { ask } from "../genie/chat";
import { Button } from "../ui/Button";
import { count, groupBy, kindOf, rupees } from "../ui/format";
import { useWide } from "../ui/useWide";
import { orderable } from "./compare";
import { useAddress, withFilters, withoutFilters, withWord } from "./filters";
import { TryThis } from "./TryThis";

interface Suggestion {
  name: string;
  hint: string;
  picture: ReactNode;
  go: () => void;
}

export function SearchBox({ words }: { words: string }) {
  const [, changeAddress] = useAddress();
  const [typed, setTyped] = useState({ text: words, since: words });
  const text = typed.since === words ? typed.text : words; // after a search the new words count
  const [chosen, choose] = useState<number | null>(null); // -1 is the box, null a closed list
  const box = useRef<HTMLInputElement>(null);
  const ideas = useSuggestions(chosen === null ? "" : text, search);
  const isOpen = ideas.length > 0;

  function show(next: string) {
    setTyped({ text: next, since: words });
    choose(null);
  }
  function search(next: string) {
    show(next.trim());
    changeAddress((now) => withWord(now, "q", next.trim()));
    box.current?.blur(); // a phone's keyboard would cover what was found
  }
  function pick(idea: Suggestion) {
    show(words);
    idea.go();
  }
  const isWide = useWide();
  const goTo = useNavigate();
  /** What is in the box goes to Genie, or the cursor to Genie's own box. */
  function askGenie() {
    const said = text.trim();
    show(words);
    if (said) void ask(said);
    if (!isWide) void goTo("/genie");
    else document.querySelector<HTMLElement>("[data-say] input")?.focus();
  }

  function onKeyDown(event: KeyboardEvent) {
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (step) {
      event.preventDefault();
      const places = ideas.length + 1;
      choose((now) => (now === null ? -1 : ((now + 1 + step + places) % places) - 1));
    } else if (event.key === "Escape" && isOpen) {
      event.preventDefault(); // which would also empty the box
      choose(null);
    }
  }

  return (
    <search className="block">
      <div className="relative z-20">
        <form
          onSubmit={(event) => {
            event.preventDefault();
            const idea = ideas[chosen ?? -1];
            if (idea) pick(idea);
            else search(text);
          }}
          className="flex items-center gap-1.5 rounded-full bg-white p-1.5 pl-5 text-ink shadow-lift focus-within:ring-3 focus-within:ring-turmeric-400 sm:gap-2"
        >
          <Search className="size-5 shrink-0 text-leaf-600 max-sm:hidden" aria-hidden />
          <input
            ref={box}
            type="search"
            role="combobox"
            aria-expanded={isOpen}
            aria-controls="ideas"
            aria-autocomplete="list"
            aria-activedescendant={ideas[chosen ?? -1] && `idea-${chosen}`}
            autoComplete="off"
            enterKeyHint="search"
            aria-label="Search for food in your own words"
            placeholder="Dosa under ₹200, something light…"
            maxLength={200}
            value={text}
            onChange={(event) => {
              show(event.target.value);
              choose(-1);
            }}
            onKeyDown={onKeyDown}
            onBlur={() => choose(null)}
            className="min-w-0 flex-1 bg-transparent py-2 text-lg outline-none [&::-webkit-search-cancel-button]:hidden"
          />
          {text && (
            <button
              type="button"
              aria-label="Clear the search"
              onClick={() => {
                search("");
                box.current?.focus();
              }}
              className="rounded-full p-2 text-muted hover:bg-leaf-100"
            >
              <X className="size-5" aria-hidden />
            </button>
          )}
          <Button type="submit" look="main" className="max-sm:px-4">
            <span className="max-sm:sr-only">Search</span>
            <Search className="size-5 sm:hidden" aria-hidden />
          </Button>
          <button
            type="button"
            onClick={askGenie}
            aria-label="Ask Genie"
            title="Ask Genie"
            className="shrink-0 rounded-full transition hover:scale-105 active:scale-95"
          >
            <Lamp className="size-11" />
          </button>
        </form>
        {isOpen && (
          <div
            id="ideas"
            role="listbox"
            aria-label="Suggestions"
            className="absolute inset-x-0 top-full mt-2 animate-rise overflow-hidden rounded-3xl bg-white py-2 text-ink shadow-lift"
          >
            {ideas.map((idea, i) => (
              <button
                key={idea.name}
                id={`idea-${i}`}
                type="button"
                role="option"
                aria-selected={i === chosen}
                tabIndex={-1} // the arrow keys lead here
                onMouseDown={(event) => event.preventDefault()} // the box keeps the focus
                onClick={() => pick(idea)}
                className={`flex w-full items-center gap-3 px-5 py-1.5 text-left ${i === chosen ? "bg-leaf-100" : "hover:bg-leaf-50"}`}
              >
                {idea.picture}
                <span className="min-w-0 leading-tight">
                  <span className="block truncate font-semibold">{idea.name}</span>
                  <span className="block truncate text-sm text-muted">{idea.hint}</span>
                </span>
              </button>
            ))}
          </div>
        )}
      </div>
      {!words && <TryThis search={search} />}
    </search>
  );
}

const picture = (dish: string) => <DishArt name={dish} className="size-11 shrink-0" />;

const MOST = { dishes: 3, cuisines: 2, restaurants: 2 };

/** Only what this person can have now. */
function useSuggestions(typed: string, search: (words: string) => void): Suggestion[] {
  const { data: catalogue } = useCatalogue();
  const [, changeAddress] = useAddress();
  const goTo = useNavigate();
  const isWide = useWide();
  const words = typed.trim();
  if (words.length < 2 || !catalogue) return [];

  const { dishes, cuisines, restaurants } = matching(catalogue, words.toLowerCase());
  return [
    ...dishes.map(([kind, some]) => ({
      name: kind,
      hint: `${count(new Set(some.map(({ place }) => place)).size, "restaurant")}, from ${cheapest(some)}`,
      picture: picture(kind),
      go: () => search(kind),
    })),
    ...cuisines.map(([cuisine, some]) => ({
      name: cuisine,
      hint: `All ${count(some.length, "dish", "dishes")}`,
      picture: picture(some[0]!.dish.name),
      go: () =>
        changeAddress((now) =>
          withFilters(withoutFilters(withWord(now, "q", "")), { cuisines: [cuisine] }),
        ),
    })),
    ...restaurants.map(([place, some]) => ({
      name: place.name,
      hint: `${place.cuisine}, rated ${place.rating.toFixed(1)}`,
      picture: picture(some[0]!.dish.name),
      go: () => void goTo(`/restaurants/${place.restaurant_id}`),
    })),
    {
      name: `Ask Genie: ${words}`,
      hint: "It finds something and fills your cart",
      picture: (
        <span className="flex size-11 shrink-0 items-center justify-center rounded-full bg-leaf-800 text-turmeric-400">
          <Sparkles className="size-5" aria-hidden />
        </span>
      ),
      go: () => {
        void ask(words);
        if (!isWide) void goTo("/genie");
      },
    },
  ];
}

function matching(catalogue: Catalogue, typed: string) {
  const choices = orderable(catalogue);
  const kinds = groupBy(choices, ({ dish }) => kindOf(dish.name));
  const cuisines = groupBy(choices, ({ place }) => place.cuisine);
  const places = groupBy(choices, ({ place }) => place);

  /** Those with a word that begins like this. Those whose first word does come first. */
  function some<K, V>(groups: Map<K, V>, nameOf: (key: K) => string, most: number): [K, V][] {
    const place = ([key]: [K, V]) => ` ${nameOf(key).toLowerCase()}`.indexOf(` ${typed}`);
    const found = [...groups].filter((group) => place(group) >= 0);
    return found.toSorted((a, b) => Number(place(a) > 0) - Number(place(b) > 0)).slice(0, most);
  }
  return {
    dishes: some(kinds, String, MOST.dishes),
    cuisines: some(cuisines, String, MOST.cuisines),
    restaurants: some(places, (place) => place.name, MOST.restaurants),
  };
}

const cheapest = (some: { dish: { price: number } }[]) =>
  rupees(Math.min(...some.map(({ dish }) => dish.price)));
