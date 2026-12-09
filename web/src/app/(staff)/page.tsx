"use client";

import Link from "next/link";
import { Area, AreaChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { Icon, IconName } from "@/components/icons";
import { Alert, Badge, Card, cx, Stat } from "@/components/ui";
import { get, Page } from "@/lib/api";
import { dateTime, kes, kg, label } from "@/lib/format";
import { useLoad, useMe } from "@/lib/hooks";
import { PHOTOS, srcSet } from "@/lib/photos";
import { Delivery } from "@/lib/types";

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

// One colour per crop, used by the donut, its key and the delivery badges.
const CROP_COLOURS: Record<string, string> = { avocado: "#2f8a57", mango: "#f59e0b" };
const SPARE_COLOURS = ["#0ea5e9", "#8b5cf6", "#ec4899", "#84cc16"];
const CROP_EMOJI: Record<string, string> = { avocado: "🥑", mango: "🥭" };
const CROP_BADGE: Record<string, string> = { avocado: "bg-leaf-50 dark:bg-leaf-900/60", mango: "bg-amber-50 dark:bg-amber-900/30" };

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;
const whole = (n: number) => n.toLocaleString("en-KE", { maximumFractionDigits: 0 });

export default function DashboardPage() {
  const { me } = useMe();
  const { data, error } = useLoad(() => get<Dashboard>("/reports/dashboard/"));
  const recent = useLoad(() => get<Page<Delivery>>("/deliveries/?page=1"));
  const series = (data?.series ?? []).map((d) => ({ ...d, day: d.date.slice(5), kg: Number(d.net_kg) }));
  const manager = data?.total_owed !== undefined;
  const intake30 = series.reduce((s, d) => s + d.kg, 0);

  return (
    <>
      <Hero name={me?.name.split(" ")[0] ?? ""} place={me?.collection_point?.name ?? me?.organization.name ?? ""} data={data} intake30={intake30} manager={manager} />
      {error && <Alert>{error}</Alert>}
      {data && (
        <>
          <div className={cx("mb-6 grid grid-cols-2 gap-3 sm:gap-4", manager && "lg:grid-cols-4")}>
            {manager ? (
              <>
                <Stat icon="cash" tone="leaf" label="Owed to farmers" value={kes(data.total_owed)} hint="Approved and not yet paid" />
                <Stat icon="clock" tone="amber" label="Awaiting approval" value={data.pending_approval}
                  hint={<>{kes(data.next_pay_run?.awaiting_approval_amount)} · <Link href="/deliveries?status=recorded" className="font-medium text-leaf-600 hover:underline">Review</Link></>} />
                <Stat icon="send" tone="sky" label="Paid, last 30 days" value={kes(data.paid_30d)} hint={plural(data.open_pay_runs ?? 0, "open pay run", "open pay runs")} />
                <Stat icon="farmers" tone="violet" label="Active farmers" value={data.farmers} hint="Registered with this business" />
              </>
            ) : (
              <>
                <Stat icon="sprout" tone="leaf" label="Collection point" value={<span className="text-lg">{me?.collection_point?.name}</span>} />
                <Stat icon="clock" tone="amber" label="Waiting for the office" value={data.pending_approval} hint="Deliveries not approved yet" />
              </>
            )}
          </div>

          <div className="mb-6 grid gap-4 lg:grid-cols-3">
            <Card title="Net kg received, last 30 days" icon="scale" className="lg:col-span-2">
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={series} margin={{ top: 4, right: 8, left: -12, bottom: 0 }}>
                    <defs>
                      <linearGradient id="kgFill" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#2f8a57" stopOpacity={0.45} />
                        <stop offset="100%" stopColor="#2f8a57" stopOpacity={0.02} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid vertical={false} stroke="var(--line)" />
                    <XAxis dataKey="day" tick={{ fontSize: 11, fill: "var(--muted)" }} tickLine={false} axisLine={false} interval={4} />
                    <YAxis tick={{ fontSize: 11, fill: "var(--muted)" }} tickLine={false} axisLine={false} />
                    <Tooltip
                      cursor={{ stroke: "#2f8a57", strokeOpacity: 0.3 }}
                      contentStyle={{ background: "var(--panel)", border: "1px solid var(--line)", borderRadius: 12, fontSize: 12 }}
                      formatter={(v) => [kg(Number(v)), "Net weight"]}
                    />
                    <Area type="monotone" dataKey="kg" stroke="#1f6f43" strokeWidth={2} fill="url(#kgFill)" />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </Card>
            {data.next_pay_run ? <NextPayRun data={data} /> : <ByCrop data={data} />}
          </div>

          <div className="mb-6 grid gap-4 lg:grid-cols-3">
            {data.next_pay_run && <ByCrop data={data} />}
            <Card title="By collection point (30 days)" icon="sprout" className={cx(!data.payments_by_status && "lg:col-span-3")}>
              <ul className="space-y-4 text-sm">
                {data.by_collection_point.map((c) => {
                  const total = data.by_collection_point.reduce((s, x) => s + Number(x.net_kg), 0) || 1;
                  const share = (Number(c.net_kg) / total) * 100;
                  return (
                    <li key={c.collection_point}>
                      <div className="flex justify-between gap-2"><span className="font-medium">{c.collection_point}</span><span className="tabular">{kg(c.net_kg)}</span></div>
                      <div className="mt-1.5 h-2.5 rounded-full bg-leaf-50 dark:bg-white/5">
                        <div className="h-2.5 rounded-full bg-gradient-to-r from-leaf-600 to-lime-400" style={{ width: `${share}%` }} />
                      </div>
                      <p className="muted mt-1 text-xs">{Math.round(share)}% of intake · {kes(c.amount)}</p>
                    </li>
                  );
                })}
                {!data.by_collection_point.length && <li className="muted">No deliveries yet.</li>}
              </ul>
            </Card>
            {data.payments_by_status && <Payments counts={data.payments_by_status} />}
          </div>

          <Card title="Recent deliveries" icon="deliveries"
            actions={<Link href="/deliveries" className="inline-flex items-center gap-1 text-sm font-medium text-leaf-600 hover:underline">View all <Icon name="arrow" className="h-4 w-4" /></Link>}>
            <ul className="divide-y divide-[var(--line)]">
              {(recent.data?.results ?? []).slice(0, 6).map((d) => (
                <li key={d.id} className="flex items-center gap-3 py-3">
                  <span className={cx("grid h-11 w-11 shrink-0 place-items-center rounded-xl text-xl", CROP_BADGE[d.crop] ?? "bg-sky-50 dark:bg-sky-900/30")}>{CROP_EMOJI[d.crop] ?? "🌱"}</span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium">{d.farmer_name} <span className="muted font-normal">· {d.receipt_no}</span></p>
                    <p className="muted truncate text-xs">{label(d.variety)} {label(d.crop)}, {label(d.grade)} · {d.collection_point_name} · {dateTime(d.delivered_at)}</p>
                  </div>
                  <div className="hidden text-right sm:block">
                    <p className="tabular text-sm font-semibold">{kg(d.net_kg)}</p>
                    <p className="muted tabular text-xs">{kes(d.amount)}</p>
                  </div>
                  <Badge value={d.status} />
                </li>
              ))}
              {recent.data && !recent.data.results.length && <li className="muted py-6 text-center text-sm">No deliveries yet.</li>}
            </ul>
          </Card>
        </>
      )}
    </>
  );
}

function Hero({ name, place, data, intake30, manager }: { name: string; place: string; data: Dashboard | null; intake30: number; manager: boolean }) {
  const todayLong = new Date().toLocaleDateString("en-KE", { timeZone: "Africa/Nairobi", weekday: "long", day: "numeric", month: "long", year: "numeric" });
  const need = Number(data?.next_pay_run?.amount ?? 0);
  const float = data?.mpesa_float ? Number(data.mpesa_float.utility_available) : null;
  const notes: { icon: IconName; text: string; href?: string; cta?: string }[] = [];
  if (data) {
    if (data.pending_approval > 0) {
      notes.push(manager
        ? { icon: "clock", text: `${plural(data.pending_approval, "delivery is", "deliveries are")} waiting for approval`, href: "/deliveries?status=recorded", cta: "Review" }
        : { icon: "clock", text: `${plural(data.pending_approval, "delivery is", "deliveries are")} waiting for the office` });
    }
    if (manager && data.next_pay_run && float === null) notes.push({ icon: "phone", text: "M-Pesa float has not been checked", href: "/payruns", cta: "Pay runs" });
    if (manager && float !== null && float < need) notes.push({ icon: "alert", text: `M-Pesa float is short by ${kes(need - float)}`, href: "/payruns", cta: "Pay runs" });
  }

  return (
    <section className="relative mb-6 overflow-hidden rounded-3xl bg-leaf-900 text-white shadow-card">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={PHOTOS.fields.src(1600)} srcSet={srcSet(PHOTOS.fields.src, [800, 1280, 1920])} sizes="(min-width: 1024px) 1100px, 100vw"
        alt="" className="absolute inset-0 h-full w-full object-cover" />
      <div className="absolute inset-0 bg-gradient-to-r from-leaf-900/95 via-leaf-900/80 to-leaf-800/40" />
      <div className="relative flex flex-col gap-6 p-6 sm:p-8 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <p className="text-sm text-white/70">{todayLong}</p>
          <h1 className="mt-1 text-3xl font-semibold tracking-tight sm:text-4xl">Habari, {name}</h1>
          <p className="mt-1 text-white/75">{place}</p>
          {data && (
            <div className="mt-6 grid grid-cols-3 gap-3 sm:max-w-xl">
              <Glass label="Delivered today" value={`${whole(Number(data.today.net_kg))} kg`} />
              <Glass label="Deliveries today" value={String(data.today.deliveries)} />
              <Glass label="Last 30 days" value={`${whole(intake30)} kg`} />
            </div>
          )}
        </div>
        {data && (
          <div className="w-full rounded-2xl bg-white/10 p-4 ring-1 ring-white/20 backdrop-blur-md lg:w-80">
            <p className="flex items-center gap-2 text-sm font-semibold">
              <Icon name={notes.length ? "alert" : "check"} className={cx("h-5 w-5", notes.length ? "text-amber-300" : "text-lime-300")} />
              {notes.length ? "Needs attention" : "All clear"}
            </p>
            <ul className="mt-3 space-y-2.5 text-sm">
              {notes.map((n) => (
                <li key={n.text} className="flex items-start gap-2.5">
                  <Icon name={n.icon} className="mt-0.5 h-4 w-4 shrink-0 text-white/70" />
                  <span className="flex-1 text-white/90">{n.text}</span>
                  {n.href && <Link href={n.href} className="shrink-0 rounded-lg bg-white px-2 py-0.5 text-xs font-semibold text-leaf-800 hover:bg-leaf-50">{n.cta}</Link>}
                </li>
              ))}
              {!notes.length && <li className="text-white/80">Every delivery is approved and nothing is waiting on you.</li>}
            </ul>
          </div>
        )}
      </div>
    </section>
  );
}

function Glass({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl bg-white/10 px-3 py-2.5 ring-1 ring-white/20 backdrop-blur-md">
      <p className="text-xs text-white/70">{label}</p>
      <p className="tabular mt-0.5 whitespace-nowrap text-lg font-semibold sm:text-xl">{value}</p>
    </div>
  );
}

function NextPayRun({ data }: { data: Dashboard }) {
  const run = data.next_pay_run!;
  const need = Number(run.amount);
  const float = data.mpesa_float ? Number(data.mpesa_float.utility_available) : null;
  const short = float !== null && float < need;
  return (
    <section className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-leaf-600 via-leaf-700 to-leaf-900 p-5 text-white shadow-card">
      <div className="pointer-events-none absolute -right-12 -top-12 h-44 w-44 rounded-full bg-white/5" />
      <div className="pointer-events-none absolute -bottom-16 -left-10 h-40 w-40 rounded-full bg-lime-300/10" />
      <div className="relative">
        <p className="flex items-center gap-2 text-sm text-white/75"><Icon name="payruns" className="h-4 w-4" /> Next pay run</p>
        <p className="tabular mt-2 text-3xl font-semibold tracking-tight">{kes(run.amount)}</p>
        <p className="text-sm text-white/70">would go to {plural(run.farmers, "farmer", "farmers")} if sent today</p>
        <dl className="mt-5 space-y-2.5 border-t border-white/15 pt-4 text-sm">
          <div className="flex justify-between gap-2"><dt className="text-white/70">Carried forward</dt><dd className="tabular">{kes(run.carried_forward)}</dd></div>
          <div className="flex justify-between gap-2"><dt className="text-white/70">Awaiting approval</dt><dd className="tabular">{kes(run.awaiting_approval_amount)}</dd></div>
          <div className="flex justify-between gap-2">
            <dt className="text-white/70">M-Pesa float</dt>
            <dd className={cx("tabular text-right", short && "font-semibold text-amber-300")}>
              {float === null ? "Not checked" : kes(float)}
              {data.mpesa_float && <span className="block text-xs font-normal text-white/60">checked {dateTime(data.mpesa_float.checked_at)}</span>}
            </dd>
          </div>
        </dl>
        <Link href="/payruns" className="mt-5 flex items-center justify-center gap-2 rounded-xl bg-white px-3 py-2 text-sm font-semibold text-leaf-800 hover:bg-leaf-50">
          Open pay runs <Icon name="arrow" className="h-4 w-4" />
        </Link>
      </div>
    </section>
  );
}

function ByCrop({ data }: { data: Dashboard }) {
  const crops = data.by_crop.map((c, i) => ({ ...c, kg: Number(c.net_kg), colour: CROP_COLOURS[c.crop] ?? SPARE_COLOURS.at(i % SPARE_COLOURS.length)! }));
  const total = crops.reduce((s, c) => s + c.kg, 0);
  return (
    <Card title="By crop (30 days)" icon="sprout" tone="amber">
      {crops.length ? (
        <>
          <div className="relative mx-auto h-44 w-44">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={crops} dataKey="kg" nameKey="crop" innerRadius={56} outerRadius={80} paddingAngle={3} stroke="none">
                  {crops.map((c) => <Cell key={c.crop} fill={c.colour} />)}
                </Pie>
                <Tooltip contentStyle={{ background: "var(--panel)", border: "1px solid var(--line)", borderRadius: 12, fontSize: 12 }}
                  formatter={(v, n) => [kg(Number(v)), label(String(n))]} />
              </PieChart>
            </ResponsiveContainer>
            <div className="pointer-events-none absolute inset-0 grid place-items-center text-center">
              <div><p className="tabular text-lg font-semibold">{whole(total)}</p><p className="muted text-xs">kg</p></div>
            </div>
          </div>
          <ul className="mt-4 space-y-2 text-sm">
            {crops.map((c) => (
              <li key={c.crop} className="flex items-center gap-2">
                <span className="h-2.5 w-2.5 rounded-full" style={{ background: c.colour }} />
                <span className="flex-1">{CROP_EMOJI[c.crop] ?? "🌱"} {label(c.crop)}</span>
                <span className="tabular text-right">{kg(c.net_kg)}<span className="muted block text-xs">{kes(c.amount)}</span></span>
              </li>
            ))}
          </ul>
        </>
      ) : <p className="muted text-sm">No deliveries yet.</p>}
    </Card>
  );
}

const PAYMENT_TILE: Record<string, string> = {
  success: "bg-leaf-50 text-leaf-700 dark:bg-leaf-900/60 dark:text-leaf-200",
  failed: "bg-rose-50 text-rose-700 dark:bg-rose-900/30 dark:text-rose-200",
  sent: "bg-sky-50 text-sky-700 dark:bg-sky-900/30 dark:text-sky-200",
  queued: "bg-sky-50 text-sky-700 dark:bg-sky-900/30 dark:text-sky-200",
};

function Payments({ counts }: { counts: Record<string, number> }) {
  const entries = Object.entries(counts);
  return (
    <Card title="Payments, last 30 days" icon="send" tone="sky">
      {entries.length ? (
        <div className="grid grid-cols-2 gap-3">
          {entries.map(([s, n]) => (
            <div key={s} className={cx("rounded-xl p-3", PAYMENT_TILE[s] ?? "bg-violet-50 text-violet-700 dark:bg-violet-900/30 dark:text-violet-200")}>
              <p className="tabular text-2xl font-semibold">{n}</p>
              <p className="text-xs font-medium capitalize">{s.replace(/_/g, " ")}</p>
            </div>
          ))}
        </div>
      ) : <p className="muted text-sm">No payments yet.</p>}
    </Card>
  );
}
