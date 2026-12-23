import { useRef, useState } from "react";

import { rupees } from "./format";

interface Props {
  label: string;
  /** Rupees. 0 means any price. */
  value: number;
  min: number;
  max: number;
  step: number;
  /** What the right end says, since there is no limit there. */
  any: string;
  onChange: (value: number) => void;
}

export function PriceSlider({ label, value, min, max, step, any, onChange }: Props) {
  const bottom = Math.floor(min / step) * step;
  const top = Math.ceil(max / step) * step;
  const [dragged, setDragged] = useState<number | null>(null);
  const timer = useRef(0);
  const now = dragged ?? (value || top);
  const text = now >= top ? any : `Up to ${rupees(now)}`;

  function slide(next: number) {
    setDragged(next);
    // Browsers limit how often an address may change, so only once the finger rests.
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => {
      setDragged(null);
      onChange(next >= top ? 0 : next);
    }, 120);
  }

  return (
    <label className="flex w-full items-center gap-4">
      <input
        type="range"
        aria-label={label}
        aria-valuetext={text}
        min={bottom}
        max={top}
        step={step}
        value={now}
        onChange={(event) => slide(Number(event.target.value))}
        className="h-10 min-w-0 flex-1 accent-leaf-600"
      />
      <span className="w-24 text-right font-semibold tabular-nums">{text}</span>
    </label>
  );
}
