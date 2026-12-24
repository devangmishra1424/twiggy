import { Copy, Share2, X } from "lucide-react";
import { useRef, useState } from "react";

import type { Person, Together } from "../api/types";
import { reviewing } from "../cart/change";
import { Button } from "../ui/Button";
import { copy, COPY_BY_HAND } from "../ui/copy";
import { Dialog } from "../ui/Dialog";
import { count, rupees, timeOf } from "../ui/format";
import { say } from "../ui/notice";
import { Places } from "./Places";
import { QrCode } from "./QrCode";
import { linkOf, sharing, useShare, useStopSharing, useTakeOff } from "./share";

const close = () => sharing.set(false);

/** The link to a cart, and everyone who came through it. */
export function ShareDialog({ together, place }: { together: Together; place: string }) {
  const { people, is_open } = together;
  const openAgain = useShare();
  const stop = useStopSharing();
  const problem = openAgain.error ?? stop.error;
  const total = people.reduce((sum, person) => sum + person.total, 0);
  const hasFriends = people.length > 1;

  return (
    <Dialog
      title="Order together"
      onClose={close}
      actions={
        hasFriends &&
        total > 0 && (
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
      {hasFriends ? (
        <Table people={people} isOpen={is_open} />
      ) : (
        <p className="text-muted">
          Friends choose on their own phones, without an account. It all lands in this cart, and you
          order for everyone.
        </p>
      )}
      {is_open ? (
        <Invite together={together} place={place} />
      ) : (
        <div className="mt-4 rounded-2xl bg-turmeric-100 px-5 py-4">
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
        <p role="alert" className="mt-3 text-chilli-600">
          {problem.message}
        </p>
      )}
      <p className="mt-5 text-sm text-muted">
        They see your first name, the restaurant and what everyone takes, but never your address or
        your budget. A dish that you can&apos;t have is only marked as not possible in this order.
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

function Table({ people, isOpen }: { people: Person[]; isOpen: boolean }) {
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
        <div role="alert" className="mt-3 rounded-2xl bg-chilli-50 px-5 py-4">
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
        <p role="alert" className="mt-3 text-chilli-600">
          {takeOff.error.message}
        </p>
      )}
    </>
  );
}

function Invite({ together, place }: { together: Together; place: string }) {
  const link = linkOf(together);
  const text = useRef<HTMLParagraphElement>(null);
  const [note, setNote] = useState("");

  async function take() {
    setNote((await copy(link, text.current!)) ? "Copied. Send it to your friends." : COPY_BY_HAND);
  }
  async function share() {
    try {
      await navigator.share({
        title: "Order together",
        text: `I'm ordering from ${place}. Choose what you want:`,
        url: link,
      });
    } catch (error) {
      if ((error as Error).name !== "AbortError") await take(); // it was closed without sending
    }
  }

  const canShare = "share" in navigator;
  return (
    <div className="mt-4 flex flex-col-reverse items-center gap-x-5 gap-y-4 sm:flex-row">
      <QrCode text={link} className="size-40 shrink-0 rounded-2xl border border-line" />
      <div className="w-full min-w-0 flex-1">
        <p ref={text} className="rounded-xl bg-leaf-50 px-3 py-2 text-sm wrap-anywhere select-all">
          {link}
        </p>
        <div className="mt-3 flex flex-wrap gap-2">
          {canShare && (
            <Button look="main" onClick={share}>
              <Share2 className="size-4" aria-hidden /> Send the link
            </Button>
          )}
          <Button look={canShare ? "line" : "main"} onClick={take}>
            <Copy className="size-4" aria-hidden /> Copy the link
          </Button>
        </div>
        <p role="status" className="mt-2 text-sm text-muted">
          {note || `Or let them scan the code. It works until ${timeOf(together.open_until)}.`}
        </p>
      </div>
    </div>
  );
}
