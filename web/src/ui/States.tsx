/** What a screen shows while there is nothing to show: loading, empty, or gone wrong. */

import { useEffect, useState, type ReactNode } from "react";

import { Button } from "./Button";

const SLOW = 3000;

/** The free server sleeps when nobody visits. Whoever wakes it should know why it takes long. */
export function Loading({ children }: { children: ReactNode }) {
  const [isSlow, setSlow] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setSlow(true), SLOW);
    return () => clearTimeout(timer);
  }, []);
  return (
    <div aria-busy>
      <p role="status" className={isSlow ? "mb-4 text-muted" : "sr-only"}>
        {isSlow ? "The kitchen is waking up. This can take up to a minute." : "Loading"}
      </p>
      {children}
    </div>
  );
}

interface EmptyProps {
  title: string;
  /** "h1" if there is nothing else on the page. */
  heading?: "h1" | "h2";
  text?: ReactNode;
  art?: ReactNode;
  children?: ReactNode;
}

export function Empty({ title, heading: Heading = "h2", text, art, children }: EmptyProps) {
  return (
    <div className="mx-auto flex max-w-md flex-col items-center gap-3 py-10 text-center">
      {art}
      <Heading className="text-2xl font-bold">{title}</Heading>
      {text && <p className="text-muted">{text}</p>}
      {children && <div className="mt-2 flex flex-wrap justify-center gap-3">{children}</div>}
    </div>
  );
}

/** Only for a page that knows nothing yet. What is known stays, even if a later look at it fails. */
export function Problem({ error, onRetry }: { error: Error; onRetry: () => void }) {
  return (
    <Empty title="That didn't work" text={error.message}>
      <Button look="main" onClick={onRetry}>
        Try again
      </Button>
    </Empty>
  );
}
