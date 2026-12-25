import { ChefHat, House } from "lucide-react";

import type { OrderProgress } from "../api/types";
import scooter from "../assets/3d/scooter.webp";

/** The way from the kitchen to the door. The scooter only leaves when the food does. */
export function Road({ order }: { order: OrderProgress }) {
  const left = order.timeline.find((step) => step.status === "OUT_FOR_DELIVERY")?.at_minute ?? 0;
  const now = order.eta_minutes - order.minutes_left;
  const way = order.status === "DELIVERED" ? 1 : (now - left) / (order.eta_minutes - left);
  const share = Math.min(Math.max(way, 0), 1);
  // The middle of the scooter, which is 5rem wide and stays on the road at both ends.
  const place = `calc(2.5rem + (100% - 5rem) * ${share})`;

  return (
    <div className="flex items-end gap-2 text-leaf-900 sm:gap-3" aria-hidden>
      <Place>
        <ChefHat className="size-6" />
      </Place>
      <div className="relative h-18 flex-1">
        <div className="absolute inset-x-0 bottom-2 border-t-3 border-dashed border-white/35" />
        <div
          className="absolute bottom-2 left-0 border-t-3 border-turmeric-400 transition-[width] duration-1000"
          style={{ width: place }}
        />
        <img
          src={scooter}
          alt=""
          className={`absolute bottom-1 w-20 -translate-x-1/2 drop-shadow-[0_6px_6px_rgb(0_0_0/0.35)] transition-[left] duration-1000 ${order.status === "OUT_FOR_DELIVERY" ? "animate-ride" : ""}`}
          style={{ left: place }}
        />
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
