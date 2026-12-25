/** Everything about one dish, above whatever page is open. It stands in the address, so the back
 * button closes it and a shared link opens it. */

import { Check, Clock, Flame, Sparkles, Star, TriangleAlert, type LucideIcon } from "lucide-react";
import { useEffect, useRef, type ReactNode } from "react";
import { Link, useLocation, useNavigate, useSearchParams } from "react-router";

import { useCatalogue, useMe } from "../api/queries";
import type { Catalogue, CatalogueDish } from "../api/types";
import { Photo } from "../art/Photo";
import { photoOf } from "../art/photos";
import { AddToCart } from "../cart/AddToCart";
import { Button } from "../ui/Button";
import { Dialog } from "../ui/Dialog";
import { kindOf, listed, rupees } from "../ui/format";
import { HEAT, VEG, VegMark } from "../ui/marks";
import { holdPage } from "../ui/motion";
import { differences, orderable, sameDish, type Choice } from "./compare";
import { DishLink } from "./DishLink";
import { withWord } from "./filters";
import { MoreFrom } from "./MoreFrom";

export function DishWindow() {
  const [address] = useSearchParams();
  const id = address.get("dish");
  return id && <Window key={id} id={id} />;
}

function Window({ id }: { id: string }) {
  const { data: catalogue } = useCatalogue();
  const [, setAddress] = useSearchParams();
  const { state } = useLocation();
  const goTo = useNavigate();
  const isClosing = useRef(false);
  const dish = catalogue?.dishes.find((one) => one.dish_id === id);

  useEffect(() => {
    if (!dish) return;
    const page = document.title;
    document.title = `${dish.name} | Twiggy`;
    return () => {
      document.title = page;
    };
  }, [dish]);

  function close() {
    if (isClosing.current) return; // a second click would go back one more page
    isClosing.current = true;
    holdPage();
    // Scrolled out of sight, the photo has nowhere to shrink back from.
    const photo = document.querySelector<HTMLElement>("dialog [data-morph=window]");
    if (photo && photo.closest("dialog > div")!.scrollTop > photo.clientHeight / 2)
      delete photo.dataset.morph;
    if (state?.isWindow) void goTo(-1);
    else
      setAddress((now) => withWord(now, "dish", ""), { replace: true, preventScrollReset: true });
  }

  if (!catalogue) return null; // the page behind it says what is going on
  if (!dish)
    return (
      <Dialog
        title="We can't find this dish"
        onClose={close}
        actions={
          <Button look="main" onClick={close}>
            See what there is
          </Button>
        }
      >
        <p className="text-muted">No menu in {catalogue.city} has it.</p>
      </Dialog>
    );
  return <About dish={dish} catalogue={catalogue} onClose={close} />;
}

interface AboutProps {
  dish: CatalogueDish;
  catalogue: Catalogue;
  onClose: () => void;
}

function About({ dish, catalogue, onClose }: AboutProps) {
  const place = catalogue.restaurants.find((r) => r.restaurant_id === dish.restaurant_id)!;
  const choices = orderable(catalogue);
  const { here, elsewhere } = sameDish(choices, { dish, place });
  const isBetter = (one: Choice) => differences(one.dish, dish).good.length > 0;
  const canOrder = place.is_open && !dish.blocked;
  return (
    <Dialog
      title={dish.name}
      onClose={onClose}
      cover={
        <>
          <Photo
            morph="window"
            name={dish.name}
            className={`h-48 sm:h-64 ${canOrder ? "" : "opacity-60 grayscale"}`}
          />
          {photoOf(dish.name) && (
            <p className="absolute bottom-2 left-3 rounded-full bg-black/60 px-2.5 py-0.5 text-xs text-white">
              Photo for illustration
            </p>
          )}
        </>
      }
      head={
        <p className="mt-1">
          <Link
            viewTransition
            to={`/restaurants/${place.restaurant_id}`}
            className="font-semibold underline-offset-2 hover:underline"
          >
            {place.name}
          </Link>
          <span className="block text-sm text-muted">
            {place.cuisine}, {place.distance_km} km away
          </span>
        </p>
      }
      actions={
        <div className="flex flex-1 items-center justify-between gap-4 pt-3">
          <strong className="font-display text-3xl">{rupees(dish.price)}</strong>
          {canOrder ? (
            <AddToCart dish={dish} size="large" />
          ) : (
            <span className="text-right font-semibold text-danger">
              {dish.blocked ? `Not for you: ${dish.blocked}` : "Closed now"}
            </span>
          )}
        </div>
      }
    >
      <InWords dish={dish} />
      <Others
        title={`Also at ${place.name}`}
        dish={dish}
        choices={here.filter(isBetter).slice(0, 3)}
        name={(one) => one.dish.name}
      />
      <Others
        title={`${kindOf(dish.name)} elsewhere`}
        dish={dish}
        choices={elsewhere}
        name={(one) => one.place.name}
      />
      {place.is_open && (
        <div className="mt-6">
          <MoreFrom
            title={`More from ${place.name}`}
            placeId={place.restaurant_id}
            without={[dish.name]}
            most={4}
            isWindow
          />
        </div>
      )}
    </Dialog>
  );
}

function InWords({ dish }: { dish: CatalogueDish }) {
  const { data: me } = useMe();
  const isSafe = !dish.allergens.some((one) => me?.allergens.includes(one));
  return (
    <ul className="grid gap-x-6 gap-y-2 sm:grid-cols-2">
      <li className="flex gap-2.5">
        <VegMark type={dish.veg_type} className="mt-1 size-4" />
        {VEG[dish.veg_type]}
        {dish.jain_friendly && ", fine for Jains"}
      </li>
      <Fact icon={Clock}>
        About {dish.eta_minutes} min: {dish.prep_minutes} to cook,{" "}
        {dish.eta_minutes - dish.prep_minutes} on the way
      </Fact>
      <Fact icon={Star}>Rated {dish.rating.toFixed(1)} of 5</Fact>
      <Fact icon={Flame}>
        {HEAT[dish.spice_level]}
        {dish.spice_level > 0 && `, ${dish.spice_level} of 5`}
      </Fact>
      <Fact icon={isSafe ? Check : TriangleAlert}>
        {dish.allergens.length ? `Contains ${listed(dish.allergens)}` : "No listed allergens"}
        {isSafe && !!dish.allergens.length && !!me?.allergens.length
          ? `. No ${listed(me.allergens, "or")}`
          : ""}
      </Fact>
      {dish.why.length > 0 && !dish.blocked && <Fact icon={Sparkles}>{dish.why.join(". ")}</Fact>}
    </ul>
  );
}

const Fact = ({ icon: Icon, children }: { icon: LucideIcon; children: ReactNode }) => (
  <li className="flex gap-2.5">
    <Icon className="mt-1 size-4 shrink-0 text-leaf-600" aria-hidden />
    <span>{children}</span>
  </li>
);

interface OthersProps {
  title: string;
  dish: CatalogueDish;
  choices: Choice[];
  name: (choice: Choice) => string;
}

/** What is better about them, and what is not. */
function Others({ title, dish, choices, name }: OthersProps) {
  if (!choices.length) return null;
  return (
    <section aria-label={title} className="mt-6">
      <h2 className="mb-1 text-lg font-bold">{title}</h2>
      <ul className="divide-y divide-line">
        {choices.map((choice) => {
          const { good, bad } = differences(choice.dish, dish);
          return (
            <li key={choice.dish.dish_id} className="relative py-2 leading-snug hover:bg-wash">
              <p className="flex items-baseline justify-between gap-4">
                <DishLink
                  id={choice.dish.dish_id}
                  replace
                  className="font-semibold after:absolute after:inset-0"
                >
                  {name(choice)}
                </DishLink>
                <span className="font-semibold tabular-nums">{rupees(choice.dish.price)}</span>
              </p>
              <p className="text-sm first-letter:uppercase">
                <span className="font-semibold text-brand">{good.join(", ")}</span>
                <span className="text-muted">
                  {good.length > 0 && bad.length > 0 && ", but "}
                  {bad.join(", ")}
                  {!good.length && !bad.length && "About the same"}
                </span>
              </p>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
