import { Lock, X } from "lucide-react";
import { useRef, useState, type Ref } from "react";
import { useNavigate } from "react-router";

import type { Person, Together } from "../api/types";
import { reviewing } from "../cart/change";
import { Button } from "../ui/Button";
import { Dialog } from "../ui/Dialog";
import { count, rupees, timeOf } from "../ui/format";
import { say } from "../ui/notice";
import { Places } from "./Places";
import { PlaceSign } from "./PlaceSign";
import { QrCode } from "./QrCode";
import { SendLink } from "./SendLink";
import { linkOf, sharing, useShare, useStopSharing, useTakeOff } from "./share";

const close = () => sharing.set(false);

/** The link to a cart, and everyone who came through it: a table with a free seat, the place the
 * food comes from, and the ways to ask someone over. */
export function ShareDialog({ together }: { together: Together }) {
  const { people, is_open, restaurant_id: placeId, restaurant_name: place } = together;
  const openAgain = useShare();
  const stop = useStopSharing();
  const problem = openAgain.error ?? stop.error;
  const total = people.reduce((sum, person) => sum + person.total, 0);
  const hasFriends = people.length > 1;
  const send = useRef<HTMLButtonElement>(null);
  const navigate = useNavigate();

  return (
    <Dialog
      title="Order together"
      onClose={close}
      actions={
        total === 0
          ? is_open && (
              <Button
                look="main"
                className="flex-1"
                onClick={() => {
                  close();
                  void navigate(placeId ? `/restaurants/${placeId}` : "/");
                }}
              >
                Choose your food
              </Button>
            )
          : hasFriends && (
              <Button
                look="main"
                className="flex-1"
                onClick={() => {
                  close();
                  reviewing.set({ leftOut: [] });
                }}
              >
                Review order for {rupees(total)}
              </Button>
            )
      }
    >
      <PlaceSign name={place} className="mb-3" />
      <Table
        people={people}
        isOpen={is_open}
        onInvite={is_open ? () => send.current?.click() : undefined}
      />
      {is_open ? (
        <Invite together={together} sendRef={send} />
      ) : (
        <div className="mt-4 rounded-2xl bg-warm px-5 py-4">
          <p>The link is closed. What your friends have chosen is still in the cart.</p>
          <Button
            look="main"
            className="mt-3"
            busy={openAgain.isPending}
            onClick={() => openAgain.mutate(undefined)}
          >
            Open it for another hour
          </Button>
        </div>
      )}
      {problem && (
        <p role="alert" className="mt-3 text-danger">
          {problem.message}
        </p>
      )}
      <p className="mt-5 flex items-center gap-2 text-sm text-muted">
        <Lock className="size-4 shrink-0" aria-hidden />
        Friends never see your address or budget.
      </p>
      {is_open && (
        <Button
          look="quiet"
          className="mt-2 -ml-5"
          busy={stop.isPending}
          onClick={() => stop.mutate()}
        >
          Close the link now
        </Button>
      )}
    </Dialog>
  );
}

const portions = (person: Person) => person.dishes.reduce((sum, dish) => sum + dish.quantity, 0);

interface TableProps {
  people: Person[];
  isOpen: boolean;
  onInvite?: () => void;
}

function Table({ people, isOpen, onInvite }: TableProps) {
  const [asked, setAsked] = useState("");
  const takeOff = useTakeOff();
  const leaving = people.find((person) => person.name === asked);
  const off = (name: string) =>
    takeOff.mutate(name, { onSuccess: () => say(`${name} is off the list.`) });

  return (
    <>
      <div className="overflow-hidden rounded-3xl bg-leaf-900 px-4 pt-3 pb-1 sm:px-7">
        <Places
          people={people}
          isOpen={isOpen}
          onInvite={onInvite}
          renderAction={(person) =>
            !person.is_you && (
              <button
                type="button"
                aria-label={`Take ${person.name} off the list`}
                aria-disabled={takeOff.isPending}
                onClick={() => {
                  if (takeOff.isPending) return;
                  if (portions(person)) setAsked(person.name);
                  else off(person.name);
                }}
                className="-my-1 -ml-0.5 rounded-full p-1.5 text-leaf-200 hover:bg-white/15 hover:text-white"
              >
                <X className="size-4" aria-hidden />
              </button>
            )
          }
        />
      </div>
      {leaving && (
        <div role="alert" className="mt-3 rounded-2xl bg-alert px-5 py-4">
          <p>
            Take {leaving.name} off the list? {count(portions(leaving), "portion")} will leave the
            cart, too.
          </p>
          <div className="mt-3 flex gap-3">
            <Button look="danger" busy={takeOff.isPending} onClick={() => off(leaving.name)}>
              Yes, take off
            </Button>
            <Button onClick={() => setAsked("")}>No</Button>
          </div>
        </div>
      )}
      {takeOff.error && (
        <p role="alert" className="mt-3 text-danger">
          {takeOff.error.message}
        </p>
      )}
    </>
  );
}

const Invite = ({ together, sendRef }: { together: Together; sendRef: Ref<HTMLButtonElement> }) => (
  <div className="mt-4 flex flex-col-reverse items-center gap-x-5 gap-y-4 sm:flex-row">
    <QrCode text={linkOf(together)} className="size-40 shrink-0 rounded-2xl border border-line" />
    <SendLink
      together={together}
      sendRef={sendRef}
      hint={`Or let them scan the code. It works until ${timeOf(together.open_until)}.`}
    />
  </div>
);
