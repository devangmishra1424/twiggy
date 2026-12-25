import type { ReactNode } from "react";

interface Props {
  label: string;
  hint?: string;
  children: ReactNode;
}

export const Field = ({ label, hint, children }: Props) => (
  <label className="block cursor-auto">
    <span className="mb-1 block font-semibold">{label}</span>
    {children}
    {hint && <span className="mt-1 block text-sm text-muted">{hint}</span>}
  </label>
);

/** The look of everything that can be typed into or chosen from. */
export const INPUT =
  "w-full min-h-12 rounded-2xl border border-line bg-surface px-4 py-2 text-ink placeholder:text-muted/70 focus:border-leaf-600";

/** Browsers put their own arrow right on the edge of the box. */
export const SELECT = `${INPUT} appearance-none bg-(image:--chevron) bg-[right_1rem_center] bg-no-repeat pr-11`;
