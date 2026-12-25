import "@fontsource/mukta/400.css";
import "@fontsource/mukta/600.css";
import "@fontsource/mukta/700.css";
import "@fontsource-variable/bricolage-grotesque";
import "@fontsource-variable/figtree";
import "./index.css";

import { QueryClientProvider } from "@tanstack/react-query";
import { lazy, StrictMode, Suspense } from "react";
import { createRoot } from "react-dom/client";
import { createBrowserRouter, Navigate, RouterProvider } from "react-router";

import { queries } from "./api/queries";
import { token } from "./api/session";
import { Paints } from "./art/vessels";
import { Explore } from "./pages/Explore";
import { LogIn } from "./pages/LogIn";
import { OrderPage } from "./pages/OrderPage";
import { Orders } from "./pages/Orders";
import { PlanPage } from "./pages/PlanPage";
import { ProfilePage } from "./pages/ProfilePage";
import { RestaurantPage } from "./pages/RestaurantPage";
import { SignUp } from "./pages/SignUp";
import { Broken, CartPage, GeniePage, NotFound } from "./pages/small";
import { Start } from "./pages/Start";
import { Shell } from "./Shell";
import { PageWeather } from "./sky/PageWeather";
import { SkyTheme } from "./sky/SkyTheme";
import { Notices } from "./ui/notice";

/** Everything but logging in needs a login. The address stays, so the page opens right after it. */
const Inside = () => (token.use() ? <Shell /> : <Start />);

/** Someone who is logged in has no use for these two forms. */
const Door = ({ to: Form }: { to: typeof LogIn }) =>
  token.use() ? <Navigate to="/" replace /> : <Form />;

/** The whole screen, so it stands outside the frame of the other pages. */
const CityPage = lazy(async () => ({ default: (await import("./pages/CityPage")).CityPage }));
const Signed = () =>
  token.use() ? (
    <Suspense fallback={<div className="bg-sky fixed inset-0" />}>
      <CityPage />
    </Suspense>
  ) : (
    <Start />
  );

/** Only for friends with a link, so nobody else has to load it. */
const TogetherPage = lazy(async () => ({
  default: (await import("./pages/TogetherPage")).TogetherPage,
}));

const PhotoCredits = lazy(async () => ({
  default: (await import("./pages/PhotoCredits")).PhotoCredits,
}));

const router = createBrowserRouter([
  { path: "/login", element: <Door to={LogIn} />, errorElement: <Broken /> },
  { path: "/signup", element: <Door to={SignUp} />, errorElement: <Broken /> },
  {
    path: "/together/:code",
    element: (
      <Suspense>
        <TogetherPage />
      </Suspense>
    ),
    errorElement: <Broken />,
  },
  { path: "/city", element: <Signed />, errorElement: <Broken /> },
  {
    path: "/photos",
    element: (
      <Suspense>
        <PhotoCredits />
      </Suspense>
    ),
    errorElement: <Broken />,
  },
  {
    element: <Inside />,
    errorElement: <Broken />,
    children: [
      { path: "/", element: <Explore /> },
      { path: "/restaurants/:id", element: <RestaurantPage /> },
      { path: "/plan", element: <PlanPage /> },
      { path: "/genie", element: <GeniePage /> },
      { path: "/cart", element: <CartPage /> },
      { path: "/orders", element: <Orders /> },
      { path: "/orders/:id", element: <OrderPage /> },
      { path: "/profile", element: <ProfilePage /> },
      { path: "*", element: <NotFound /> },
    ],
  },
]);

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queries}>
      <SkyTheme />
      <PageWeather />
      <Paints />
      <RouterProvider router={router} />
      <Notices />
    </QueryClientProvider>
  </StrictMode>,
);
