import type { ReactNode } from "react";
import { Link } from "react-router";

import { SkyScene } from "../sky/SkyScene";
import { Logo } from "../ui/Logo";
import { useTitle } from "../ui/useTitle";

interface Props {
  /** For the browser's tab. */
  name: string;
  title: string;
  isWide?: boolean;
  children: ReactNode;
}

/** The frame around the log-in and the sign-up form. */
export function DoorPage({ name, title, isWide = false, children }: Props) {
  useTitle(name);
  return (
    <div className="bg-sky relative min-h-dvh overflow-hidden px-4 py-6">
      <SkyScene orb="door" />
      <header className="relative">
        <Link
          to="/"
          className="mx-auto mb-6 flex w-fit items-center gap-2 font-display text-2xl font-bold text-white"
        >
          <Logo /> Twiggy
        </Link>
      </header>
      <main
        className={`relative mx-auto rounded-4xl bg-wash p-6 shadow-lift sm:p-9 ${isWide ? "max-w-3xl" : "max-w-md"}`}
      >
        <h1 className="mb-6 text-3xl font-bold">{title}</h1>
        {children}
      </main>
    </div>
  );
}
