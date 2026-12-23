import type { ReactNode } from "react";
import { Link } from "react-router";

import { Logo } from "../ui/Logo";

interface Props {
  title: string;
  isWide?: boolean;
  children: ReactNode;
}

/** The frame around the log-in and the sign-up form. */
export const DoorPage = ({ title, isWide = false, children }: Props) => (
  <div className="min-h-dvh px-4 py-6">
    <header>
      <Link
        to="/"
        className="mx-auto mb-6 flex w-fit items-center gap-2 font-display text-2xl font-bold text-white"
      >
        <Logo /> Twiggy
      </Link>
    </header>
    <main
      className={`mx-auto rounded-4xl bg-leaf-50 p-6 shadow-lift sm:p-9 ${isWide ? "max-w-3xl" : "max-w-md"}`}
    >
      <h1 className="mb-6 text-3xl font-bold">{title}</h1>
      {children}
    </main>
  </div>
);
