import { ArrowLeft, UsersRound } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router";

import { useCart, useCatalogue, useMe } from "../api/queries";
import type { CatalogueDish } from "../api/types";
import { Photo } from "../art/Photo";
import { DishCard, LoadingDishes } from "../dishes/DishCard";
import { Menu } from "../dishes/Menu";
import { Facts } from "../dishes/RestaurantCard";
import { ask } from "../genie/chat";
import { Lamp } from "../genie/Lamp";
import { useShare } from "../together/share";
import { Button } from "../ui/Button";
import { hoursOf, kindOf } from "../ui/format";
import { Empty, Loading, Problem } from "../ui/States";
import { useTitle } from "../ui/useTitle";
import { useWide } from "../ui/useWide";

export function RestaurantPage() {
  const { id } = useParams();
  const { data: catalogue, error, refetch } = useCatalogue();
  const { data: me } = useMe();
  const { data: cart } = useCart();
  const share = useShare();
  const goTo = useNavigate();
  const isWide = useWide();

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
  function askGenie() {
    void ask(`What's good at ${place!.name}?`);
    if (!isWide) void goTo("/genie");
  }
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
      <header className="mb-6">
        <Gallery dishes={menu} isClosed={!place.is_open} />
        <div className="relative mx-3 -mt-10 rounded-3xl bg-white p-5 shadow-lift sm:mx-6 sm:p-6">
          <h1 className="mb-1 text-3xl font-extrabold sm:text-4xl">{place.name}</h1>
          <Facts place={place} />
          <p className="mt-3 font-semibold">
            {place.is_open ? (
              <>Open {hoursOf(place.open_hours)}</>
            ) : (
              <span className="text-chilli-600">
                Closed now. You can read the menu, but not order.
              </span>
            )}
          </p>
          <div className="mt-4 flex flex-wrap gap-2 empty:hidden">
            {place.is_open && (
              <Button look="leaf" onClick={askGenie}>
                <Lamp className="size-7 -my-1 -ml-2" />
                Ask Genie
              </Button>
            )}
            {canShare && (
              <Button busy={share.isPending} onClick={() => share.mutate(place.restaurant_id)}>
                <UsersRound className="size-4" aria-hidden />
                Order together
              </Button>
            )}
          </div>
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

/** Photos of what is on the menu, those that this person can have first. */
function Gallery({ dishes, isClosed }: { dishes: CatalogueDish[]; isClosed: boolean }) {
  const mine = dishes.toSorted((a, b) => Number(Boolean(a.blocked)) - Number(Boolean(b.blocked)));
  const kinds = [...new Map(mine.map((d) => [kindOf(d.name), d.name])).values()].slice(0, 4);
  return (
    <div
      className={`flex h-40 gap-1 overflow-hidden rounded-3xl bg-leaf-100 sm:h-60 ${isClosed ? "opacity-50 grayscale" : ""}`}
    >
      {kinds.map((name, i) => (
        <Photo
          key={name}
          name={name}
          className={`h-full min-w-0 flex-1 ${i > 1 ? "max-sm:hidden" : ""}`}
        />
      ))}
    </div>
  );
}
