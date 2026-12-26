import {
  ChevronRight,
  Compass,
  MapPin,
  ReceiptText,
  ShoppingBag,
  UsersRound,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useRef, useLayoutEffect } from "react";
import {
  Link,
  NavLink,
  Outlet,
  ScrollRestoration,
  useLocation,
  useSearchParams,
} from "react-router";

import { useCart, useMe } from "./api/queries";
import { AskBar } from "./ask/AskBar";
import { followAddress } from "./ask/search";
import { skyBar } from "./ask/where";
import { CartDialogs } from "./cart/CartDialogs";
import { CartDock } from "./cart/CartDock";
import { CartPanel } from "./cart/CartPanel";
import { useLiveCart } from "./cart/live";
import { CompareTray } from "./compare/Compare";
import { DishWindow } from "./dishes/DishWindow";
import { Genie } from "./genie/Genie";
import { Lamp } from "./genie/Lamp";
import { SkyButton } from "./sky/SkyButton";
import { ThemeSwitch } from "./sky/ThemeSwitch";
import { count, rupees } from "./ui/format";
import { Logo } from "./ui/Logo";
import { bump } from "./ui/motion";
import { useWide } from "./ui/useWide";

/** The frame of every page. The cart and Genie stand beside it, or, on a phone, one tap away. */
export function Shell() {
  const isWide = useWide();
  const { pathname } = useLocation();
  useLiveCart();
  useCartHop();
  return (
    <>
      <a
        href="#content"
        className="sr-only rounded-full bg-turmeric-400 px-4 py-2 font-semibold text-on-accent focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50"
      >
        Skip to the content
      </a>
      <Header isWide={isWide} />
      <div className="mx-auto max-w-[110rem] lg:grid lg:grid-cols-[minmax(0,1fr)_25rem]">
        <main
          id="content"
          className="min-h-[calc(100dvh-4rem)] px-4 pt-4 pb-44 sm:px-7 sm:pt-6 lg:pb-12"
        >
          <Outlet />
        </main>
        {isWide && (
          <aside className="sticky top-16 flex h-[calc(100dvh-4rem)] flex-col gap-3 p-3 [container-type:size]">
            {pathname === "/genie" ? (
              <div className="flex max-h-full flex-col">
                <CartPanel isAside />
              </div>
            ) : (
              <>
                <Genie />
                {pathname !== "/cart" && <CartDock />}
              </>
            )}
          </aside>
        )}
      </div>
      {isWide ? (
        <div className="pointer-events-none fixed bottom-6 left-0 z-20 flex w-[calc(100%-25rem)] justify-center">
          <div className="w-full max-w-xl px-6">
            <CompareTray />
          </div>
        </div>
      ) : (
        <BottomBar />
      )}
      <DishWindow />
      <CartDialogs />
      <ScrollRestoration />
    </>
  );
}

/** The cart hops when something lands in it, whether from a tap, from Genie or from a friend. */
function useCartHop() {
  const { data: cart } = useCart();
  const portions = cart?.items.reduce((sum, line) => sum + line.quantity, 0);
  const before = useRef(portions);
  useEffect(() => {
    const isMore = portions !== undefined && portions > (before.current ?? Infinity);
    before.current = portions;
    if (!isMore) return;
    const hop = setTimeout(() => document.querySelectorAll("[data-cart]").forEach(bump), 550);
    return () => clearTimeout(hop);
  }, [portions]);
}

function Header({ isWide }: { isWide: boolean }) {
  const { data: me } = useMe();
  const { pathname } = useLocation();
  const [address] = useSearchParams();
  const isBarPassed = skyBar.use() === false;
  const words = pathname === "/" ? (address.get("q") ?? "") : "";
  useLayoutEffect(() => followAddress(words), [words]);
  // The one bar stands here wherever the sky's bar doesn't. Genie's own page has it at the foot.
  const hasBar = pathname === "/" ? isBarPassed : isWide && pathname !== "/genie";
  const isRoomy = isWide || !hasBar; // on a phone the bar takes the header for itself
  return (
    <header
      data-masthead
      className="sticky top-0 z-30 border-b border-line bg-surface/92 backdrop-blur-md"
    >
      <div className="mx-auto flex h-16 max-w-[110rem] items-center gap-2 px-4 sm:px-7">
        {isRoomy && (
          <Link
            to="/"
            viewTransition
            className="mr-2 flex shrink-0 items-center gap-2 font-display text-2xl font-extrabold text-brand-deep xl:mr-4"
          >
            <Logo /> <span className="max-sm:sr-only">Twiggy</span>
          </Link>
        )}
        {isWide && (
          <nav aria-label="Pages" className="flex shrink-0 gap-1">
            {[
              { to: "/", name: "Explore" },
              { to: "/plan", name: "Plan a meal" },
              { to: "/orders", name: "Orders" },
              { to: "/genie", name: "Genie" },
            ].map(({ to, name }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                viewTransition
                className={({ isActive }) =>
                  `rounded-full px-3 py-2 font-semibold whitespace-nowrap transition xl:px-4 ${isActive ? "bg-tint text-brand-deep" : "text-muted hover:bg-wash hover:text-ink"}`
                }
              >
                {name}
              </NavLink>
            ))}
          </nav>
        )}
        {hasBar && (
          <search className="mx-auto block w-full max-w-md min-w-0 animate-rise">
            <AskBar place="header" words={words} />
          </search>
        )}
        {isRoomy && (
          <>
            <div className="ml-auto flex items-center gap-0.5 sm:gap-1.5">
              <SkyButton />
              <ThemeSwitch />
            </div>
            {me && (
              <Link
                to="/profile"
                viewTransition
                className="flex min-w-0 items-center gap-2.5 rounded-full py-1 pr-1 pl-3 hover:bg-wash"
              >
                <MapPin className="size-4 shrink-0 text-leaf-600" aria-hidden />
                {/* Beside the bar, the address only has room on a very wide screen. */}
                <span
                  className={`min-w-0 truncate text-sm font-semibold ${hasBar ? "max-2xl:sr-only" : ""}`}
                >
                  <span className="sr-only">Your profile. Delivering to </span>
                  {me.address}
                </span>
                <span
                  className="flex size-9 shrink-0 items-center justify-center rounded-full bg-turmeric-400 font-display text-lg font-bold text-on-accent"
                  aria-hidden
                >
                  {me.name[0]?.toUpperCase()}
                </span>
              </Link>
            )}
          </>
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
  const hasStrip = isChoosing && portions > 0;
  // Above the bar, and clear of Genie's lamp, which stands out of it: the way to the cart, and
  // over it the dishes to compare.
  return (
    <div data-tab-bar className="fixed inset-x-0 bottom-0 z-30">
      <div
        className={`pointer-events-none absolute inset-x-3 ${hasStrip ? "bottom-[calc(100%+4.75rem)]" : "bottom-[calc(100%+1.25rem)]"}`}
      >
        <CompareTray />
      </div>
      <nav
        aria-label="Pages"
        className="grid grid-cols-5 bg-surface pb-[env(safe-area-inset-bottom)] shadow-bar"
      >
        {hasStrip && (
          <Link
            to="/cart"
            viewTransition
            className="absolute inset-x-3 bottom-[calc(100%+1.25rem)] flex animate-rise items-center justify-between rounded-full bg-turmeric-400 px-5 py-3 font-semibold text-on-accent shadow-lift"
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
        <Tab to="/plan" icon={UsersRound} name="Plan" />
        <NavLink
          to="/genie"
          viewTransition
          className={({ isActive }) =>
            `flex h-17 flex-col items-center justify-end gap-0.5 pb-1.5 text-sm ${isActive ? "font-semibold text-brand" : "text-muted"}`
          }
        >
          {({ isActive }) => (
            <>
              <span
                className={`-mt-7 rounded-full bg-surface p-1 transition ${isActive ? "shadow-lift ring-2 ring-turmeric-400" : "shadow-card"}`}
              >
                <Lamp className="size-12" />
              </span>
              Genie
            </>
          )}
        </NavLink>
        <Tab to="/cart" icon={ShoppingBag} name="Cart" badge={portions} isCart />
        <Tab to="/orders" icon={ReceiptText} name="Orders" />
      </nav>
    </div>
  );
}

interface TabProps {
  to: string;
  icon: LucideIcon;
  name: string;
  badge?: number;
  /** Where things fly to. */
  isCart?: boolean;
}

const Tab = ({ to, icon: Icon, name, badge = 0, isCart }: TabProps) => (
  <NavLink
    to={to}
    end={to === "/"}
    viewTransition
    data-cart={isCart || undefined}
    className={({ isActive }) =>
      `flex h-17 flex-col items-center justify-end gap-0.5 pb-1.5 text-sm ${isActive ? "font-semibold text-brand" : "text-muted"}`
    }
  >
    <span className="relative">
      <Icon className="size-6" aria-hidden />
      {badge > 0 && (
        <span className="absolute -top-1.5 -right-3 min-w-5 rounded-full bg-turmeric-400 px-1 text-center text-xs leading-5 font-bold text-on-accent">
          {badge}
        </span>
      )}
    </span>
    {name}
  </NavLink>
);
