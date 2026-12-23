import { X } from "lucide-react";
import { useLayoutEffect, useRef, type ReactNode } from "react";

interface Props {
  title: string;
  onClose: () => void;
  children: ReactNode;
  /** Its buttons, which stay in sight while a long text scrolls. */
  actions?: ReactNode;
  /** For a window with a picture: the colour behind it, and what stands under the title. */
  tint?: string;
  picture?: ReactNode;
  head?: ReactNode;
}

/** The browser's own dialog: it keeps the focus inside and closes with Escape. */
export function Dialog({ title, onClose, children, actions, tint, picture, head }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  // A layout effect ends while the dialog is still on the page. Only then does closing it give the
  // focus back to the button that opened it.
  useLayoutEffect(() => {
    const element = dialog.current!;
    element.showModal();
    return () => element.close();
  }, []);

  return (
    <dialog
      ref={dialog}
      aria-label={title}
      closedby="any" // a click beside it closes it, too
      onCancel={(event) => {
        event.preventDefault(); // it closes when React takes it away
        onClose();
      }}
      className={`w-full animate-rise overflow-hidden rounded-3xl bg-white shadow-lift max-sm:mb-0 max-sm:max-w-full max-sm:rounded-b-none ${tint ? "max-w-2xl" : "max-w-lg"}`}
    >
      <div className="flex max-h-[88dvh] flex-col">
        <header
          className={`relative flex items-start justify-between gap-4 overflow-hidden px-5 pt-5 pb-4 sm:px-7 sm:pt-7 ${tint ?? ""}`}
        >
          {picture}
          <div className={`relative min-w-0 ${picture ? "w-[62%]" : "flex-1"}`}>
            <h2 className="text-2xl font-bold">{title}</h2>
            {head}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className={`z-10 -m-2 shrink-0 rounded-full p-2 text-muted hover:bg-leaf-100 ${tint ? "bg-white/80" : ""}`}
          >
            <X aria-hidden />
          </button>
        </header>
        <div className={`overflow-y-auto px-5 pb-5 sm:px-7 ${tint ? "pt-5" : ""}`}>{children}</div>
        {actions && (
          <div className="z-10 flex flex-col gap-3 px-5 pb-5 shadow-[0_-0.5rem_0.5rem_white] sm:flex-row sm:px-7 sm:pb-7">
            {actions}
          </div>
        )}
      </div>
    </dialog>
  );
}
