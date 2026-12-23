import type { ReactNode } from "react";

interface Props {
  on: boolean;
  onChange: (on: boolean) => void;
  children: ReactNode;
}

/** A small button that stays pressed: a filter, or an allergy in the profile. */
export const Toggle = ({ on, onChange, children }: Props) => (
  <button
    type="button"
    aria-pressed={on}
    onClick={() => onChange(!on)}
    className={`inline-flex min-h-10 shrink-0 items-center gap-1.5 rounded-full border px-4 text-sm font-semibold whitespace-nowrap transition active:scale-95 ${
      on
        ? "border-leaf-700 bg-leaf-700 text-white"
        : "border-line bg-white text-ink hover:border-leaf-500"
    }`}
  >
    {children}
  </button>
);

interface Option<T> {
  value: T;
  name: ReactNode;
}

interface SeveralProps<T extends string> {
  chosen: T[];
  options: Option<T>[];
  onChange: (chosen: T[]) => void;
}

export function Several<T extends string>({ chosen, options, onChange }: SeveralProps<T>) {
  return options.map(({ value, name }) => (
    <Toggle
      key={value}
      on={chosen.includes(value)}
      onChange={(isOn) =>
        onChange(isOn ? [...chosen, value] : chosen.filter((other) => other !== value))
      }
    >
      {name}
    </Toggle>
  ));
}

interface OneOfProps<T extends string | number> {
  label: string;
  value: T;
  options: Option<T>[];
  onChange: (value: T) => void;
}

/** Choices next to each other, one of which is always taken. */
export function OneOf<T extends string | number>({
  label,
  value,
  options,
  onChange,
}: OneOfProps<T>) {
  return (
    <div role="group" aria-label={label} className="flex flex-wrap gap-2">
      {options.map((option) => (
        <Toggle
          key={option.value}
          on={option.value === value}
          onChange={() => onChange(option.value)}
        >
          {option.name}
        </Toggle>
      ))}
    </div>
  );
}
