import { useEffect } from "react";

import { useCart, useTogether } from "../api/queries";
import { sharing } from "../together/share";
import { ShareDialog } from "../together/ShareDialog";
import { Button } from "../ui/Button";
import { Dialog } from "../ui/Dialog";
import { deciding, reviewing } from "./change";
import { ReviewOrder } from "./ReviewOrder";

/** What the cart has to ask, above whatever page is open. One question at a time. */
export function CartDialogs() {
  const question = deciding.use();
  const review = reviewing.use();
  const isSharing = sharing.use();
  const together = useTogether();
  const { data: cart } = useCart();
  const hasNothingToShare = isSharing && !together;
  useEffect(() => {
    if (hasNothingToShare) sharing.set(false); // it was ordered, perhaps on another device
  }, [hasNothingToShare]);
  // Whoever logs in next has another cart.
  useEffect(
    () => () => {
      deciding.set(null);
      reviewing.set(null);
      sharing.set(false);
    },
    [],
  );

  if (question) return <StartNewCart {...question} />;
  if (review) return <ReviewOrder leftOut={review.leftOut} onClose={() => reviewing.set(null)} />;
  if (isSharing && together)
    return <ShareDialog together={together} place={cart?.restaurant_name ?? "Twiggy"} />;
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
