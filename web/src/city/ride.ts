/** An order on its way, as the city shows it. */

import { useOrders } from "../api/queries";
import type { Order } from "../api/types";
import { isOver, useLiveOrder, wayOf } from "../orders/live";
import type { Ride } from "./engine";

export const rideOf = (order: Order): Ride => ({
  restaurantId: order.restaurant_id,
  stage:
    order.status === "DELIVERED"
      ? "delivered"
      : order.status === "OUT_FOR_DELIVERY"
        ? "riding"
        : "cooking",
  share: wayOf(order),
});

/** The person's order that is still coming, kept up to date, or none. */
export function useRide(): Ride | null {
  const { data: orders = [] } = useOrders();
  const coming = orders.find((order) => !isOver(order));
  const { data: now = coming } = useLiveOrder(coming?.order_id ?? "");
  return now && !isOver(now) ? rideOf(now) : null;
}
