"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import { AuthBrand, AuthShell } from "@/components/AuthShell";
import { Alert, Button, Field, Input } from "@/components/ui";
import { login } from "@/lib/api";
import { useAction } from "@/lib/hooks";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const { busy, error, run } = useAction();

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const me = await run(() => login(email.trim().toLowerCase(), password));
    if (me) router.replace(me.role === "clerk" ? "/deliveries/new" : "/");
  };

  return (
    <AuthShell>
      <form onSubmit={submit} className="panel w-full rounded-2xl p-6 shadow-2xl shadow-black/30">
        <AuthBrand subtitle="Staff sign in" />
        {error && <Alert>{error}</Alert>}
        <Field label="Email" className="mb-3">
          <Input type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <Field label="Password" className="mb-5">
          <Input type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <Button type="submit" busy={busy} className="w-full">Sign in</Button>
        <p className="muted mt-5 text-center text-sm">
          New business?{" "}
          <Link href="/signup" className="font-medium text-leaf-600 hover:underline">Create an account</Link>
        </p>
        <p className="muted mt-2 text-center text-xs">
          Farmer? <a href="/portal" className="text-leaf-600 hover:underline">Check your statement</a>
        </p>
      </form>
    </AuthShell>
  );
}
