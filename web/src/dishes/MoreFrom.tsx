import { useCatalogue } from "../api/queries";
import { DishArt } from "../art/DishArt";
import { AddToCart } from "../cart/AddToCart";
import { rupees } from "../ui/format";
import { orderable, otherKinds } from "./compare";
import { DishLink } from "./DishLink";

interface Props {
  title: string;
  /** Stands under the title. */
  note?: string;
  placeId: string;
  /** Names of dishes. Another size of one of them is nothing new. */
  without: string[];
  /** Rupees. */
  under?: number;
  most: number;
  /** In the window of another dish. */
  isWindow?: boolean;
}

/** Other food from the same kitchen, since an order comes from one. */
export function MoreFrom(props: Props) {
  const { title, note, placeId, without, under = Infinity, most, isWindow } = props;
  const { data: catalogue } = useCatalogue();
  const dishes = catalogue ? otherKinds(orderable(catalogue), placeId, without, under) : [];
  if (!dishes.length) return null;
  return (
    <section aria-label={title}>
      <h2 className="text-lg font-bold">{title}</h2>
      {note && <p className="text-sm text-muted">{note}</p>}
      <ul className="mt-2 grid gap-2 sm:grid-cols-2">
        {dishes.slice(0, most).map(({ dish }) => (
          <li
            key={dish.dish_id}
            className="relative flex items-center gap-2 rounded-2xl border border-line bg-surface p-2 pr-3"
          >
            <DishArt name={dish.name} className="size-12 shrink-0" />
            <div className="min-w-0 flex-1 leading-tight">
              <DishLink
                id={dish.dish_id}
                replace={isWindow}
                className="font-semibold after:absolute after:inset-0 after:rounded-2xl"
              >
                {dish.name}
              </DishLink>
              <p className="text-sm text-muted">{rupees(dish.price)}</p>
            </div>
            <span className="relative z-10">
              <AddToCart dish={dish} size="small" />
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
