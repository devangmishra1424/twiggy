import { LoaderCircle } from "lucide-react";
import type { ButtonHTMLAttributes } from "react";

const LOOKS = {
  main: "bg-turmeric-400 text-ink hover:bg-turmeric-300 shadow-card",
  leaf: "bg-leaf-600 text-white hover:bg-leaf-700",
  line: "border border-line bg-white text-ink hover:border-leaf-500",
  quiet: "text-leaf-700 hover:bg-leaf-100",
  danger: "border border-chilli-600/40 bg-white text-chilli-600 hover:bg-chilli-50",
};

interface Props extends ButtonHTMLAttributes<HTMLButtonElement> {
  look?: keyof typeof LOOKS;
  /** While its work is going on it can't be pressed again. */
  busy?: boolean;
}

export function Button({
  look = "line",
  busy = false,
  className = "",
  onClick,
  children,
  ...rest
}: Props) {
  return (
    <button
      type="button"
      // Not "disabled", which would take the focus away from someone who uses the keyboard.
      aria-disabled={busy}
      aria-busy={busy}
      onClick={(event) => (busy ? event.preventDefault() : onClick?.(event))}
      className={`relative inline-flex min-h-11 items-center justify-center gap-2 rounded-full px-5 py-2 leading-tight font-semibold transition active:scale-[0.98] disabled:opacity-60 aria-disabled:opacity-60 ${LOOKS[look]} ${className}`}
      {...rest}
    >
      {busy && <LoaderCircle className="size-4 animate-spin" aria-hidden />}
      {children}
    </button>
  );
}
