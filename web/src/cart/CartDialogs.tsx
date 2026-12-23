import { useEffect } from "react";

import { Button } from "../ui/Button";
import { Dialog } from "../ui/Dialog";
import { deciding, reviewing } from "./change";
import { ReviewOrder } from "./ReviewOrder";

/** What the cart has to ask, above whatever page is open. One question at a time. */
export function CartDialogs() {
  const question = deciding.use();
  const review = reviewing.use();
  // Whoever logs in next has another cart.
  useEffect(
    () => () => {
      deciding.set(null);
      reviewing.set(null);
    },
    [],
  );

  if (question) return <StartNewCart {...question} />;
  if (review) return <ReviewOrder leftOut={review.leftOut} onClose={() => reviewing.set(null)} />;
  return null;
}

const close = () => deciding.set(null);

/** An order comes from one restaurant, so sometimes the old cart has to go. */
function StartNewCart({ question, yes, go }: { question: string; yes: string; go: () => void }) {
  return (
    <Dialog
      title="Start a new cart?"
      onClose={close}
      actions={
        <>
          <Button
            look="main"
            onClick={() => {
              go();
              close();
            }}
          >
            {yes}
          </Button>
          <Button onClick={close}>Keep my cart</Button>
        </>
      }
    >
      <p className="text-muted">{question}</p>
    </Dialog>
  );
}
