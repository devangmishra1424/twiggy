import { ArrowLeft } from "lucide-react";
import { Link, useParams } from "react-router";

import { useCatalogue } from "../api/queries";
import { DishCard, DishGrid, LoadingDishes } from "../dishes/DishCard";
import { FilterBar } from "../dishes/FilterBar";
import { filterDishes, readFilters, readSort, useAddress, withoutFilters } from "../dishes/filters";
import { Facts } from "../dishes/RestaurantCard";
import { tintOf } from "../dishes/tints";
import { DishArt } from "../art/DishArt";
import { Button } from "../ui/Button";
import { count } from "../ui/format";
import { Empty, Loading, Problem } from "../ui/States";
import { useTitle } from "../ui/useTitle";

export function RestaurantPage() {
  const { id } = useParams();
  const { data: catalogue, error, refetch } = useCatalogue();
  const [address, changeAddress] = useAddress();

  const place = catalogue?.restaurants.find((r) => r.restaurant_id === id);
  useTitle(place?.name ?? "Restaurant");

  if (!catalogue) {
    return error ? (
      <Problem error={error} onRetry={refetch} />
    ) : (
      <Loading>
        <div className="loading mb-6 h-40" />
        <LoadingDishes />
      </Loading>
    );
  }
  if (!place) {
    return (
      <Empty
        heading="h1"
        title="We can't find this restaurant"
        text={`None in ${catalogue.city} has this address.`}
      >
        <Link to="/" className="font-semibold text-leaf-700 underline">
          See what there is
        </Link>
      </Empty>
    );
  }

  const menu = catalogue.dishes.filter((dish) => dish.restaurant_id === id);
  const mine = menu.filter((dish) => !dish.blocked);
  const blocked = menu.filter((dish) => dish.blocked);
  const shown = filterDishes(mine, readFilters(address), readSort(address), () => place.cuisine);

  return (
    <div className="mx-auto max-w-6xl">
      <Link
        to="/"
        className="mb-3 inline-flex items-center gap-1 py-1 font-semibold text-leaf-700 hover:underline"
      >
        <ArrowLeft className="size-4" aria-hidden /> All food
      </Link>
      <header
        className={`relative mb-5 overflow-hidden rounded-3xl p-6 sm:p-8 ${tintOf(place.cuisine)}`}
      >
        {menu[0] && (
          <DishArt
            name={(mine[0] ?? menu[0]).name}
            className="absolute -right-8 -bottom-16 w-52 sm:right-4 sm:-bottom-20 sm:w-72"
          />
        )}
        <div className="relative max-w-[65%] sm:max-w-md">
          <h1 className="mb-1 text-3xl font-bold sm:text-4xl">{place.name}</h1>
          <Facts place={place} />
          <p className="mt-3 font-semibold">
            {place.is_open ? (
              <>Open, {place.open_hours.replace("-", " to ")}</>
            ) : (
              <span className="text-chilli-600">
                Closed now. You can read the menu, but not order.
              </span>
            )}
          </p>
        </div>
      </header>

      {mine.length > 0 && <FilterBar dishes={mine} left={shown.length} />}
      <h2 className="mt-6 mb-3 text-2xl font-bold">
        {count(shown.length, "dish", "dishes")} for you
      </h2>
      {mine.length === 0 && (
        <Empty
          title="Nothing here for you"
          text="Every dish on this menu breaks a rule in your profile."
        />
      )}
      {mine.length > 0 && shown.length === 0 && (
        <Empty title="No dish fits all these filters">
          <Button look="main" onClick={() => changeAddress(withoutFilters)}>
            Clear the filters
          </Button>
        </Empty>
      )}
      <DishGrid>
        {shown.map((dish) => (
          <DishCard key={dish.dish_id} dish={dish} place={place} showPlace={false} />
        ))}
      </DishGrid>

      {blocked.length > 0 && (
        <details className="mt-8" open={mine.length === 0}>
          <summary className="mb-3 text-lg font-semibold">
            {count(blocked.length, "dish", "dishes")} not for you
          </summary>
          <DishGrid>
            {blocked.map((dish) => (
              <DishCard key={dish.dish_id} dish={dish} place={place} showPlace={false} />
            ))}
          </DishGrid>
        </details>
      )}
    </div>
  );
}
