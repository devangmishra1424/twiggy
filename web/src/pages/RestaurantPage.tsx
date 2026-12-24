import { ArrowLeft, UsersRound } from "lucide-react";
import { Link, useParams } from "react-router";

import { useCart, useCatalogue, useMe } from "../api/queries";
import { DishArt } from "../art/DishArt";
import { DishCard, LoadingDishes } from "../dishes/DishCard";
import { Menu } from "../dishes/Menu";
import { Facts } from "../dishes/RestaurantCard";
import { tintOf } from "../dishes/tints";
import { useShare } from "../together/share";
import { Button } from "../ui/Button";
import { Empty, Loading, Problem } from "../ui/States";
import { useTitle } from "../ui/useTitle";

export function RestaurantPage() {
  const { id } = useParams();
  const { data: catalogue, error, refetch } = useCatalogue();
  const { data: me } = useMe();
  const { data: cart } = useCart();
  const share = useShare();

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
  const picture = menu.find((dish) => !dish.blocked) ?? menu[0];
  // Friends add to the cart as it is, so it can't be for another restaurant.
  const canShare = place.is_open && (!cart?.items.length || cart.restaurant_id === id);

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
        {picture && (
          <DishArt
            name={picture.name}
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
          {canShare && (
            <Button
              className="mt-4"
              busy={share.isPending}
              onClick={() => share.mutate(place.restaurant_id)}
            >
              <UsersRound className="size-4" aria-hidden />
              Order together
            </Button>
          )}
        </div>
      </header>

      <Menu
        dishes={menu}
        cuisine={place.cuisine}
        budget={me?.budget}
        nothing="Every dish on this menu breaks a rule in your profile."
        renderCard={(dish) => (
          <DishCard key={dish.dish_id} dish={dish} place={place} showPlace={false} />
        )}
      />
    </div>
  );
}
