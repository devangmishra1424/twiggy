import type { ReactNode } from "react";
import { Link, useLocation, useSearchParams } from "react-router";

import { holdPage } from "../ui/motion";
import { withWord } from "./filters";

interface Props {
  id: string;
  /** From one dish to the next. Going back then closes the window, however many were in it. */
  replace?: boolean;
  className?: string;
  children: ReactNode;
}

/** The photo of the card that was clicked grows into the photo of the window. */
function markForMorph(link: Element) {
  holdPage();
  document.querySelector("[data-morph=card]")?.removeAttribute("data-morph");
  link.closest("[data-dish]")?.querySelector("[data-photo]")?.setAttribute("data-morph", "card");
}

/** Opens the window of a dish above whatever page this is. */
export function DishLink({ id, replace, className, children }: Props) {
  const [address] = useSearchParams();
  const { state } = useLocation();
  return (
    <Link
      to={{ search: withWord(address, "dish", id).toString() }}
      // Closing it goes back one step, but only if a step led here and not a shared link.
      state={replace ? state : { isWindow: true }}
      replace={replace}
      preventScrollReset
      viewTransition
      onClick={(event) => markForMorph(event.currentTarget)}
      className={className}
    >
      {children}
    </Link>
  );
}
