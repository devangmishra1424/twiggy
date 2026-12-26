/** The city full screen: turn it, look closely, tap a place, and see it at any hour or weather. */

import { ArrowLeft, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";

import { useCatalogue, useMe } from "../api/queries";
import type { CityHandle } from "../city/City";
import { LazyCity } from "../city/LazyCity";
import { useRide } from "../city/ride";
import { useHasCity } from "../city/support";
import { Facts } from "../dishes/RestaurantCard";
import { reveal } from "../sky/reveal";
import { held, HELD, inWords, useSky, type HeldName } from "../sky/sky";
import { hoursOf } from "../ui/format";
import { Empty } from "../ui/States";
import { useTitle } from "../ui/useTitle";

const TIMES: ["" | HeldName, string][] = [
  ["", "Right now"],
  ...Object.entries(HELD).map(([value, { name }]): [HeldName, string] => [value as HeldName, name]),
];

export function CityPage() {
  const [address, setAddress] = useSearchParams();
  const picked = address.get("place");
  const { data: catalogue } = useCatalogue();
  const sky = useSky();
  const hasCity = useHasCity();
  const ride = useRide();
  const [hasFailed, setHasFailed] = useState(false);
  const handle = useRef<CityHandle>(null);
  useTitle(catalogue ? `${catalogue.city} in 3D` : "Your city in 3D");
  const look = (place: string | null) => setAddress(place ? { place } : {}, { replace: true });
  useKeys(handle, () => look(null));

  return (
    <main data-city="full" className="bg-sky fixed inset-0 overflow-hidden text-white">
      {hasCity && !hasFailed ? (
        <LazyCity
          view="full"
          include={ride?.restaurantId}
          ride={ride}
          picked={picked}
          isNamed
          handle={handle}
          onPick={look}
          onFail={() => setHasFailed(true)}
        />
      ) : (
        <div className="flex h-full items-center">
          <Empty
            heading="h2"
            title="This browser can't draw the city"
            text="Everything else in Twiggy works as usual."
          />
        </div>
      )}
      <header className="pointer-events-none absolute inset-x-0 top-0 flex items-center gap-3 p-3 sm:p-4">
        <Link
          viewTransition
          to="/"
          aria-label="Back to Explore"
          className="pointer-events-auto flex size-11 shrink-0 items-center justify-center rounded-full bg-black/40 backdrop-blur transition hover:bg-black/60"
        >
          <ArrowLeft className="size-5" aria-hidden />
        </Link>
        <div className="[text-shadow:0_1px_8px_rgb(0_0_0/0.45)]">
          <h1 className="text-xl leading-tight font-bold sm:text-2xl">
            {catalogue?.city ?? "Your city"}
          </h1>
          <p role="status" className="text-sm text-white/85">
            {inWords(sky)}
            {!sky.isHeld && sky.degrees !== null && `, ${sky.degrees}°`}
          </p>
        </div>
      </header>
      {picked && <PlaceCard id={picked} onClose={() => look(null)} />}
      <Times />
    </main>
  );
}

/** The arrows turn the town, plus and minus come closer and go back, Escape shuts the card. */
function useKeys(handle: React.RefObject<CityHandle | null>, close: () => void) {
  const shut = useRef(close);
  useEffect(() => {
    shut.current = close;
  });
  useEffect(() => {
    const onKey = ({ key, target }: KeyboardEvent) => {
      if ((target as Element).closest("input, textarea, select")) return;
      if (key === "Escape") shut.current();
      if (key === "ArrowLeft") handle.current?.turnBy(0.25);
      if (key === "ArrowRight") handle.current?.turnBy(-0.25);
      if (key === "+" || key === "=") handle.current?.zoomBy(0.85);
      if (key === "-") handle.current?.zoomBy(1.18);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [handle]);
}

/** What was tapped: a restaurant, or home. */
function PlaceCard({ id, onClose }: { id: string; onClose: () => void }) {
  const { data: catalogue } = useCatalogue();
  const { data: me } = useMe();
  const place = catalogue?.restaurants.find((each) => each.restaurant_id === id);
  if (!place && !(id === "home" && me)) return null;
  return (
    <section
      key={id}
      aria-label={place ? place.name : "Your home"}
      className="animate-rise absolute inset-x-3 bottom-20 mx-auto max-w-sm rounded-3xl bg-surface p-5 text-ink shadow-lift sm:inset-x-auto sm:top-24 sm:right-4 sm:bottom-auto sm:w-80"
    >
      <button
        type="button"
        aria-label="Close"
        onClick={onClose}
        className="absolute top-3 right-3 flex size-9 items-center justify-center rounded-full hover:bg-tint"
      >
        <X className="size-5" aria-hidden />
      </button>
      {place ? (
        <>
          <h2 className="mb-1 pr-9 text-xl font-bold">{place.name}</h2>
          <Facts place={place} />
          <p className="mt-2 text-sm font-semibold">
            {place.is_open ? (
              <>Open {hoursOf(place.open_hours)}</>
            ) : (
              <span className="text-danger">Closed now</span>
            )}
          </p>
          <Link
            viewTransition
            to={`/restaurants/${place.restaurant_id}`}
            className="mt-4 flex min-h-11 items-center justify-center rounded-full bg-turmeric-400 px-5 font-semibold text-on-accent shadow-card transition hover:bg-turmeric-300"
          >
            See the menu
          </Link>
        </>
      ) : (
        <>
          <h2 className="mb-1 pr-9 text-xl font-bold">Your home</h2>
          <p className="text-sm text-muted">
            Food comes to {me!.area ? `${me!.area}, ${me!.city}` : me!.city}.
          </p>
          <Link
            viewTransition
            to="/profile"
            className="mt-4 flex min-h-11 items-center justify-center rounded-full border border-line px-5 font-semibold transition hover:border-leaf-500"
          >
            Change where you are
          </Link>
        </>
      )}
    </section>
  );
}

/** The same choice as the sky button's, at hand, so that the town can be seen at every hour. */
function Times() {
  const choice = held.use();
  return (
    <div
      role="group"
      aria-label="Time of day and weather"
      className="absolute inset-x-0 bottom-0 flex gap-2 overflow-x-auto px-3 pt-2 pb-[max(env(safe-area-inset-bottom),0.875rem)] [justify-content:safe_center]"
    >
      {TIMES.map(([value, name]) => (
        <button
          key={value}
          type="button"
          aria-pressed={choice === value}
          onClick={(event) => reveal(() => held.set(value), event.currentTarget)}
          className={`min-h-10 shrink-0 rounded-full px-4 text-sm font-semibold whitespace-nowrap backdrop-blur transition ${choice === value ? "bg-turmeric-400 text-on-accent" : "bg-black/40 hover:bg-black/60"}`}
        >
          {name}
        </button>
      ))}
    </div>
  );
}
