import { Button } from "../ui/Button";
import { Dialog } from "../ui/Dialog";
import { switching, useCartChange } from "./change";

const close = () => switching.set(null);

/** An order comes from one restaurant, so a dish from another one needs a decision. */
export function SwitchRestaurant() {
  const open = switching.use();
  const change = useCartChange();
  if (!open) return null;

  return (
    <Dialog
      title="Start a new cart?"
      onClose={close}
      actions={
        <>
          <Button
            look="main"
            onClick={() => {
              change({ ...open.change, start_new_cart: true });
              close();
            }}
          >
            Empty it and add this
          </Button>
          <Button onClick={close}>Keep my cart</Button>
        </>
      }
    >
      <p className="text-muted">{open.question}</p>
    </Dialog>
  );
}
