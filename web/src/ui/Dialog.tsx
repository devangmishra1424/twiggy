import { X } from "lucide-react";
import { useLayoutEffect, useRef, type ReactNode } from "react";

interface Props {
  title: string;
  onClose: () => void;
  children: ReactNode;
}

/** The browser's own dialog: it keeps the focus inside and closes with Escape. */
export function Dialog({ title, onClose, children }: Props) {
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
      className="w-full max-w-lg animate-rise rounded-3xl bg-white shadow-lift max-sm:mb-0 max-sm:max-w-full max-sm:rounded-b-none"
    >
      <div className="max-h-[88dvh] overflow-y-auto p-5 sm:p-7">
        <div className="mb-4 flex items-start justify-between gap-4">
          <h2 className="text-2xl font-bold">{title}</h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="-m-2 rounded-full p-2 text-muted hover:bg-leaf-100"
          >
            <X aria-hidden />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  );
}
