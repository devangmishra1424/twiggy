import { useEffect } from "react";

import { useCart } from "../api/queries";
import { CartPanel } from "./CartPanel";
import { cartOpen } from "./change";

/** The cart under Genie. It keeps out of the way until it is opened, and then lies over Genie. */
export function CartDock() {
  const { data: cart } = useCart();
  const isEmpty = !cart?.items.length;
  const isOpen = cartOpen.use() && !isEmpty;
  useEffect(() => {
    if (cart && !cart.items.length) cartOpen.set(false);
  }, [cart]);
  useEffect(() => {
    if (!isOpen) return;
    const close = (event: KeyboardEvent) => {
      // An open dialog takes Escape for itself.
      if (event.key === "Escape" && !document.querySelector("dialog[open]")) cartOpen.set(false);
    };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [isOpen]);
  return (
    <div className="relative shrink-0">
      {isOpen && <div aria-hidden className="h-18" />}
      <div
        className={`flex flex-col ${isOpen ? "absolute inset-x-0 bottom-0 z-10 max-h-[calc(100cqh-1.5rem)] animate-rise rounded-3xl shadow-lift" : ""}`}
      >
        <CartPanel
          isAside
          isBrief={!isOpen && !isEmpty}
          onShow={() => cartOpen.set(true)}
          onHide={isOpen ? () => cartOpen.set(false) : undefined}
        />
      </div>
    </div>
  );
}
