/** What the owner of a cart can do with its link. */

import { useMutation } from "@tanstack/react-query";

import { call } from "../api/client";
import { showTogether } from "../api/queries";
import type { Together } from "../api/types";
import { IN_TURN } from "../cart/change";
import { store } from "../store";
import { sayProblem } from "../ui/notice";

/** Whether the window with the link is open. */
export const sharing = store(false);

/** Makes a link, or opens the old one again, and shows it. Only an empty cart needs a restaurant. */
export const useShare = () =>
  useMutation({
    scope: IN_TURN, // a dish that was tapped a moment ago has to be in the cart by then
    mutationFn: (restaurantId?: string) =>
      call<Together>("POST", "/api/together", { restaurant_id: restaurantId }),
    onSuccess: (now) => {
      showTogether(now);
      sharing.set(true);
    },
    onError: sayProblem,
  });

export const useStopSharing = () =>
  useMutation({
    mutationFn: () => call<Together | null>("DELETE", "/api/together"),
    onSuccess: showTogether,
  });

export const useTakeOff = () =>
  useMutation({
    scope: IN_TURN,
    mutationFn: (name: string) =>
      call<Together | null>("DELETE", `/api/together/friends/${encodeURIComponent(name)}`),
    onSuccess: showTogether,
  });

export const linkOf = ({ code }: Together) => `${window.location.origin}/together/${code}`;
