import { Bike, ChefHat, House } from "lucide-react";

import type { OrderProgress } from "../api/types";

/** The way from the kitchen to the door. The scooter only leaves when the food does. */
export function Road({ order }: { order: OrderProgress }) {
  const left = order.timeline.find((step) => step.status === "OUT_FOR_DELIVERY")?.at_minute ?? 0;
  const now = order.eta_minutes - order.minutes_left;
  const way = order.status === "DELIVERED" ? 1 : (now - left) / (order.eta_minutes - left);
  const share = Math.min(Math.max(way, 0), 1);
  // The middle of the scooter, which is 2.75rem wide and stays on the road at both ends.
  const place = `calc(1.375rem + (100% - 2.75rem) * ${share})`;

  return (
    <div className="flex items-center gap-3 text-leaf-900" aria-hidden>
      <Place>
        <ChefHat className="size-6" />
      </Place>
      <div className="relative h-12 flex-1">
        <div className="absolute inset-x-0 top-1/2 border-t-3 border-dashed border-white/40" />
        <div
          className="absolute top-1/2 left-0 border-t-3 border-turmeric-400 transition-[width] duration-1000"
          style={{ width: place }}
        />
        <div
          className="absolute top-1/2 flex size-11 -translate-1/2 items-center justify-center rounded-full bg-turmeric-400 transition-[left] duration-1000"
          style={{ left: place }}
        >
          <Bike className="size-6" />
        </div>
      </div>
      <Place>
        <House className="size-6" />
      </Place>
    </div>
  );
}

const Place = ({ children }: { children: React.ReactNode }) => (
  <span className="flex size-12 shrink-0 items-center justify-center rounded-2xl bg-leaf-100">
    {children}
  </span>
);
