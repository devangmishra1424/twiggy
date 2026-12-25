import { useMutation } from "@tanstack/react-query";
import { Check } from "lucide-react";
import { Link } from "react-router";

import { enter, useMeta } from "../api/queries";
import { reason } from "../api/session";
import type { Persona } from "../api/types";
import lamp from "../assets/3d/lamp.webp";
import { DishArt } from "../art/DishArt";
import { Leaf } from "../art/Leaf";
import { SkyScene } from "../sky/SkyScene";
import { Button } from "../ui/Button";
import { DIETS, listed, rupees } from "../ui/format";
import { Logo } from "../ui/Logo";
import { Loading, Problem } from "../ui/States";
import { useTitle } from "../ui/useTitle";

/** The first screen. One tap on a person, and everything works. */
export function Start() {
  const why = reason.use();
  useTitle("");
  return (
    <div className="min-h-dvh overflow-hidden bg-leaf-900 text-white">
      <div className="relative">
        {/* The sky as it is outside, behind the top of the page, fading into the green below. */}
        <div className="bg-sky absolute inset-0">
          <SkyScene orb="page" />
          <div className="absolute inset-x-0 bottom-0 h-24 bg-linear-to-t from-leaf-900 to-transparent" />
        </div>
        <div className="relative mx-auto max-w-6xl px-5">
          <header className="relative z-10 flex items-center justify-between py-5">
            <span className="flex items-center gap-2 font-display text-2xl font-bold">
              <Logo /> Twiggy
            </span>
            <nav className="flex items-center gap-2">
              <Link to="/login" className="rounded-full px-4 py-2 font-semibold hover:bg-white/10">
                Log in
              </Link>
              <Link
                to="/signup"
                className="rounded-full border border-white/40 px-4 py-2 font-semibold hover:bg-white/10"
              >
                Sign up
              </Link>
            </nav>
          </header>
          <Hero why={why} />
        </div>
      </div>
      <div className="mx-auto max-w-6xl px-5 pb-16">
        <main>
          <People />
        </main>
        <footer className="pt-6 text-center text-sm text-leaf-300">
          <Link to="/photos" className="underline underline-offset-2 hover:text-white">
            Photo credits
          </Link>
        </footer>
      </div>
    </div>
  );
}

const Hero = ({ why }: { why: string }) => (
  <section
    aria-labelledby="say"
    className="grid items-center gap-12 py-10 sm:gap-16 lg:grid-cols-[1.1fr_1fr] lg:gap-8 lg:py-16"
  >
    {why && (
      <p
        role="alert"
        className="relative z-10 rounded-2xl bg-warm px-5 py-3 text-on-warm lg:col-span-2"
      >
        {why}
      </p>
    )}
    <div className="relative z-10">
      <h1 id="say" className="text-5xl font-extrabold sm:text-6xl xl:text-7xl">
        <span className="block">Say what you feel like.</span> Genie orders it.
      </h1>
      <p className="mt-5 max-w-xl text-xl leading-relaxed text-white/85 lg:max-w-md xl:max-w-lg">
        Food from 120 restaurants in six cities. What breaks your diet or contains your allergen is
        out before you see it, and nothing is ordered until you say yes.
      </p>
    </div>
    <Sample />
  </section>
);

/** What talking to Genie looks like, with a dish from the dataset. */
const Sample = () => (
  <div className="relative mx-auto w-full max-w-md" aria-hidden>
    <Leaf className="absolute top-1/2 left-1/2 w-[42rem] max-w-none -translate-x-1/2 -translate-y-[46%] -rotate-12 sm:w-[54rem] lg:-translate-x-[35%] xl:-translate-x-[41%]" />
    <DishArt
      name="Veg Thali"
      className="absolute -top-7 -right-12 w-36 sm:-top-16 sm:-right-24 sm:w-52"
    />
    <DishArt
      name="Hyderabadi Chicken Biryani"
      className="absolute -bottom-14 -left-16 w-40 sm:-bottom-20 sm:-left-20 sm:w-52 lg:-left-4"
    />
    <DishArt name="Gulab Jamun" className="absolute -right-16 -bottom-14 w-32" />
    <div className="relative space-y-3 rounded-3xl bg-leaf-800/95 p-5 shadow-lift backdrop-blur">
      <p className="ml-auto w-fit rounded-3xl rounded-br-md bg-turmeric-400 px-4 py-2 text-on-accent">
        something spicy under 200, no peanuts
      </p>
      <p>How about this one?</p>
      <div className="flex items-center gap-3 rounded-2xl bg-surface p-3 text-ink">
        <DishArt name="Mysore Masala Dosa" className="w-20 shrink-0" />
        <div>
          <p className="font-semibold">Mysore Masala Dosa</p>
          <p className="text-sm text-muted">Vegetarian, hot, about 25 min</p>
        </div>
      </div>
      <p>Shall I place this order?</p>
      <div className="flex gap-2">
        <span className="rounded-full bg-turmeric-400 px-4 py-1.5 font-semibold text-on-accent">
          Yes, order it
        </span>
        <span className="rounded-full border border-leaf-300/50 px-4 py-1.5">Something else</span>
      </div>
    </div>
    <img
      src={lamp}
      alt=""
      className="absolute -top-10 -left-6 w-32 animate-float drop-shadow-[0_14px_16px_rgb(0_0_0/0.4)] sm:-top-14 sm:-left-24 sm:w-56 lg:-top-20"
    />
  </div>
);

function People() {
  const { data: meta, error, refetch } = useMeta();
  const start = useMutation({ mutationFn: (like: string) => enter("guest", { like }) });
  return (
    <section aria-labelledby="try" className="relative rounded-4xl bg-wash p-5 text-ink sm:p-8">
      <h2 id="try" className="text-3xl font-bold">
        Try it as one of them
      </h2>
      <p className="mt-1 mb-6 text-muted">
        No form to fill in. You get an account of your own, with their taste and their past orders,
        for as long as you like.
      </p>
      {start.error && (
        <p role="alert" className="mb-4 rounded-xl bg-alert px-4 py-3 text-danger">
          {start.error.message}
        </p>
      )}
      {error ? (
        <Problem error={error} onRetry={refetch} />
      ) : !meta ? (
        <Loading>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[1, 2, 3, 4].map((n) => (
              <div key={n} className="loading h-72" />
            ))}
          </div>
        </Loading>
      ) : (
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {meta.people.map((person) => (
            <li key={person.key}>
              <PersonCard
                person={person}
                isStarting={start.isPending && start.variables === person.key}
                onStart={() => !start.isPending && start.mutate(person.key)}
              />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

const TASTES: Record<string, string> = {
  asha: "Masala Dosa",
  meera: "Idli Sambar",
  rohan: "Egg Biryani",
  zoya: "Fish Fry",
};

interface CardProps {
  person: Persona;
  isStarting: boolean;
  onStart: () => void;
}

const PersonCard = ({ person, isStarting, onStart }: CardProps) => (
  <article className="flex h-full flex-col rounded-3xl bg-surface p-5 shadow-card">
    <DishArt name={TASTES[person.key] ?? "Veg Thali"} className="mb-3 w-28 self-center" />
    <h3 className="text-xl font-bold">{person.name}</h3>
    <ul className="mt-1 mb-4 flex-1 space-y-0.5 text-muted">
      {[
        DIETS[person.diet].name,
        person.allergens.length ? `No ${listed(person.allergens, "or")}` : "No allergies",
        `${person.city}, up to ${rupees(person.budget)}`,
      ].map((fact) => (
        <li key={fact} className="flex items-start gap-2">
          <Check className="mt-1 size-4 shrink-0 text-leaf-600" aria-hidden />
          {fact}
        </li>
      ))}
    </ul>
    <Button look="main" busy={isStarting} onClick={onStart}>
      Start as {person.name}
    </Button>
  </article>
);
