/** The city behind the greeting: beside the words on a wide screen, above them on a phone. A tap
 * on a place, or on the button, opens it full screen. */

import { Rotate3d } from "lucide-react";
import { Link, useNavigate } from "react-router";

import { LazyCity } from "./LazyCity";
import { useRide } from "./ride";

export function HeroCity({ onFail }: { onFail: () => void }) {
  const goTo = useNavigate();
  const ride = useRide();
  return (
    <>
      <div className="absolute inset-0 overflow-hidden rounded-[inherit]" data-city="hero">
        <LazyCity
          view="hero"
          include={ride?.restaurantId}
          ride={ride}
          onFail={onFail}
          onPick={(id) => void goTo(id ? `/city?place=${id}` : "/city", { viewTransition: true })}
        />
        {/* Keeps the words easy to read where the town comes near them. */}
        <div className="pointer-events-none absolute inset-y-0 left-0 hidden w-3/5 bg-linear-to-r from-(--sky-top) via-(--sky-top)/50 to-transparent @3xl:block" />
      </div>
      <Link
        viewTransition
        to="/city"
        className="absolute top-44 right-3 z-10 flex min-h-10 items-center gap-1.5 rounded-full bg-black/45 px-3.5 text-sm font-semibold backdrop-blur transition hover:bg-black/60 @3xl:top-auto @3xl:right-4 @3xl:bottom-4"
      >
        <Rotate3d className="size-4" aria-hidden />
        Explore in 3D
      </Link>
    </>
  );
}
