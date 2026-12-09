"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import { AuthBrand, AuthShell } from "@/components/AuthShell";
import { Alert, Button, Field, Input } from "@/components/ui";
import { signup, SignupInput } from "@/lib/api";
import { useAction } from "@/lib/hooks";

const EMPTY: SignupInput = { business_name: "", collection_point: "", county: "", name: "", email: "", phone: "", password: "" };

export default function SignupPage() {
  const router = useRouter();
  const [form, setForm] = useState<SignupInput>(EMPTY);
  const [confirm, setConfirm] = useState("");
  const { busy, error, fields, run, setError } = useAction();
  const set = (k: keyof SignupInput) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: e.target.value });

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (form.password !== confirm) {
      setError("The two passwords do not match.");
      return;
    }
    const me = await run(() => signup({ ...form, email: form.email.trim().toLowerCase() }));
    if (me) router.replace("/");
  };

  return (
    <AuthShell wide>
      <form onSubmit={submit} className="panel w-full rounded-2xl p-6 shadow-2xl shadow-black/30">
        <AuthBrand subtitle="Create an account for your business" />
        {error && <Alert>{error}</Alert>}

        <p className="mb-2 text-xs font-semibold uppercase tracking-wide muted">Your business</p>
        <Field label="Business name" error={fields.business_name} className="mb-3">
          <Input required value={form.business_name} onChange={set("business_name")} placeholder="e.g. Kiambu Avocado Growers" />
        </Field>
        <div className="mb-5 grid gap-3 sm:grid-cols-2">
          <Field label="First collection point" error={fields.collection_point} hint="You can add more later.">
            <Input required value={form.collection_point} onChange={set("collection_point")} placeholder="e.g. Gatundu Buying Centre" />
          </Field>
          <Field label="County" error={fields.county}>
            <Input required value={form.county} onChange={set("county")} placeholder="e.g. Kiambu" />
          </Field>
        </div>

        <p className="mb-2 text-xs font-semibold uppercase tracking-wide muted">You, the owner</p>
        <div className="mb-3 grid gap-3 sm:grid-cols-2">
          <Field label="Full name" error={fields.name}>
            <Input required autoComplete="name" value={form.name} onChange={set("name")} />
          </Field>
          <Field label="Phone (optional)" error={fields.phone}>
            <Input type="tel" autoComplete="tel" value={form.phone} onChange={set("phone")} placeholder="07XX XXX XXX" />
          </Field>
        </div>
        <Field label="Email" error={fields.email} className="mb-3">
          <Input type="email" required autoComplete="username" value={form.email} onChange={set("email")} />
        </Field>
        <div className="mb-5 grid gap-3 sm:grid-cols-2">
          <Field label="Password" error={fields.password} hint="At least 8 characters.">
            <Input type="password" required minLength={8} autoComplete="new-password" value={form.password} onChange={set("password")} />
          </Field>
          <Field label="Repeat password">
            <Input type="password" required minLength={8} autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
          </Field>
        </div>

        <Button type="submit" busy={busy} className="w-full">Create account</Button>
        <p className="muted mt-3 text-center text-xs">
          You can add farmers, prices and staff straight away. Real M-Pesa payouts are switched on once ShambaPay has checked your business.
        </p>
        <p className="muted mt-4 text-center text-sm">
          Already have an account? <Link href="/login" className="font-medium text-leaf-600 hover:underline">Sign in</Link>
        </p>
      </form>
    </AuthShell>
  );
}
