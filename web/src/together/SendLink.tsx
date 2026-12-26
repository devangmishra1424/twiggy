import { Copy, Share2 } from "lucide-react";
import { useRef, useState, type ReactNode, type Ref } from "react";

import type { Together } from "../api/types";
import { Button } from "../ui/Button";
import { copy, COPY_BY_HAND } from "../ui/copy";
import { linkOf } from "./share";

interface Props {
  together: Together;
  hint?: string;
  /** The button that passes the link on, for whatever else wants to press it. */
  sendRef?: Ref<HTMLButtonElement>;
  /** More buttons. */
  children?: ReactNode;
}

/** The link, and how to pass it on. */
export function SendLink({ together, hint = "", sendRef, children }: Props) {
  const link = linkOf(together);
  const { restaurant_name: place } = together;
  const text = useRef<HTMLParagraphElement>(null);
  const [note, setNote] = useState("");

  async function take() {
    setNote((await copy(link, text.current!)) ? "Copied. Send it to your friends." : COPY_BY_HAND);
  }
  async function share() {
    try {
      await navigator.share({
        title: "Order together",
        text: place
          ? `I'm ordering from ${place}. Choose what you want:`
          : "Let's order together. Choose what you want:",
        url: link,
      });
    } catch (error) {
      if ((error as Error).name !== "AbortError") await take(); // it was closed without sending
    }
  }

  const canShare = "share" in navigator;
  return (
    <div className="w-full min-w-0 flex-1">
      <p ref={text} className="rounded-xl bg-wash px-3 py-2 text-sm wrap-anywhere select-all">
        {link}
      </p>
      <div className="mt-3 flex flex-wrap gap-2">
        {canShare && (
          <Button look="main" ref={sendRef} onClick={share}>
            <Share2 className="size-4" aria-hidden /> Send the link
          </Button>
        )}
        <Button
          look={canShare ? "line" : "main"}
          ref={canShare ? undefined : sendRef}
          onClick={take}
        >
          <Copy className="size-4" aria-hidden /> Copy the link
        </Button>
        {children}
      </div>
      <p role="status" className={`text-sm text-muted ${note || hint ? "mt-2" : ""}`}>
        {note || hint}
      </p>
    </div>
  );
}
