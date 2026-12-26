/** Pages that are hardly more than one component. */

import { Link, useRouteError } from "react-router";

import { useCart } from "../api/queries";
import type { Cart } from "../api/types";
import { DishArt } from "../art/DishArt";
import { CartPanel } from "../cart/CartPanel";
import { MoreFrom } from "../dishes/MoreFrom";
import { Genie } from "../genie/Genie";
import { OrderAgain } from "../orders/Again";
import { Button } from "../ui/Button";
import { Empty } from "../ui/States";
import { useTitle } from "../ui/useTitle";

/** On a phone the chat fills the screen between the two bars. */
export function GeniePage() {
  useTitle("Genie");
  return (
    <div className="mx-auto flex h-[calc(100dvh-8.25rem-env(safe-area-inset-bottom))] max-w-4xl flex-col max-lg:-mx-4 max-lg:-mt-4 max-lg:-mb-44 max-lg:sm:-mx-7 max-lg:sm:-mt-6 lg:h-[calc(100dvh-7.5rem)]">
      <Genie heading="h1" withInput />
    </div>
  );
}

export function CartPage() {
  const { data: cart } = useCart();
  useTitle("Your cart");
  return (
    <div className="mx-auto max-w-xl">
      <h1 className="mb-5 text-3xl font-bold sm:text-4xl">Your cart</h1>
      <CartPanel />
      {cart?.restaurant_id && <WhatElse cart={cart} />}
      {cart?.items.length === 0 && (
        <div className="mt-8">
          <OrderAgain />
          <Link
            to="/"
            className="inline-flex min-h-11 items-center rounded-full bg-turmeric-400 px-5 font-semibold text-on-accent shadow-card hover:bg-turmeric-300"
          >
            Find food
          </Link>
        </div>
      )}
    </div>
  );
}

function WhatElse({ cart }: { cart: Cart }) {
  const left = cart.budget ? cart.budget - cart.total : Infinity;
  return (
    <div className="mt-8">
      <MoreFrom
        title={`More from ${cart.restaurant_name}`}
        note={cart.budget ? "Within what is left of your budget." : undefined}
        placeId={cart.restaurant_id!}
        without={cart.items.map((line) => line.name)}
        under={left}
        most={6}
      />
    </div>
  );
}

export function NotFound() {
  useTitle("Nothing here");
  return (
    <Empty
      heading="h1"
      title="There is nothing here"
      text="The address may have a typing mistake."
      art={<DishArt name="Idli Sambar" className="w-40" />}
    >
      <Link to="/" className="font-semibold text-brand underline">
        To the food
      </Link>
    </Empty>
  );
}

/** For a mistake in our own code, so that nobody has to look at an empty page. */
export function Broken() {
  const error = useRouteError();
  console.error(error);
  return (
    <main className="min-h-dvh bg-wash">
      <Empty
        heading="h1"
        title="Something broke on this page"
        text="Your cart and your orders are safe."
      >
        <Button look="main" onClick={() => window.location.assign("/")}>
          Start again
        </Button>
      </Empty>
    </main>
  );
}
