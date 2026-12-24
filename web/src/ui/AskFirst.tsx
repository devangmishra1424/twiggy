import { useState, type ReactNode } from "react";

import { Button } from "./Button";
import { Dialog } from "./Dialog";

interface Props {
  /** What the button says, and how it looks, here and in the question. */
  name: string;
  look: "line" | "danger";
  title: string;
  text: ReactNode;
  yes: string;
  no: string;
  action: { mutate: () => void; reset: () => void; isPending: boolean; error: Error | null };
}

/** For something that can't be undone: a button with one question behind it. */
export function AskFirst({ name, look, title, text, yes, no, action }: Props) {
  const [isAsking, setAsking] = useState(false);
  const close = () => setAsking(false);
  return (
    <>
      <Button
        look={look}
        onClick={() => {
          action.reset(); // whatever went wrong the last time
          setAsking(true);
        }}
      >
        {name}
      </Button>
      {isAsking && (
        <Dialog
          title={title}
          onClose={close}
          actions={
            <>
              <Button
                look={look === "danger" ? "danger" : "main"}
                busy={action.isPending}
                onClick={() => action.mutate()}
              >
                {yes}
              </Button>
              <Button onClick={close}>{no}</Button>
            </>
          }
        >
          {action.error ? (
            <p role="alert" className="text-chilli-600">
              {action.error.message}
            </p>
          ) : (
            <p className="text-muted">{text}</p>
          )}
        </Dialog>
      )}
    </>
  );
}
