import {
  ChevronRight,
  Compass,
  MapPin,
  ReceiptText,
  ShoppingBag,
  Sparkles,
  type LucideIcon,
} from "lucide-react";
import { Link, NavLink, Outlet, ScrollRestoration, useLocation } from "react-router";

import { useCart, useMe } from "./api/queries";
import { CartDialogs } from "./cart/CartDialogs";
import { CartPanel } from "./cart/CartPanel";
import { useLiveCart } from "./cart/live";
import { DishWindow } from "./dishes/DishWindow";
import { Genie } from "./genie/Genie";
import { count, rupees } from "./ui/format";
import { Logo } from "./ui/Logo";
import { useWide } from "./ui/useWide";

/** The frame of every page. The cart and Genie stand beside it, or, on a phone, one tap away. */
export function Shell() {
  const isWide = useWide();
  const { pathname } = useLocation();
  useLiveCart();
  return (
    <>
      <a
        href="#content"
        className="sr-only rounded-full bg-turmeric-400 px-4 py-2 font-semibold focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50"
      >
        Skip to the content
      </a>
      <Header isWide={isWide} />
      <div className="mx-auto max-w-[110rem] lg:grid lg:grid-cols-[minmax(0,1fr)_25rem]">
        <main
          id="content"
          className="min-h-[calc(100dvh-4rem)] rounded-t-4xl bg-leaf-50 px-4 pt-6 pb-44 sm:px-7 lg:rounded-tl-none lg:pb-12"
        >
          <Outlet />
        </main>
        {isWide && (
          <aside className="sticky top-16 flex h-[calc(100dvh-4rem)] flex-col gap-3 px-3 pb-3 [container-type:size]">
            {pathname !== "/cart" && (
              <div className="flex max-h-1/2 shrink-0 flex-col">
                <CartPanel isAside />
              </div>
            )}
            {pathname !== "/genie" && <Genie />}
          </aside>
        )}
      </div>
      {!isWide && <BottomBar />}
      <DishWindow />
      <CartDialogs />
      <ScrollRestoration />
    </>
  );
}

function Header({ isWide }: { isWide: boolean }) {
  const { data: me } = useMe();
  return (
    <header className="sticky top-0 z-30 bg-leaf-900 text-white">
      <div className="mx-auto flex h-16 max-w-[110rem] items-center gap-2 px-4 sm:px-7">
        <Link to="/" className="mr-4 flex items-center gap-2 font-display text-2xl font-bold">
          <Logo /> Twiggy
        </Link>
        {isWide && (
          <nav aria-label="Pages" className="flex gap-1">
            {[
              { to: "/", name: "Explore" },
              { to: "/orders", name: "Orders" },
              { to: "/genie", name: "Genie" },
            ].map(({ to, name }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                className={({ isActive }) =>
                  `rounded-full px-4 py-2 font-semibold transition ${isActive ? "bg-leaf-800 text-turmeric-400" : "hover:bg-leaf-800"}`
                }
              >
                {name}
              </NavLink>
            ))}
          </nav>
        )}
        {me && (
          <Link
            to="/profile"
            className="ml-auto flex min-w-0 items-center gap-2.5 rounded-full py-1 pr-1 pl-3 hover:bg-leaf-800"
          >
            <MapPin className="size-4 shrink-0 text-turmeric-400" aria-hidden />
            <span className="min-w-0 truncate text-sm">
              <span className="sr-only">Your profile. Delivering to </span>
              {me.address}
            </span>
            <span
              className="flex size-9 shrink-0 items-center justify-center rounded-full bg-turmeric-400 font-display text-lg font-bold text-ink"
              aria-hidden
            >
              {me.name[0]?.toUpperCase()}
            </span>
          </Link>
        )}
      </div>
    </header>
  );
}

function BottomBar() {
  const { data: cart } = useCart();
  const { pathname } = useLocation();
  const portions = cart?.items.reduce((sum, line) => sum + line.quantity, 0) ?? 0;
  const isChoosing = ["/", "/plan"].includes(pathname) || pathname.startsWith("/restaurants/");
  return (
    <nav
      aria-label="Pages"
      className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-4 border-t border-leaf-800 bg-leaf-900 pb-[env(safe-area-inset-bottom)] text-white"
    >
      {isChoosing && portions > 0 && (
        <Link
          to="/cart"
          className="absolute inset-x-4 bottom-[calc(100%+0.5rem)] flex animate-rise items-center justify-between rounded-full bg-turmeric-400 px-5 py-3 font-semibold text-ink shadow-lift"
        >
          <span>
            {count(portions, "portion")}, {rupees(cart!.total)}
          </span>
          <span className="flex items-center gap-1">
            View cart <ChevronRight className="size-5" aria-hidden />
          </span>
        </Link>
      )}
      <Tab to="/" icon={Compass} name="Explore" />
      <Tab to="/genie" icon={Sparkles} name="Genie" />
      <Tab to="/cart" icon={ShoppingBag} name="Cart" badge={portions} />
      <Tab to="/orders" icon={ReceiptText} name="Orders" />
    </nav>
  );
}

interface TabProps {
  to: string;
  icon: LucideIcon;
  name: string;
  badge?: number;
}

const Tab = ({ to, icon: Icon, name, badge = 0 }: TabProps) => (
  <NavLink
    to={to}
    end={to === "/"}
    className={({ isActive }) =>
      `flex h-17 flex-col items-center justify-center gap-0.5 text-sm ${isActive ? "font-semibold text-turmeric-400" : "text-leaf-200"}`
    }
  >
    <span className="relative">
      <Icon className="size-6" aria-hidden />
      {badge > 0 && (
        <span className="absolute -top-1.5 -right-3 min-w-5 rounded-full bg-turmeric-400 px-1 text-center text-xs leading-5 font-bold text-ink">
          {badge}
        </span>
      )}
    </span>
    {name}
  </NavLink>
);
