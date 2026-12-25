import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";

import { useMe } from "../api/queries";
import { FoodFields } from "../people/ProfileFields";
import { recall, remember } from "../store";
import { Button } from "../ui/Button";
import { Field, INPUT } from "../ui/Field";
import { join, type Joining } from "./friend";

const KEY = "twiggy-friend"; // what someone typed the last time, for the next link

export const ALLERGY_HINT = "Dishes with one of these can't be added for you.";

function fromLastTime(): Joining | null {
  try {
    return JSON.parse(recall(KEY) ?? "null");
  } catch {
    return null;
  }
}

interface Props {
  code: string;
  host: string;
  /** Nobody has picked a restaurant yet, so there is no menu to see. */
  isFree: boolean;
  onJoined: (seat: string) => void;
}

export function JoinForm({ code, host, isFree, onJoined }: Props) {
  const { data: me } = useMe();
  const [typed, setTyped] = useState<Partial<Joining>>(() => fromLastTime() ?? {});
  const isOwner = me?.name.split(" ")[0] === host;
  const form: Joining = {
    name: typed.name ?? (isOwner ? "" : (me?.name.split(" ")[0] ?? "")),
    diet: typed.diet ?? me?.diet ?? "nonveg",
    allergens: typed.allergens ?? me?.allergens ?? [],
  };
  const change = (changed: Partial<Joining>) => setTyped({ ...typed, ...changed });
  const joining = useMutation({
    mutationFn: () => join(code, form),
    onSuccess: (seat) => {
      remember(KEY, JSON.stringify(form));
      onJoined(seat);
    },
  });

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        joining.mutate();
      }}
      className="space-y-8"
    >
      {isOwner && (
        <p className="rounded-2xl bg-warm px-5 py-3">
          Is this your own link? Then{" "}
          <Link to="/cart" className="font-semibold underline">
            choose in your own cart
          </Link>
          .
        </p>
      )}
      <Field label="Your name" hint="No account needed. Everyone in this order sees your name.">
        <input
          required
          maxLength={30}
          autoComplete="name"
          value={form.name}
          onChange={(event) => change({ name: event.target.value })}
          className={`${INPUT} sm:max-w-sm`}
        />
      </Field>
      <FoodFields form={form} onChange={change} hint={ALLERGY_HINT} />
      {joining.error && (
        <p role="alert" className="rounded-xl bg-alert px-4 py-3 text-danger">
          {joining.error.message}
        </p>
      )}
      <div>
        <Button type="submit" look="main" busy={joining.isPending} className="w-full sm:w-auto">
          {isFree ? "Join and see restaurants" : "Join and see the menu"}
        </Button>
        <p className="mt-3 text-sm text-muted">
          Nobody is told what you can&apos;t eat, not even {host}.
        </p>
      </div>
    </form>
  );
}
