/** What a friend can do in someone else's order. They have no account, only a token for this one
 * link, and this browser keeps it. */

import { useMutation, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { ApiError, call } from "../api/client";
import { follow } from "../api/live";
import { queries, show } from "../api/queries";
import type { Diet, FriendMenu, FriendView, Invitation, PossiblePlace } from "../api/types";
import { isOvertaken, tappedNow, useTapped, type Tap } from "../cart/taps";
import { recall, remember } from "../store";
import { mention, say, sayProblem } from "../ui/notice";
import { portionsOf, whatIsNew, whoPicked } from "./news";

/** The token for a link, if someone has joined in this browser. */
export function useSeat(code: string) {
  const key = `twiggy-friend-${code}`;
  const [seat, setSeat] = useState(() => recall(key));
  useEffect(() => {
    const hear = (event: StorageEvent) => {
      if (event.key === key) setSeat(event.newValue); // joined or left in another tab
    };
    window.addEventListener("storage", hear);
    return () => window.removeEventListener("storage", hear);
  }, [key]);
  const sit = (token: string | null) => {
    remember(key, token);
    setSeat(token);
  };
  return [seat, sit] as const;
}

/** What someone tells about themselves to join. */
export interface Joining {
  name: string;
  diet: Diet;
  allergens: string[];
}

export const useInvitation = (code: string) =>
  useQuery({
    queryKey: ["invitation", code],
    queryFn: () => call<Invitation>("GET", `/api/together/${code}`, undefined, { as: null }),
  });

export const join = async (code: string, form: Joining) =>
  (await call<{ token: string }>("POST", `/api/together/${code}`, form, { as: null })).token;

const view = (seat: string) => ({
  queryKey: ["friend", seat],
  queryFn: () => call<FriendView>("GET", "/api/friend", undefined, { as: seat }),
});

const known = (seat: string) => queries.getQueryData<FriendView>(["friend", seat]);

function showView(seat: string, now: FriendView) {
  if ((known(seat)?.version ?? 0) <= now.version) show(["friend", seat], now);
}

/** Everyone's food and later the order, as they are at this moment. */
export function useFriendView(seat: string) {
  useEffect(
    () =>
      follow<FriendView>("/api/friend/live", {
        as: seat,
        take: (now) => take(seat, now),
        onRefused: () => void queries.invalidateQueries({ queryKey: ["friend", seat] }),
      }),
    [seat],
  );
  return useQuery(view(seat));
}

function take(seat: string, now: FriendView) {
  const before = known(seat);
  showView(seat, now);
  if (!before || before.version >= now.version || now.state !== "open") return;
  if (before.restaurant_id !== now.restaurant_id) sayWhere(before, now);
  else mention(takenOut(before, now) || whatIsNew(before.people, now.people));
}

/** The restaurant has been picked, changed, or is anybody's choice again. */
function sayWhere(before: FriendView, now: FriendView) {
  const picker = whoPicked(now.people);
  if (!now.restaurant_id) say("Nothing is left, so anyone can pick the restaurant again.");
  else if (!before.restaurant_id && picker)
    say(
      picker.is_you
        ? `You picked ${now.restaurant_name} for everyone.`
        : `${picker.name} picked ${now.restaurant_name}.`,
    );
  else say(`${now.host} is ordering from ${now.restaurant_name} now. Please choose again.`);
}

/** Only the owner of the cart can take out what is for someone else. */
function takenOut(before: FriendView, now: FriendView): string {
  const [had, have] = [before, now].map(({ people }) => people.find((one) => one.is_you));
  const gone = had?.dishes.find(
    ({ dish_id, quantity }) =>
      quantity > portionsOf(have, dish_id) && tappedNow(KEY, dish_id) === undefined,
  );
  return gone ? `${now.host} has taken out ${gone.name}.` : "";
}

/** It depends on what the friend and the owner can eat, so a change to either needs a new look.
 * `looking` is the menu to show while nobody has picked a restaurant. */
export function useFriendMenu(seat: string, now: FriendView | undefined, looking: string | null) {
  const { restaurant_id: picked, diet, allergens } = now ?? {};
  const place = picked ?? looking;
  return useQuery({
    queryKey: ["friend-menu", seat, place, diet, allergens],
    enabled: now?.state === "open" && place !== null,
    queryFn: async () => {
      const path = picked
        ? "/api/friend/menu"
        : `/api/friend/menu?restaurant_id=${encodeURIComponent(place!)}`;
      const menu = await call<FriendMenu>("GET", path, undefined, { as: seat });
      if (menu.restaurant_id === place) return menu.dishes;
      throw new ApiError("TRY_AGAIN", "The restaurant has just changed. Please try again.");
    },
    staleTime: 5 * 60_000,
    // The old menu stays until the new one is there, but not that of another restaurant.
    placeholderData: (old, query) => (query?.queryKey[2] === place ? old : undefined),
  });
}

/** Where the order could come from, while nobody has picked. */
export function useFriendPlaces(seat: string, now: FriendView | undefined) {
  const { diet, allergens } = now ?? {};
  return useQuery({
    queryKey: ["friend-places", seat, diet, allergens],
    enabled: now?.state === "open" && now.restaurant_id === null,
    queryFn: () => call<PossiblePlace[]>("GET", "/api/friend/places", undefined, { as: seat }),
    staleTime: 60_000,
  });
}

const KEY = "friend-cart";
const IN_TURN = { id: KEY };

/** Changes how many portions of a dish are for this friend. */
export function useChoose(seat: string) {
  const { mutate } = useMutation({
    mutationKey: [KEY],
    scope: IN_TURN,
    mutationFn: async (tap: Tap) => {
      const now = known(seat);
      if (now && isOvertaken(KEY, tap)) return now;
      return call<FriendView>("POST", "/api/friend/cart", tap, { as: seat });
    },
    onSuccess: (now) => {
      const before = known(seat);
      showView(seat, now);
      // If this answer is quicker than the live view, that brings nothing newer to tell.
      if (before && before.restaurant_id !== now.restaurant_id) sayWhere(before, now);
    },
    onError: (problem) => {
      sayProblem(problem);
      void queries.invalidateQueries({ queryKey: ["friend-menu"] }); // it may be out of date
    },
  });
  return mutate;
}

/** What was tapped last, or else what the server knows. */
export function usePortions(seat: string, dishId: string): number {
  const { data: now } = useQuery(view(seat));
  const tapped = useTapped(KEY, dishId);
  return tapped ?? mine(now, dishId);
}

const mine = (now: FriendView | undefined, dishId: string) =>
  portionsOf(
    now?.people.find((one) => one.is_you),
    dishId,
  );

export const portionsNow = (seat: string, dishId: string) =>
  tappedNow(KEY, dishId) ?? mine(known(seat), dishId);

/** After the last tap, so that "done" stays true. */
export const useChangeFriend = (seat: string) =>
  useMutation({
    scope: IN_TURN,
    mutationFn: (changed: Partial<Joining> & { is_done?: boolean }) =>
      call<FriendView>("PATCH", "/api/friend", changed, { as: seat }),
    onSuccess: (now) => showView(seat, now),
  });

export const useLeave = (seat: string) =>
  useMutation({
    scope: IN_TURN,
    mutationFn: () => call<void>("DELETE", "/api/friend", undefined, { as: seat }),
  });
