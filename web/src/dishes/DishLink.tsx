import type { ReactNode } from "react";
import { Link, useLocation, useSearchParams } from "react-router";

import { withWord } from "./filters";

interface Props {
  id: string;
  /** From one dish to the next. Going back then closes the window, however many were in it. */
  replace?: boolean;
  className?: string;
  children: ReactNode;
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
      className={className}
    >
      {children}
    </Link>
  );
}
