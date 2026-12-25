/** The city of the person's restaurants, drawn in 3D under their sky. Loaded only where it is
 * shown, so that no page waits for it. */

import "./city.css";

import { House } from "lucide-react";
import {
  useEffect,
  useImperativeHandle,
  useLayoutEffect,
  useMemo,
  useRef,
  type ReactNode,
  type Ref,
} from "react";

import { useCatalogue } from "../api/queries";
import type { Catalogue } from "../api/types";
import { useSky } from "../sky/sky";
import { useCalm } from "../ui/useCalm";
import { CityEngine, type Frame, type Ride, type View } from "./engine";
import { PLACES, type Shop } from "./town";

export interface CityHandle {
  turnBy(angle: number): void;
  zoomBy(factor: number): void;
}

export interface CityProps {
  view: View;
  /** The restaurant that must be among those shown. */
  include?: string;
  /** Name only this shop, and home. */
  only?: string;
  ride?: Ride | null;
  /** The shop, or "home", to look at closely. */
  picked?: string | null;
  /** With a name over each place, to tap. */
  isNamed?: boolean;
  onPick?: (id: string | null) => void;
  onFail?: () => void;
  handle?: Ref<CityHandle>;
}

/** Where the island goes on each canvas. */
const FRAMES: Record<View, (width: number, height: number) => Frame> = {
  // Beside the words where there is room, above them where there isn't.
  hero: (width, height) =>
    width >= 768
      ? { x: width * 0.45, y: 0, width: width * 0.55, height }
      : { x: 0, y: 0, width, height: 216 },
  full: (width, height) => ({ x: 0, y: 48, width, height: height - 176 }),
  order: (width, height) => ({ x: 0, y: 0, width, height }),
};

/** The nearest, the open ones first. The town is the same on every page; the one asked for takes
 * the last plot if it isn't among them. */
function shopsOf(catalogue: Catalogue | undefined, include?: string): Shop[] {
  const all = (catalogue?.restaurants ?? []).toSorted(
    (a, b) => Number(b.is_open) - Number(a.is_open) || a.distance_km - b.distance_km,
  );
  const shown = all.slice(0, PLACES);
  const wanted = all.find((r) => r.restaurant_id === include);
  if (wanted && !shown.includes(wanted)) shown[shown.length - 1] = wanted;
  return shown.map((r) => ({
    id: r.restaurant_id,
    name: r.name,
    cuisine: r.cuisine,
    rating: r.rating,
    isOpen: r.is_open,
  }));
}

/** A name over a place. It can be tapped where there is something to do with it. */
function Name({
  place,
  isFirst = false,
  isPicked = false,
  onPick,
  className,
  children,
}: {
  place: string;
  isFirst?: boolean;
  isPicked?: boolean;
  onPick?: (id: string) => void;
  className: string;
  children: ReactNode;
}) {
  const marks = { "data-place": place, "data-first": isFirst || isPicked ? 1 : undefined };
  return onPick ? (
    <button
      type="button"
      aria-pressed={isPicked}
      className={className}
      onClick={() => onPick(place)}
      {...marks}
    >
      {children}
    </button>
  ) : (
    <span className={className} {...marks}>
      {children}
    </span>
  );
}

export default function City({ view, include, ride = null, picked = null, ...rest }: CityProps) {
  const { data: catalogue } = useCatalogue();
  const { phase, looks } = useSky();
  const isCalm = useCalm();
  const shops = useMemo(() => shopsOf(catalogue, include), [catalogue, include]);
  const city = catalogue?.city ?? "";
  // The town is built anew only when what stands in it changes.
  const made = shops.length ? shops.map((s) => `${s.id}${s.isOpen ? "" : "!"}`).join() : "";
  const host = useRef<HTMLDivElement>(null);
  const names = useRef<HTMLDivElement>(null);
  const engine = useRef<CityEngine>(null);
  const latest = useRef({ shops, mood: { phase, looks }, ride, picked, ...rest });
  useLayoutEffect(() => {
    latest.current = { shops, mood: { phase, looks }, ride, picked, ...rest };
  });

  useEffect(() => {
    if (!made) return;
    const now = latest.current;
    let town: CityEngine;
    try {
      town = new CityEngine(host.current!, {
        city,
        shops: now.shops,
        mood: now.mood,
        view,
        isCalm,
        frame: FRAMES[view],
        onPick: (id) => latest.current.onPick?.(id),
      });
    } catch {
      now.onFail?.(); // no 3D after all, as on some old machines
      return;
    }
    town.setLabels(names.current);
    town.setRide(now.ride);
    town.focus(now.picked);
    engine.current = town;
    return () => {
      engine.current = null;
      town.dispose();
    };
  }, [made, city, view, isCalm]);

  // A change that opens out in a circle from a tap is shown whole, not eased in.
  useEffect(
    () => engine.current?.setMood({ phase, looks }, "reveal" in document.documentElement.dataset),
    [phase, looks],
  );
  useEffect(() => engine.current?.focus(picked), [picked]);
  const { restaurantId, stage, share = 0 } = ride ?? {};
  useEffect(
    () => engine.current?.setRide(restaurantId && stage ? { restaurantId, stage, share } : null),
    [restaurantId, stage, share],
  );
  useImperativeHandle(rest.handle, () => ({
    turnBy: (angle) => engine.current?.turnBy(angle),
    zoomBy: (factor) => engine.current?.zoomBy(factor),
  }));

  return (
    <>
      <div ref={host} className="absolute inset-0" />
      {rest.isNamed && (
        <div ref={names} className="pointer-events-none absolute inset-0 overflow-hidden">
          <Name place="home" isFirst onPick={rest.onPick} className="city-name city-name-home">
            <House className="size-3.5" aria-hidden />
            Your home
          </Name>
          {shops
            .filter((shop) => !rest.only || shop.id === rest.only)
            .map((shop) => (
              <Name
                key={shop.id}
                place={shop.id}
                isPicked={picked === shop.id}
                onPick={rest.onPick}
                className="city-name"
              >
                {shop.name}
              </Name>
            ))}
        </div>
      )}
    </>
  );
}
