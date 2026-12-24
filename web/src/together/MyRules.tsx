import { useState } from "react";

import type { FriendView } from "../api/types";
import { FoodFields } from "../people/ProfileFields";
import { Button } from "../ui/Button";
import { Dialog } from "../ui/Dialog";
import { Field, INPUT } from "../ui/Field";
import { listed } from "../ui/format";
import { say } from "../ui/notice";
import { useChangeFriend, type Joining } from "./friend";
import { ALLERGY_HINT } from "./JoinForm";

interface Props {
  seat: string;
  view: FriendView;
}

/** The friend's name in the corner. Behind it is what they told when they joined. */
export function MyRules({ seat, view }: Props) {
  const [isOpen, setOpen] = useState(false);
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="flex max-w-[55%] items-center gap-2 rounded-full py-1 pr-1 pl-4 font-semibold hover:bg-leaf-800"
      >
        <span className="truncate">{view.name}</span>
        <span className="sr-only">Change your name and what you eat</span>
        <span
          className="flex size-10 shrink-0 items-center justify-center rounded-full bg-turmeric-400 font-display text-xl font-bold text-ink"
          aria-hidden
        >
          {[...view.name][0]!.toUpperCase()}
        </span>
      </button>
      {isOpen && <Rules seat={seat} view={view} onClose={() => setOpen(false)} />}
    </>
  );
}

function Rules({ seat, view, onClose }: Props & { onClose: () => void }) {
  const { name, diet, allergens } = view;
  const [form, setForm] = useState<Joining>({ name, diet, allergens });
  const change = useChangeFriend(seat);
  const update = (changed: Partial<Joining>) => setForm({ ...form, ...changed });

  const save = () =>
    change.mutate(form, {
      onSuccess: ({ taken_out }) => {
        if (taken_out.length) say(`Taken out, because you can't have it: ${listed(taken_out)}.`);
        onClose();
      },
    });

  return (
    <Dialog title="About you" onClose={onClose}>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          if (!change.isPending) save();
        }}
        className="space-y-6"
      >
        <FoodFields form={form} onChange={update} hint={ALLERGY_HINT} />
        <Field label="Your name">
          <input
            required
            maxLength={30}
            value={form.name}
            onChange={(event) => update({ name: event.target.value })}
            className={INPUT}
          />
        </Field>
        {change.error && (
          <p role="alert" className="rounded-xl bg-chilli-50 px-4 py-3 text-chilli-600">
            {change.error.message}
          </p>
        )}
        <Button type="submit" look="main" busy={change.isPending} className="w-full">
          Save
        </Button>
      </form>
    </Dialog>
  );
}
