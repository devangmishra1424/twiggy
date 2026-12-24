import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";

import { enter } from "../api/queries";
import { FoodFields, HEADING, PlaceFields, sent, type ProfileForm } from "../people/ProfileFields";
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
    <DoorPage name="Sign up" title="Tell Twiggy what you like" isWide>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          signUp.mutate();
        }}
        className="space-y-8"
      >
        <FoodFields form={form} onChange={change} />
        <section className="space-y-5">
          <PlaceFields form={form} onChange={change} />
        </section>
        <section className="space-y-5">
          <h2 className={HEADING}>Your account</h2>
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
        </section>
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
