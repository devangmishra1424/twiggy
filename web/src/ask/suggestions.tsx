/** Ideas while typing: a dish, a cuisine, a restaurant, or a word with Genie. */

import { Sparkles } from "lucide-react";
import type { ReactNode } from "react";
import { useNavigate } from "react-router";

import { useCatalogue } from "../api/queries";
import type { Catalogue } from "../api/types";
import { DishArt } from "../art/DishArt";
import { orderable } from "../dishes/compare";
import { count, groupBy, kindOf, rupees } from "../ui/format";

export interface Suggestion {
  name: string;
  hint: string;
  picture: ReactNode;
  go: () => void;
}

interface Actions {
  search: (words: string) => void;
  cuisine: (name: string) => void;
  tell: (words: string) => void;
}

const picture = (dish: string) => <DishArt name={dish} className="size-11 shrink-0" />;

const MOST = { dishes: 3, cuisines: 2, restaurants: 2 };

/** Only what this person can have now. */
export function useSuggestions(typed: string, { search, cuisine, tell }: Actions): Suggestion[] {
  const { data: catalogue } = useCatalogue();
  const goTo = useNavigate();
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
    ...cuisines.map(([name, some]) => ({
      name,
      hint: `All ${count(some.length, "dish", "dishes")}`,
      picture: picture(some[0]!.dish.name),
      go: () => cuisine(name),
    })),
    ...restaurants.map(([place, some]) => ({
      name: place.name,
      hint: `${place.cuisine}, rated ${place.rating.toFixed(1)}`,
      picture: picture(some[0]!.dish.name),
      go: () => void goTo(`/restaurants/${place.restaurant_id}`, { viewTransition: true }),
    })),
    {
      name: `Ask Genie: ${words}`,
      hint: "It finds something and fills your cart",
      picture: (
        <span className="flex size-11 shrink-0 items-center justify-center rounded-full bg-leaf-800 text-turmeric-400">
          <Sparkles className="size-5" aria-hidden />
        </span>
      ),
      go: () => tell(words),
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
