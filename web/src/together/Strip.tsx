import { ChevronRight, UsersRound } from "lucide-react";

import type { Together } from "../api/types";
import { areAllDone } from "./news";
import { count, listed, timeOf } from "../ui/format";
import { Faces } from "./Faces";
import { sharing } from "./share";

/** Who else adds to this cart. A tap shows the link again. */
export function Strip({ together }: { together: Together }) {
  const friends = together.people.slice(1);
  return (
    <button
      type="button"
      onClick={() => sharing.set(true)}
      className="mx-3 mt-2 flex items-center gap-3 rounded-2xl bg-leaf-100 px-3 py-2 text-left leading-tight transition hover:bg-leaf-200"
    >
      {friends.length ? <Faces people={friends} /> : <UsersRound className="size-6" aria-hidden />}
      <span className="min-w-0 flex-1">
        <strong className="block font-semibold wrap-anywhere">{whatTheyDo(together)}</strong>
        <span className="text-sm text-muted">
          {together.is_open ? `Open until ${timeOf(together.open_until)}` : "The link is closed"}
        </span>
      </span>
      <ChevronRight className="size-5 shrink-0 text-leaf-600" aria-hidden />
    </button>
  );
}

function whatTheyDo(together: Together): string {
  const friends = together.people.slice(1);
  const choosing = friends.filter((friend) => !friend.is_done);
  if (!friends.length) return "Nobody has joined yet";
  if (areAllDone(together.people)) return "Everyone is done";
  if (!together.is_open) return `With food for ${named(friends.map((friend) => friend.name))}`;
  const are = choosing.length === 1 ? "is" : "are";
  return `${named(choosing.map((friend) => friend.name))} ${are} choosing`;
}

const named = (names: string[]) =>
  names.length > 2 ? count(names.length, "friend") : listed(names);
