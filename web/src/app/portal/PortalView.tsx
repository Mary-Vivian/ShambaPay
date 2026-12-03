"use client";

import { FormEvent, useEffect, useState } from "react";

import { Alert, Badge, Button, Card, Field, Input, Stat, Table, Td } from "@/components/ui";
import { API_URL } from "@/lib/api";
import { date, dateTime, kes, kg, label } from "@/lib/format";

interface Statement {
  farmer: { farmer_code: string; full_name: string; organization: string; collection_point: string };
  balance: string;
  entries: { date: string; type: string; note: string; amount: string; running_balance: string }[];
  deliveries: { receipt_no: string; delivered_at: string; crop: string; variety: string; grade: string; net_kg: string; amount: string; status: string }[];
  payments: { amount: string; status: string; mpesa_receipt: string; date: string }[];
}

const KEY = "sp.portal";

async function call<T>(path: string, init: RequestInit = {}, token?: string): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Farmer ${token}` } : {}) },
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.detail || Object.values(body).flat().join(" ") || `Error ${res.status}`);
  return body as T;
}

export default function PortalView({ org }: { org: string }) {
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [step, setStep] = useState<"phone" | "code" | "done">("phone");
  const [token, setToken] = useState<string | null>(null);
  const [data, setData] = useState<Statement | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    try {
      const t = sessionStorage.getItem(KEY);
      if (t) { setToken(t); setStep("done"); }
    } catch { /* storage blocked */ }
  }, []);

  useEffect(() => {
    if (!token) return;
    call<Statement>("/portal/statement/", {}, token).then(setData).catch(() => {
      try { sessionStorage.removeItem(KEY); } catch { /* ignore */ }
      setToken(null); setStep("phone");
    });
  }, [token]);

  const wrap = async (fn: () => Promise<void>) => {
    setBusy(true); setError(null);
    try { await fn(); } catch (e) { setError(e instanceof Error ? e.message : String(e)); } finally { setBusy(false); }
  };

  const requestCode = (e: FormEvent) => { e.preventDefault(); wrap(async () => {
    await call("/portal/request-code/", { method: "POST", body: JSON.stringify({ organization: org, phone }) });
    setStep("code");
  }); };

  const verify = (e: FormEvent) => { e.preventDefault(); wrap(async () => {
    const r = await call<{ token: string }>("/portal/verify/", { method: "POST", body: JSON.stringify({ organization: org, phone, code }) });
    try { sessionStorage.setItem(KEY, r.token); } catch { /* ignore */ }
    setToken(r.token); setStep("done");
  }); };

  const signOut = () => { try { sessionStorage.removeItem(KEY); } catch { /* ignore */ } setToken(null); setData(null); setStep("phone"); setCode(""); };

  if (step !== "done") {
    return (
      <div className="grid min-h-screen place-items-center px-4">
        <div className="panel w-full max-w-sm rounded-2xl p-6">
          <h1 className="text-lg font-semibold">Farmer statement</h1>
          <p className="muted mb-5 text-sm">Enter the M-Pesa number you deliver under. We will send a 6-digit code by SMS.</p>
          {error && <Alert>{error}</Alert>}
          {step === "phone" ? (
            <form onSubmit={requestCode} className="space-y-4">
              <Field label="Phone number"><Input inputMode="tel" placeholder="07XX XXX XXX" required value={phone} onChange={(e) => setPhone(e.target.value)} /></Field>
              <Button type="submit" busy={busy} className="w-full">Send code</Button>
            </form>
          ) : (
            <form onSubmit={verify} className="space-y-4">
              <Field label="Code from SMS"><Input inputMode="numeric" pattern="\d{6}" maxLength={6} required autoFocus value={code} onChange={(e) => setCode(e.target.value)} /></Field>
              <Button type="submit" busy={busy} className="w-full">View my statement</Button>
              <button type="button" className="muted w-full text-xs hover:underline" onClick={() => setStep("phone")}>Use a different number</button>
            </form>
          )}
        </div>
      </div>
    );
  }

  if (!data) return null;
  return (
    <main className="mx-auto max-w-3xl px-4 py-6">
      <div className="mb-5 flex items-start justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">{data.farmer.full_name}</h1>
          <p className="muted text-sm">{data.farmer.farmer_code} · {data.farmer.organization} · {data.farmer.collection_point}</p>
        </div>
        <Button variant="secondary" onClick={signOut}>Sign out</Button>
      </div>
      <div className="mb-5 grid grid-cols-2 gap-3">
        <Stat label="Balance owed to you" value={kes(data.balance)} hint="Paid in the next pay run if above the minimum" />
        <Stat label="Last payment" value={data.payments[0] ? kes(data.payments[0].amount) : "—"} hint={data.payments[0] ? `${date(data.payments[0].date)} · ${data.payments[0].mpesa_receipt || data.payments[0].status}` : undefined} />
      </div>
      <Card className="mb-5" title="Recent deliveries">
        <Table empty={!data.deliveries.length} head={["Receipt", "Date", "Produce", "Net", "Amount", "Status"]}>
          {data.deliveries.map((d) => (
            <tr key={d.receipt_no}><Td>{d.receipt_no}</Td><Td className="whitespace-nowrap">{dateTime(d.delivered_at)}</Td>
              <Td>{label(d.variety)} {label(d.crop)} · {label(d.grade)}</Td><Td right>{kg(d.net_kg)}</Td><Td right>{kes(d.amount)}</Td><Td><Badge value={d.status} /></Td></tr>
          ))}
        </Table>
      </Card>
      <Card title="Statement">
        <Table empty={!data.entries.length} head={["Date", "Type", "Note", "Amount", "Balance"]}>
          {data.entries.map((e, i) => (
            <tr key={i}><Td className="whitespace-nowrap">{date(e.date)}</Td><Td>{label(e.type)}</Td><Td>{e.note}</Td><Td right>{kes(e.amount)}</Td><Td right>{kes(e.running_balance)}</Td></tr>
          ))}
        </Table>
      </Card>
    </main>
  );
}
