import { Check, ChevronUp } from "lucide-react";
import { useState } from "react";

import type { FriendView, Person } from "../api/types";
import { Button } from "../ui/Button";
import { Dialog } from "../ui/Dialog";
import { count, rupees } from "../ui/format";
import { VegMark } from "../ui/marks";
import { sayProblem } from "../ui/notice";
import { MyPortions } from "./FriendCard";
import { useChangeFriend } from "./friend";

interface Props {
  seat: string;
  view: FriendView;
}

/** Always in sight: what this friend has, and the button that says that it is all. */
export function Bar({ seat, view }: Props) {
  const me = view.people.find((one) => one.is_you)!;
  const [isOpen, setOpen] = useState(false);
  const change = useChangeFriend(seat);
  const say = (is_done: boolean) => change.mutate({ is_done }, { onError: sayProblem });
  const portions = me.dishes.reduce((sum, dish) => sum + dish.quantity, 0);

  return (
    <section
      aria-label="Your part"
      data-bar
      className="fixed inset-x-0 bottom-0 z-20 mx-auto max-w-2xl bg-turmeric-300 text-on-accent pb-[env(safe-area-inset-bottom)] shadow-lift sm:rounded-t-3xl"
    >
      <div className="flex min-h-18 items-center gap-3 px-4 py-2 sm:px-7">
        {portions ? (
          <button
            type="button"
            onClick={() => setOpen(true)}
            className="-ml-2 flex min-w-0 flex-1 items-center gap-2 rounded-2xl px-2 py-1 text-left leading-tight hover:bg-turmeric-400"
          >
            <span className="min-w-0">
              <strong className="block font-display text-xl tabular-nums">
                {rupees(me.total)}
              </strong>
              <span className="text-sm">
                {count(portions, "portion")} for you{me.is_done && ", done"}
              </span>
            </span>
            <ChevronUp className="size-5 shrink-0" aria-hidden />
            <span className="sr-only">Show what you have chosen</span>
          </button>
        ) : (
          <p className="min-w-0 flex-1 leading-tight">
            <strong className="block font-semibold">
              {me.is_done ? "Nothing for you this time" : "Nothing chosen yet"}
            </strong>
            {me.is_done && <span className="text-sm">{view.host} knows.</span>}
          </p>
        )}
        {me.is_done ? (
          <Button busy={change.isPending} onClick={() => say(false)}>
            Not done yet
          </Button>
        ) : (
          <Button
            look={portions ? "leaf" : "line"}
            busy={change.isPending}
            onClick={() => say(true)}
          >
            {portions > 0 && <Check className="size-4" aria-hidden />}
            {portions ? "I'm done" : "Nothing for me"}
          </Button>
        )}
      </div>
      {isOpen && portions > 0 && <Mine me={me} seat={seat} onClose={() => setOpen(false)} />}
    </section>
  );
}

interface MineProps {
  me: Person;
  seat: string;
  onClose: () => void;
}

const Mine = ({ me, seat, onClose }: MineProps) => (
  <Dialog title="What you have chosen" onClose={onClose}>
    <ul className="divide-y divide-line">
      {me.dishes.map((dish) => (
        <li key={dish.dish_id} className="flex items-center gap-3 py-2.5">
          <VegMark type={dish.veg_type} className="size-4" />
          <div className="min-w-0 flex-1 leading-tight">
            <p className="font-semibold">{dish.name}</p>
            <p className="text-sm text-muted tabular-nums">{rupees(dish.line_total)}</p>
          </div>
          <MyPortions dish={dish} seat={seat} size="small" />
        </li>
      ))}
    </ul>
    <p className="mt-2 flex items-baseline justify-between border-t border-dashed border-leaf-300 pt-3">
      <span>Your part</span>
      <strong className="font-display text-xl tabular-nums">{rupees(me.total)}</strong>
    </p>
  </Dialog>
);
