import { useCartChange, useQuantity } from "./change";
import { Counter, type Size } from "./Counter";

interface Props {
  dish: { dish_id: string; name: string };
  size?: Size;
}

export function AddToCart({ dish, size }: Props) {
  const change = useCartChange();
  return (
    <Counter
      dish={dish.name}
      quantity={useQuantity(dish.dish_id)}
      onChange={(quantity) => change({ dish_id: dish.dish_id, quantity })}
      size={size}
    />
  );
}
