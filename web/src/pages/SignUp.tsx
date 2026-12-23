import { useMutation } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { Link } from "react-router";

import { enter } from "../api/queries";
import { FoodFields, PlaceFields, sent, type ProfileForm } from "../people/ProfileFields";
import { Button } from "../ui/Button";
import { Field, INPUT } from "../ui/Field";
import { DoorPage } from "./DoorPage";

const EMPTY: ProfileForm = {
  name: "",
  city: "",
  area: "",
  address: "",
  diet: "veg",
  allergens: [],
  budget: "",
};

export function SignUp() {
  const [form, setForm] = useState(EMPTY);
  const [account, setAccount] = useState({ email: "", password: "" });
  const change = (changed: Partial<ProfileForm>) => setForm({ ...form, ...changed });
  const signUp = useMutation({ mutationFn: () => enter("signup", { ...sent(form), ...account }) });

  return (
    <DoorPage title="Tell Twiggy what you like" isWide>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          signUp.mutate();
        }}
        className="space-y-8"
      >
        <Part number={1} title="What you eat">
          <FoodFields form={form} onChange={change} />
        </Part>
        <Part number={2} title="Where it goes">
          <PlaceFields form={form} onChange={change} />
        </Part>
        <Part number={3} title="Your account">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Name">
              <input
                required
                maxLength={300}
                autoComplete="name"
                value={form.name}
                onChange={(event) => change({ name: event.target.value })}
                className={INPUT}
              />
            </Field>
            <Field label="Email">
              <input
                type="email"
                required
                autoComplete="email"
                value={account.email}
                onChange={(event) => setAccount({ ...account, email: event.target.value })}
                className={INPUT}
              />
            </Field>
          </div>
          <Field label="Password" hint="At least 8 characters.">
            <input
              type="password"
              required
              minLength={8}
              maxLength={200}
              autoComplete="new-password"
              value={account.password}
              onChange={(event) => setAccount({ ...account, password: event.target.value })}
              className={INPUT}
            />
          </Field>
        </Part>
        {signUp.error && (
          <p role="alert" className="rounded-xl bg-chilli-50 px-4 py-3 text-chilli-600">
            {signUp.error.message}
          </p>
        )}
        <Button type="submit" look="main" busy={signUp.isPending} className="w-full">
          Create my account
        </Button>
        <p className="text-center text-muted">
          Already have one?{" "}
          <Link to="/login" className="font-semibold text-leaf-700 underline">
            Log in
          </Link>
        </p>
      </form>
    </DoorPage>
  );
}

interface PartProps {
  number: number;
  title: string;
  children: ReactNode;
}

const Part = ({ number, title, children }: PartProps) => (
  <section aria-label={title}>
    <h2 className="mb-4 flex items-center gap-3 text-xl font-bold">
      <span className="flex size-8 items-center justify-center rounded-full bg-leaf-700 text-base text-white">
        {number}
      </span>
      {title}
    </h2>
    <div className="space-y-5">{children}</div>
  </section>
);
