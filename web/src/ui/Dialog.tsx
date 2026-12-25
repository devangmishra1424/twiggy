import { X } from "lucide-react";
import { useLayoutEffect, useRef, type ReactNode } from "react";

interface Props {
  title: string;
  onClose: () => void;
  children: ReactNode;
  /** Its buttons, which stay in sight while a long text scrolls. */
  actions?: ReactNode;
  /** A photo across the top. */
  cover?: ReactNode;
  /** What stands under the title. */
  head?: ReactNode;
  /** For things side by side. */
  wide?: boolean;
}

/** The browser's own dialog: it keeps the focus inside and closes with Escape. */
export function Dialog({ title, onClose, children, actions, cover, head, wide }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  // A layout effect ends while the dialog is still on the page. Only then does closing it give the
  // focus back to the button that opened it.
  useLayoutEffect(() => {
    const element = dialog.current!;
    element.showModal();
    return () => element.close();
  }, []);

  const close = (className: string) => (
    <button
      type="button"
      onClick={onClose}
      aria-label="Close"
      className={`rounded-full p-2 ${className}`}
    >
      <X aria-hidden />
    </button>
  );
  return (
    <dialog
      ref={dialog}
      aria-label={title}
      closedby="any" // a click beside it closes it, too
      onCancel={(event) => {
        event.preventDefault(); // it closes when React takes it away
        onClose();
      }}
      className={`w-full animate-rise overflow-hidden rounded-3xl bg-surface shadow-lift max-sm:mb-0 max-sm:max-w-full max-sm:rounded-b-none ${cover || wide ? "max-w-2xl" : "max-w-lg"}`}
    >
      <div className="flex max-h-[88dvh] flex-col">
        {cover && (
          <div className="relative shrink-0">
            {cover}
            {close("absolute top-3 right-3 bg-surface/90 shadow-card hover:bg-surface")}
          </div>
        )}
        <div className="relative flex items-start justify-between gap-4 px-5 pt-5 pb-4 sm:px-7 sm:pt-6">
          <div className="min-w-0 flex-1">
            <h2 className="text-2xl font-bold">{title}</h2>
            {head}
          </div>
          {!cover && close("z-10 -m-2 shrink-0 text-muted hover:bg-tint")}
        </div>
        <div className="overflow-y-auto px-5 pb-5 sm:px-7">{children}</div>
        {actions && (
          <div className="z-10 flex flex-col gap-3 px-5 pb-5 shadow-[0_-0.5rem_0.5rem_var(--color-surface)] sm:flex-row sm:px-7 sm:pb-7">
            {actions}
          </div>
        )}
      </div>
    </dialog>
  );
}
