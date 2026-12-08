"use client";

import { FormEvent, useEffect, useState } from "react";

import { Alert, Badge, Button, Card, Field, Input, Stat, Table, Td } from "@/components/ui";
import { API_URL } from "@/lib/api";
import { date, dateTime, kes, kg, label } from "@/lib/format";

interface Statement {
  farmer: { farmer_code: string; full_name: string; organization: string; collection_point: string; language?: Lang };
  balance: string;
  entries: { date: string; type: string; note: string; amount: string; running_balance: string }[];
  deliveries: { receipt_no: string; delivered_at: string; crop: string; variety: string; grade: string; net_kg: string; amount: string; status: string }[];
  payments: { amount: string; status: string; mpesa_receipt: string; date: string }[];
}

const KEY = "sp.portal";
const LANG_KEY = "sp.portal.lang";

type Lang = "en" | "sw";
// Swahili wording should be checked by a native speaker before production.
const T = {
  en: {
    title: "Farmer statement", intro: "Enter the M-Pesa number you deliver under. We will send a 6-digit code by SMS.",
    phone: "Phone number", send: "Send code", code: "Code from SMS", view: "View my statement", other: "Use a different number",
    signOut: "Sign out", balance: "Balance owed to you", balanceHint: "Paid in the next pay run if above the minimum",
    lastPayment: "Last payment", deliveries: "Recent deliveries", statement: "Statement",
    head: { receipt: "Receipt", date: "Date", produce: "Produce", net: "Net", amount: "Amount", status: "Status", type: "Type", note: "Note", balance: "Balance" },
  },
  sw: {
    title: "Taarifa ya mkulima", intro: "Weka nambari ya M-Pesa unayotumia kuleta mazao. Tutatuma nambari ya tarakimu 6 kwa SMS.",
    phone: "Nambari ya simu", send: "Tuma nambari", code: "Nambari kutoka SMS", view: "Ona taarifa yangu", other: "Tumia nambari nyingine",
    signOut: "Toka", balance: "Salio unalodai", balanceHint: "Litalipwa kwenye malipo yajayo likifika kiwango cha chini",
    lastPayment: "Malipo ya mwisho", deliveries: "Mazao uliyoleta karibuni", statement: "Taarifa",
    head: { receipt: "Risiti", date: "Tarehe", produce: "Mazao", net: "Uzito", amount: "Kiasi", status: "Hali", type: "Aina", note: "Maelezo", balance: "Salio" },
  },
} as const;

function LangSwitch({ lang, setLang }: { lang: Lang; setLang: (l: Lang) => void }) {
  return (
    <div className="flex gap-1 text-xs">
      {(["en", "sw"] as const).map((l) => (
        <button key={l} type="button" onClick={() => setLang(l)}
          className={`rounded-full px-2 py-0.5 ${lang === l ? "bg-leaf-600 text-white" : "muted hover:underline"}`}>
          {l === "en" ? "English" : "Kiswahili"}
        </button>
      ))}
    </div>
  );
}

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
  const [lang, setLangState] = useState<Lang>("en");
  const t = T[lang];
  const setLang = (l: Lang) => { setLangState(l); try { localStorage.setItem(LANG_KEY, l); } catch { /* ignore */ } };

  useEffect(() => {
    try {
      const saved = localStorage.getItem(LANG_KEY);
      if (saved === "en" || saved === "sw") setLangState(saved);
    } catch { /* storage blocked */ }
  }, []);

  useEffect(() => {
    try {
      const t = sessionStorage.getItem(KEY);
      if (t) { setToken(t); setStep("done"); }
    } catch { /* storage blocked */ }
  }, []);

  useEffect(() => {
    if (!token) return;
    call<Statement>("/portal/statement/", {}, token).then((d) => {
      setData(d);
      // The farmer's SMS language is the default until they pick one here.
      try { if (!localStorage.getItem(LANG_KEY) && d.farmer.language) setLangState(d.farmer.language); } catch { /* ignore */ }
    }).catch(() => {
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
          <div className="mb-1 flex items-center justify-between gap-2">
            <h1 className="text-lg font-semibold">{t.title}</h1>
            <LangSwitch lang={lang} setLang={setLang} />
          </div>
          <p className="muted mb-5 text-sm">{t.intro}</p>
          {error && <Alert>{error}</Alert>}
          {step === "phone" ? (
            <form onSubmit={requestCode} className="space-y-4">
              <Field label={t.phone}><Input inputMode="tel" placeholder="07XX XXX XXX" required value={phone} onChange={(e) => setPhone(e.target.value)} /></Field>
              <Button type="submit" busy={busy} className="w-full">{t.send}</Button>
            </form>
          ) : (
            <form onSubmit={verify} className="space-y-4">
              <Field label={t.code}><Input inputMode="numeric" pattern="\d{6}" maxLength={6} required autoFocus value={code} onChange={(e) => setCode(e.target.value)} /></Field>
              <Button type="submit" busy={busy} className="w-full">{t.view}</Button>
              <button type="button" className="muted w-full text-xs hover:underline" onClick={() => setStep("phone")}>{t.other}</button>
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
        <div className="flex flex-col items-end gap-2">
          <Button variant="secondary" onClick={signOut}>{t.signOut}</Button>
          <LangSwitch lang={lang} setLang={setLang} />
        </div>
      </div>
      <div className="mb-5 grid grid-cols-2 gap-3">
        <Stat label={t.balance} value={kes(data.balance)} hint={t.balanceHint} />
        <Stat label={t.lastPayment} value={data.payments[0] ? kes(data.payments[0].amount) : "—"} hint={data.payments[0] ? `${date(data.payments[0].date)} · ${data.payments[0].mpesa_receipt || data.payments[0].status}` : undefined} />
      </div>
      <Card className="mb-5" title={t.deliveries}>
        <Table empty={!data.deliveries.length} head={[t.head.receipt, t.head.date, t.head.produce, t.head.net, t.head.amount, t.head.status]}>
          {data.deliveries.map((d) => (
            <tr key={d.receipt_no}><Td>{d.receipt_no}</Td><Td className="whitespace-nowrap">{dateTime(d.delivered_at)}</Td>
              <Td>{label(d.variety)} {label(d.crop)} · {label(d.grade)}</Td><Td right>{kg(d.net_kg)}</Td><Td right>{kes(d.amount)}</Td><Td><Badge value={d.status} /></Td></tr>
          ))}
        </Table>
      </Card>
      <Card title={t.statement}>
        <Table empty={!data.entries.length} head={[t.head.date, t.head.type, t.head.note, t.head.amount, t.head.balance]}>
          {data.entries.map((e, i) => (
            <tr key={i}><Td className="whitespace-nowrap">{date(e.date)}</Td><Td>{label(e.type)}</Td><Td>{e.note}</Td><Td right>{kes(e.amount)}</Td><Td right>{kes(e.running_balance)}</Td></tr>
          ))}
        </Table>
      </Card>
    </main>
  );
}
