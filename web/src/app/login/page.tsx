"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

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
    <div className="grid min-h-screen place-items-center px-4">
      <form onSubmit={submit} className="panel w-full max-w-sm rounded-2xl p-6">
        <div className="mb-6 flex items-center gap-2">
          <span className="grid h-9 w-9 place-items-center rounded-lg bg-leaf-600 font-bold text-white">SP</span>
          <div>
            <h1 className="text-lg font-semibold">ShambaPay</h1>
            <p className="muted text-xs">Staff sign in</p>
          </div>
        </div>
        {error && <Alert>{error}</Alert>}
        <Field label="Email" className="mb-3">
          <Input type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <Field label="Password" className="mb-5">
          <Input type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <Button type="submit" busy={busy} className="w-full">Sign in</Button>
        <p className="muted mt-4 text-center text-xs">
          Farmer? <a href="/portal" className="text-leaf-600 hover:underline">Check your statement</a>
        </p>
      </form>
    </div>
  );
}
