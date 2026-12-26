import { Moon, Sun } from "lucide-react";

import { reveal } from "./reveal";
import { themeChoice, useTheme } from "./theme";

/** Light or dark, for those who would rather not leave it to the sun. Its track is the sky now. */
export function ThemeSwitch() {
  const isDark = useTheme() === "dark";
  return (
    <button
      type="button"
      role="switch"
      aria-checked={isDark}
      aria-label="Dark theme"
      title={isDark ? "Dark theme" : "Light theme"}
      onClick={(event) =>
        reveal(() => themeChoice.set(isDark ? "light" : "dark"), event.currentTarget)
      }
      className="bg-sky relative h-7 w-13 shrink-0 rounded-full shadow-inner ring-1 ring-ink/10"
    >
      <span
        aria-hidden
        className={`absolute top-0.5 left-0.5 flex size-6 items-center justify-center rounded-full shadow-card transition duration-300 ${isDark ? "translate-x-6 bg-leaf-950 text-turmeric-300" : "bg-turmeric-300 text-turmeric-800"}`}
      >
        {isDark ? <Moon className="size-3.5" /> : <Sun className="size-3.5" />}
      </span>
    </button>
  );
}
