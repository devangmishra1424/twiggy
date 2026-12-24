import { memo } from "react";

import type { CatalogueDish } from "../api/types";
import { Counter } from "../cart/Counter";
import { DishFrame, ownReason } from "../dishes/DishFrame";
import { useChoose, usePortions } from "./friend";

interface Props {
  dish: CatalogueDish;
  cuisine: string;
  seat: string;
}

export const FriendCard = memo(({ dish, cuisine, seat }: Props) => (
  <DishFrame
    dish={dish}
    cuisine={cuisine}
    problem={dish.blocked && `Not for you: ${dish.blocked}`}
    isGrey={dish.blocked !== null}
    why={ownReason(dish)}
    name={<span className="min-w-0">{dish.name}</span>}
  >
    {!dish.blocked && <MyPortions dish={dish} seat={seat} />}
  </DishFrame>
));

interface PortionsProps {
  dish: { dish_id: string; name: string };
  seat: string;
  size?: "small";
}

export function MyPortions({ dish, seat, size }: PortionsProps) {
  const choose = useChoose(seat);
  return (
    <Counter
      dish={dish.name}
      quantity={usePortions(seat, dish.dish_id)}
      onChange={(quantity) => choose({ dish_id: dish.dish_id, quantity })}
      size={size}
    />
  );
}
