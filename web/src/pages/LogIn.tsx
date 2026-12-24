import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";

import { enter } from "../api/queries";
import { Button } from "../ui/Button";
import { Field, INPUT } from "../ui/Field";
import { DoorPage } from "./DoorPage";

export function LogIn() {
  const [form, setForm] = useState({ email: "", password: "" });
  const logIn = useMutation({ mutationFn: () => enter("login", form) });
  return (
    <DoorPage name="Log in" title="Welcome back">
      <form
        onSubmit={(event) => {
          event.preventDefault();
          logIn.mutate();
        }}
        className="space-y-5"
      >
        <Field label="Email">
          <input
            type="email"
            required
            autoComplete="email"
            value={form.email}
            onChange={(event) => setForm({ ...form, email: event.target.value })}
            className={INPUT}
          />
        </Field>
        <Field label="Password">
          <input
            type="password"
            required
            autoComplete="current-password"
            value={form.password}
            onChange={(event) => setForm({ ...form, password: event.target.value })}
            className={INPUT}
          />
        </Field>
        {logIn.error && (
          <p role="alert" className="rounded-xl bg-chilli-50 px-4 py-3 text-chilli-600">
            {logIn.error.message}
          </p>
        )}
        <Button type="submit" look="main" busy={logIn.isPending} className="w-full">
          Log in
        </Button>
        <p className="text-center text-muted">
          New here?{" "}
          <Link to="/signup" className="font-semibold text-leaf-700 underline">
            Sign up
          </Link>{" "}
          or{" "}
          <Link to="/" className="font-semibold text-leaf-700 underline">
            try it without an account
          </Link>
        </p>
      </form>
    </DoorPage>
  );
}
