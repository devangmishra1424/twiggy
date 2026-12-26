/** An order's own picture: the city, with the scooter on its way from the kitchen to the door.
 * Where the city can't be drawn, and for an order long done, the simple road. */

import { useState } from "react";

import { useCatalogue } from "../api/queries";
import type { Order } from "../api/types";
import { isOver } from "../orders/live";
import { Road } from "../orders/Road";
import { LazyCity } from "./LazyCity";
import { rideOf } from "./ride";
import { useHasCity } from "./support";

export function OrderCity({ order }: { order: Order }) {
  const hasCity = useHasCity();
  const { data: catalogue } = useCatalogue();
  const [hasFailed, setHasFailed] = useState(false);
  // Watching it arrive is worth the picture. An order that was done before the page opened isn't.
  const [wasComing] = useState(() => !isOver(order));
  const isElsewhere =
    catalogue && !catalogue.restaurants.some((r) => r.restaurant_id === order.restaurant_id);
  if (!hasCity || hasFailed || !wasComing || isElsewhere) return <Road order={order} />;
  return (
    <div
      data-city="order"
      className="bg-sky relative -mx-3 -mb-3 h-64 overflow-hidden rounded-2xl sm:-mx-5 sm:-mb-5 sm:h-80"
    >
      <LazyCity
        view="order"
        include={order.restaurant_id}
        only={order.restaurant_id}
        isNamed
        ride={rideOf(order)}
        onFail={() => setHasFailed(true)}
      />
    </div>
  );
}
