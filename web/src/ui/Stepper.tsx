import { Minus, Plus } from "lucide-react";

interface Props {
  /** What is counted, for a screen reader: "Vegetarian". */
  label: string;
  value: number;
  max: number;
  onChange: (value: number) => void;
}

const BUTTON =
  "flex size-11 items-center justify-center rounded-full border border-leaf-600 bg-surface text-brand transition hover:bg-leaf-600 hover:text-white active:scale-95 aria-disabled:border-line aria-disabled:bg-surface aria-disabled:text-line";

/** A number between two buttons. At its end a button stays where it is, or the focus would be lost. */
export function Stepper({ label, value, max, onChange }: Props) {
  const set = (next: number) => next >= 0 && next <= max && onChange(next);
  return (
    <div role="group" aria-label={label} className="flex shrink-0 items-center">
      <button
        type="button"
        aria-label={`One less: ${label}`}
        aria-disabled={value <= 0}
        onClick={() => set(value - 1)}
        className={BUTTON}
      >
        <Minus className="size-4" aria-hidden />
      </button>
      <output className="w-9 text-center text-lg font-bold tabular-nums">{value}</output>
      <button
        type="button"
        aria-label={`One more: ${label}`}
        aria-disabled={value >= max}
        onClick={() => set(value + 1)}
        className={BUTTON}
      >
        <Plus className="size-4" aria-hidden />
      </button>
    </div>
  );
}
