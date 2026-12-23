import { useMutation } from "@tanstack/react-query";
import { Check, Copy, LogOut } from "lucide-react";
import { useRef, useState } from "react";

import { call } from "../api/client";
import { leave, queries, show, useMe } from "../api/queries";
import type { Profile } from "../api/types";
import { FoodFields, formOf, PlaceFields, sent, type ProfileForm } from "../people/ProfileFields";
import { Button } from "../ui/Button";
import { Field, INPUT } from "../ui/Field";
import { say } from "../ui/notice";
import { Loading, Problem } from "../ui/States";
import { useTitle } from "../ui/useTitle";

export function ProfilePage() {
  const { data: me, error, refetch } = useMe();
  useTitle("Your profile");
  return (
    <div className="mx-auto max-w-3xl">
      <div className="mb-5 flex items-center justify-between gap-4">
        <h1 className="text-3xl font-bold sm:text-4xl">Your profile</h1>
        <Button onClick={leave}>
          <LogOut className="size-4" aria-hidden />
          Log out
        </Button>
      </div>
      {me ? (
        <>
          <EditProfile me={me} />
          <OtherAssistants />
        </>
      ) : error ? (
        <Problem error={error} onRetry={refetch} />
      ) : (
        <Loading>
          <div className="loading h-120" />
        </Loading>
      )}
    </div>
  );
}

function EditProfile({ me }: { me: Profile }) {
  const [form, setForm] = useState(() => formOf(me));
  const change = (changed: Partial<ProfileForm>) => setForm({ ...form, ...changed });
  const isChanged = JSON.stringify(sent(form)) !== JSON.stringify(sent(formOf(me)));
  const save = useMutation({
    mutationFn: () => call<Profile>("PATCH", "/api/me", sent(form)),
    onSuccess: (saved) => {
      show(["me"], saved);
      setForm(formOf(saved));
      say("Saved. The menus and your cart follow it at once.");
      // Everything on the screen depends on the profile: what fits, how long it takes, the cart.
      return queries.invalidateQueries({ predicate: ({ queryKey }) => queryKey[0] !== "me" });
    },
  });

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate();
      }}
      className="space-y-6 rounded-3xl bg-white p-5 shadow-card sm:p-8"
    >
      <FoodFields form={form} onChange={change} />
      <PlaceFields form={form} onChange={change} />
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
      {save.error && (
        <p role="alert" className="rounded-xl bg-chilli-50 px-4 py-3 text-chilli-600">
          {save.error.message}
        </p>
      )}
      <Button type="submit" look="main" busy={save.isPending} disabled={!isChanged}>
        {isChanged ? "Save changes" : "Saved"}
      </Button>
    </form>
  );
}

/** Twiggy's tools also work in Claude, Cursor and other assistants that speak MCP. */
function OtherAssistants() {
  const make = useMutation({ mutationFn: () => call<{ token: string }>("POST", "/api/tokens") });
  const address = `${window.location.origin}/mcp`;
  const settings = JSON.stringify(
    {
      mcpServers: {
        twiggy: { url: address, headers: { Authorization: `Bearer ${make.data?.token}` } },
      },
    },
    null,
    2,
  );
  return (
    <section className="mt-6 rounded-3xl bg-white p-5 shadow-card sm:p-8">
      <h2 className="text-2xl font-bold">Order from another assistant</h2>
      <p className="mt-1 mb-4 text-muted">
        Claude, Cursor and others can order here for you, with the same rules, through MCP. They
        need this address and a token of yours.
      </p>
      <Copyable label="Address of the MCP server" text={address} />
      {make.data ? (
        <>
          <Copyable label="Settings for Cursor, with your token" text={settings} />
          <p className="mt-3 text-sm text-muted">
            The token works for 60 days, and it is shown only this once. Whoever has it can order in
            your name.
          </p>
        </>
      ) : (
        <Button className="mt-4" busy={make.isPending} onClick={() => make.mutate()}>
          Make a token
        </Button>
      )}
      {make.error && (
        <p role="alert" className="mt-3 text-chilli-600">
          {make.error.message}
        </p>
      )}
    </section>
  );
}

function Copyable({ label, text }: { label: string; text: string }) {
  const [isCopied, setCopied] = useState(false);
  const box = useRef<HTMLPreElement>(null);

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
    } catch {
      window.getSelection()?.selectAllChildren(box.current!);
      say("Your browser doesn't allow this. The text is selected now, so you can copy it.");
    }
  }

  return (
    <figure className="mt-4">
      <figcaption className="mb-1 font-semibold">{label}</figcaption>
      <div className="flex items-start gap-2 rounded-2xl bg-ink p-3 pl-4 text-leaf-100">
        <pre ref={box} className="min-w-0 flex-1 overflow-x-auto py-1.5 font-mono text-sm">
          {text}
        </pre>
        <button
          type="button"
          aria-label={`${isCopied ? "Copied" : "Copy"}: ${label}`}
          onClick={copy}
          className="rounded-xl p-2 hover:bg-white/10"
        >
          {isCopied ? (
            <Check className="size-5" aria-hidden />
          ) : (
            <Copy className="size-5" aria-hidden />
          )}
        </button>
      </div>
    </figure>
  );
}
