import { X } from "lucide-react";
import { useLayoutEffect, useRef, useState, type ReactNode } from "react";

interface Props {
  title: string;
  onClose: () => void;
  children: ReactNode;
  /** Its buttons, which stay in sight while a long text scrolls. */
  actions?: ReactNode;
  /** A photo across the top. It scrolls away with the rest. */
  cover?: ReactNode;
  /** What stands under the title. */
  head?: ReactNode;
  /** For things side by side. */
  wide?: boolean;
}

/** The browser's own dialog: it keeps the focus inside and closes with Escape. The page behind it
 * stands still (index.css), and all of the window scrolls, wherever the pointer is. */
export function Dialog({ title, onClose, children, actions, cover, head, wide }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  // Past the photo, the title comes along at the top.
  const [isDeep, setDeep] = useState(false);
  // A layout effect ends while the dialog is still on the page. Only then does closing it give the
  // focus back to the button that opened it.
  useLayoutEffect(() => {
    const element = dialog.current!;
    // The page behind loses its scrollbar. Its space stays, so that nothing jumps.
    const root = document.documentElement;
    if (!document.querySelector("dialog[open]"))
      root.style.setProperty("--scrollbar", `${window.innerWidth - root.clientWidth}px`);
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
      className={`w-full animate-rise overflow-hidden rounded-3xl bg-surface shadow-lift max-sm:mb-0 max-sm:max-w-full max-sm:rounded-b-none ${cover || wide ? "max-w-2xl" : "max-w-lg"}`}
    >
      <div
        className="max-h-[88dvh] overflow-y-auto overscroll-contain"
        onScroll={cover ? (e) => setDeep(e.currentTarget.scrollTop > 200) : undefined}
      >
        {/* It stays at the top. It comes first, so that the dialog opens with the focus on it. */}
        <div className="sticky top-0 z-30 h-0">
          {cover && (
            <div
              aria-hidden
              className={`absolute inset-x-0 top-0 flex h-16 items-center border-b border-line bg-surface pr-16 pl-5 transition-opacity sm:pl-7 ${isDeep ? "" : "pointer-events-none opacity-0"}`}
            >
              <p className="truncate font-display text-lg font-bold">{title}</p>
            </div>
          )}
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className={`absolute top-3 right-3 rounded-full p-2 ${cover ? "bg-surface/90 shadow-card hover:bg-surface" : "bg-surface text-muted hover:bg-tint sm:top-4 sm:right-5"}`}
          >
            <X aria-hidden />
          </button>
        </div>
        {cover && <div className="relative">{cover}</div>}
        <div
          className={`px-5 pt-5 pb-4 sm:px-7 sm:pt-6 ${cover ? "" : "sticky top-0 z-20 bg-surface pr-14 sm:pr-16"}`}
        >
          <h2 className="text-2xl font-bold">{title}</h2>
          {head}
        </div>
        <div className="px-5 pb-5 sm:px-7">{children}</div>
        {actions && (
          <div className="sticky bottom-0 z-20 flex flex-col gap-3 bg-surface px-5 pb-5 shadow-[0_-0.5rem_0.5rem_var(--color-surface)] sm:flex-row sm:px-7 sm:pb-7">
            {actions}
          </div>
        )}
      </div>
    </dialog>
  );
}
