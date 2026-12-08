"use client";

import Link from "next/link";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { Alert, Badge, Card, PageHeader, Stat } from "@/components/ui";
import { get } from "@/lib/api";
import { dateTime, kes, kg, label } from "@/lib/format";
import { useLoad, useMe } from "@/lib/hooks";

interface Dashboard {
  today: { deliveries: number; net_kg: string };
  pending_approval: number;
  series: { date: string; net_kg: string; amount: string; deliveries: number }[];
  by_crop: { crop: string; net_kg: string; amount: string }[];
  by_collection_point: { collection_point: string; net_kg: string; amount: string }[];
  farmers?: number;
  total_owed?: string;
  paid_30d?: string;
  payments_by_status?: Record<string, number>;
  open_pay_runs?: number;
  next_pay_run?: { amount: string; farmers: number; carried_forward: string; awaiting_approval_amount: string };
  mpesa_float?: { utility_available: string; checked_at: string } | null;
}

export default function DashboardPage() {
  const { me } = useMe();
  const { data, error } = useLoad(() => get<Dashboard>("/reports/dashboard/"));
  const series = (data?.series ?? []).map((d) => ({ ...d, day: d.date.slice(5), kg: Number(d.net_kg) }));

  return (
    <>
      <PageHeader title={`Habari, ${me?.name.split(" ")[0] ?? ""}`} subtitle={me?.organization.name} />
      {error && <Alert>{error}</Alert>}
      {data && (
        <>
          <div className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat label="Delivered today" value={kg(data.today.net_kg)} hint={`${data.today.deliveries} ${data.today.deliveries === 1 ? "delivery" : "deliveries"}`} />
            <Stat label="Awaiting approval" value={data.pending_approval} hint={<Link href="/deliveries?status=recorded" className="text-leaf-600 hover:underline">Review</Link>} />
            {data.total_owed !== undefined ? (
              <>
                <Stat label="Owed to farmers" value={kes(data.total_owed)} hint={`${data.farmers} active farmers`} />
                <Stat label="Paid, last 30 days" value={kes(data.paid_30d)} hint={`${data.open_pay_runs} open pay runs`} />
              </>
            ) : (
              <>
                <Stat label="Collection point" value={<span className="text-lg">{me?.collection_point?.name}</span>} />
                <Stat label="30-day intake" value={kg(series.reduce((s, d) => s + d.kg, 0))} />
              </>
            )}
          </div>

          {data.next_pay_run && (() => {
            const need = Number(data.next_pay_run.amount);
            const float = data.mpesa_float ? Number(data.mpesa_float.utility_available) : null;
            const short = float !== null && float < need;
            return (
              <Card title="Cash for the next pay run" className="mb-6">
                <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
                  <Stat label="A pay run today would send" value={kes(data.next_pay_run.amount)} hint={`${data.next_pay_run.farmers} farmers at or above the minimum`} />
                  <Stat label="Carried forward" value={kes(data.next_pay_run.carried_forward)} hint="Small balances and cents" />
                  <Stat label="Awaiting approval" value={kes(data.next_pay_run.awaiting_approval_amount)} hint="Payable once deliveries are approved" />
                  <Stat label="M-Pesa float" value={float === null ? "Not checked" : kes(float)}
                    hint={data.mpesa_float ? <span className={short ? "text-red-600" : undefined}>{short ? `Short by ${kes(need - float!)} · ` : ""}checked {dateTime(data.mpesa_float.checked_at)}</span> : "Check it on a pay run page"} />
                </div>
              </Card>
            );
          })()}

          <div className="grid gap-4 lg:grid-cols-3">
            <Card title="Net kg received, last 30 days" className="lg:col-span-2">
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={series} margin={{ top: 4, right: 4, left: -12, bottom: 0 }}>
                    <CartesianGrid vertical={false} stroke="var(--line)" />
                    <XAxis dataKey="day" tick={{ fontSize: 11, fill: "var(--muted)" }} tickLine={false} axisLine={false} interval={4} />
                    <YAxis tick={{ fontSize: 11, fill: "var(--muted)" }} tickLine={false} axisLine={false} />
                    <Tooltip
                      cursor={{ fill: "rgba(47,138,87,0.08)" }}
                      contentStyle={{ background: "var(--panel)", border: "1px solid var(--line)", borderRadius: 8, fontSize: 12 }}
                      formatter={(v) => [kg(Number(v)), "Net weight"]}
                    />
                    <Bar dataKey="kg" fill="#2f8a57" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
            <Card title="By crop (30 days)">
              <ul className="space-y-3 text-sm">
                {data.by_crop.map((c) => (
                  <li key={c.crop} className="flex justify-between gap-2">
                    <span>{label(c.crop)}</span>
                    <span className="tabular text-right">{kg(c.net_kg)}<br /><span className="muted text-xs">{kes(c.amount)}</span></span>
                  </li>
                ))}
                {!data.by_crop.length && <li className="muted">No deliveries yet.</li>}
              </ul>
            </Card>
            <Card title="By collection point (30 days)" className="lg:col-span-2">
              <ul className="space-y-2 text-sm">
                {data.by_collection_point.map((c) => {
                  const max = Math.max(...data.by_collection_point.map((x) => Number(x.net_kg)), 1);
                  return (
                    <li key={c.collection_point}>
                      <div className="flex justify-between"><span>{c.collection_point}</span><span className="tabular">{kg(c.net_kg)}</span></div>
                      <div className="mt-1 h-2 rounded bg-leaf-50 dark:bg-white/5"><div className="h-2 rounded bg-leaf-500" style={{ width: `${(Number(c.net_kg) / max) * 100}%` }} /></div>
                    </li>
                  );
                })}
              </ul>
            </Card>
            {data.payments_by_status && (
              <Card title="Payments, last 30 days">
                <ul className="space-y-2 text-sm">
                  {Object.entries(data.payments_by_status).map(([s, n]) => (
                    <li key={s} className="flex justify-between"><Badge value={s} /><span className="tabular">{n}</span></li>
                  ))}
                  {!Object.keys(data.payments_by_status).length && <li className="muted">No payments yet.</li>}
                </ul>
              </Card>
            )}
          </div>
        </>
      )}
    </>
  );
}
