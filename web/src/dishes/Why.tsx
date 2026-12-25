/** Why this dish: when it comes, what it is like, and whether it suits this person. */

import {
  Check,
  Clock,
  Flame,
  Sparkles,
  TriangleAlert,
  Wallet,
  type LucideIcon,
} from "lucide-react";
import { useState, type ReactNode } from "react";

import { useMe } from "../api/queries";
import type { CatalogueDish, Restaurant } from "../api/types";
import { hoursOf, listed, rupees, timeOf } from "../ui/format";
import { HEAT, VEG, VegMark } from "../ui/marks";

export function Why({ dish, place }: { dish: CatalogueDish; place: Restaurant }) {
  const { data: me } = useMe();
  const theirs = dish.allergens.filter((one) => me?.allergens.includes(one));
  const over = me?.budget ? dish.price - me.budget : null;
  const [opened] = useState(Date.now); // the panel counts from when it was opened
  const arrives = timeOf(new Date(opened + dish.eta_minutes * 60_000).toISOString());
  return (
    <ul className="space-y-2 rounded-2xl bg-leaf-50 p-3 text-sm leading-snug">
      <Line icon={Clock}>
        <strong>
          About {dish.eta_minutes} min, around {arrives}.
        </strong>{" "}
        {dish.prep_minutes} to cook, {dish.eta_minutes - dish.prep_minutes} on the way. {place.name}{" "}
        is open {hoursOf(place.open_hours)}.
      </Line>
      <Line icon={Flame}>
        <span className="flex items-center gap-2">
          <span aria-hidden className="flex h-1.5 w-20 overflow-hidden rounded-full bg-line">
            <span className="bg-chilli-600" style={{ width: `${20 * dish.spice_level}%` }} />
          </span>
          {HEAT[dish.spice_level]}, {dish.spice_level} of 5
        </span>
      </Line>
      <li className="flex gap-2.5">
        <VegMark type={dish.veg_type} className="mt-0.5 size-4" />
        <span>
          {VEG[dish.veg_type]}
          {dish.jain_friendly && ", fine for Jains"}
        </span>
      </li>
      <Line icon={theirs.length ? TriangleAlert : Check}>
        {theirs.length
          ? `Contains ${listed(theirs)}, which you avoid`
          : me?.allergens.length
            ? `Free of ${listed(me.allergens, "and")}`
            : "You avoid no allergens"}
      </Line>
      {over !== null && (
        <Line icon={Wallet}>
          {over > 0
            ? `${rupees(over)} over your usual ${rupees(me!.budget!)}`
            : `${rupees(-over)} under your usual ${rupees(me!.budget!)}`}
        </Line>
      )}
      {dish.why.length > 0 && <Line icon={Sparkles}>{dish.why.join(". ")}</Line>}
    </ul>
  );
}

const Line = ({ icon: Icon, children }: { icon: LucideIcon; children: ReactNode }) => (
  <li className="flex gap-2.5">
    <Icon className="mt-0.5 size-4 shrink-0 text-leaf-600" aria-hidden />
    <span className="min-w-0">{children}</span>
  </li>
);
