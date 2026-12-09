"use client";

import { useSearchParams } from "next/navigation";
import { FormEvent, Suspense, useState } from "react";

import { Alert, Badge, Button, Card, Field, Input, Modal, PageHeader, Pager, Select, Table, Td } from "@/components/ui";
import { download, get, Page, post, qs } from "@/lib/api";
import { dateTime, kes, kg, label } from "@/lib/format";
import { useAction, useLoad, useMe } from "@/lib/hooks";
import type { Delivery } from "@/lib/types";

function DeliveriesInner() {
  const params = useSearchParams();
  const { me } = useMe();
  const [status, setStatus] = useState(params.get("status") ?? "");
  const [search, setSearch] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<number[]>([]);
  const [open, setOpen] = useState<Delivery | null>(null);
  const [mode, setMode] = useState<"view" | "void" | "adjust">("view");
  const [notice, setNotice] = useState<string | null>(null);
  const { data, error, reload } = useLoad(
    () => get<Page<Delivery>>(`/deliveries/${qs({ status, search, date_from: from, date_to: to, page })}`),
    [status, search, from, to, page],
  );
  const act = useAction();
  const canApprove = me?.role === "accountant" || me?.role === "owner";

  const approve = async (ids: number[]) => {
    const r = await act.run(() => post<{ approved: number[]; errors: { receipt_no: string; error: string }[] }>("/deliveries/approve-bulk/", { ids }));
    if (r) {
      setNotice(`${r.approved.length} approved.${r.errors.length ? ` Skipped: ${r.errors.map((e) => `${e.receipt_no} (${e.error})`).join("; ")}` : ""}`);
      setSelected([]);
      reload();
    }
  };

  const rows = data?.results ?? [];
  const recordedIds = rows.filter((d) => d.status === "recorded").map((d) => d.id);

  return (
    <>
      <PageHeader title="Deliveries" subtitle="Approved deliveries are locked. Corrections are adjustments, never edits."
        actions={canApprove && selected.length > 0 && <Button busy={act.busy} onClick={() => approve(selected)}>Approve {selected.length} selected</Button>} />
      {notice && <Alert tone="success">{notice}</Alert>}
      {(error || act.error) && <Alert>{error || act.error}</Alert>}
      <Card>
        <div className="mb-4 grid gap-3 sm:grid-cols-4">
          <Input placeholder="Receipt, farmer code, name or phone" value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }} />
          <Select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
            <option value="">All statuses</option>
            <option value="recorded">Recorded (awaiting approval)</option>
            <option value="approved">Approved</option>
            <option value="void">Void</option>
          </Select>
          <Input type="date" value={from} onChange={(e) => { setFrom(e.target.value); setPage(1); }} aria-label="From" />
          <Input type="date" value={to} onChange={(e) => { setTo(e.target.value); setPage(1); }} aria-label="To" />
        </div>
        <Table empty={!rows.length} head={[
          canApprove ? <input key="all" type="checkbox" aria-label="Select all recorded" checked={recordedIds.length > 0 && recordedIds.every((i) => selected.includes(i))}
            onChange={(e) => setSelected(e.target.checked ? recordedIds : [])} /> : "",
          "Receipt", "Delivered", "Farmer", "Produce", "Net", "Amount", "DM %", "Status", "",
        ]}>
          {rows.map((d) => (
            <tr key={d.id}>
              <Td>{canApprove && d.status === "recorded" && (
                <input type="checkbox" aria-label={`Select ${d.receipt_no}`} checked={selected.includes(d.id)}
                  onChange={(e) => setSelected((s) => (e.target.checked ? [...s, d.id] : s.filter((x) => x !== d.id)))} />
              )}</Td>
              <Td><button className="whitespace-nowrap font-medium text-leaf-600 hover:underline" onClick={() => { setOpen(d); setMode("view"); }}>{d.receipt_no}</button>
                {d.source === "android" && <span className="muted ml-1 text-xs">📱</span>}</Td>
              <Td className="whitespace-nowrap">{dateTime(d.delivered_at)}<br /><span className="muted text-xs">{d.collection_point_name}</span></Td>
              <Td>{d.farmer}<br /><span className="muted text-xs">{d.farmer_name}</span></Td>
              <Td className="whitespace-nowrap">{label(d.variety)} {label(d.crop)}<br /><span className="muted text-xs">{label(d.grade)}</span></Td>
              <Td right>{kg(d.adjusted_net_kg)}{d.adjustments.length > 0 && <span className="muted block text-xs">orig {d.net_kg}</span>}</Td>
              <Td right>{kes(d.adjusted_amount)}</Td>
              <Td right>{d.dry_matter_pct ?? ""}{d.maturity_pass === false && <span className="block text-xs text-red-600">fail</span>}</Td>
              <Td><Badge value={d.status} /></Td>
              <Td>{canApprove && d.status === "recorded" && <Button variant="secondary" className="px-2 py-1 text-xs" onClick={() => approve([d.id])}>Approve</Button>}</Td>
            </tr>
          ))}
        </Table>
        <Pager page={page} count={data?.count ?? 0} onPage={setPage} />
        <div className="mt-3">
          <Button variant="ghost" className="text-xs" onClick={() => download(`/reports/daily-collection/${qs({ date: from || undefined, format: "csv" })}`, "daily-collection.csv")}>
            Download daily collection CSV {from ? `for ${from}` : "for today"}
          </Button>
        </div>
      </Card>
      {open && <DeliveryModal d={open} mode={mode} setMode={setMode} role={me?.role} onClose={() => setOpen(null)} onDone={(msg) => { setNotice(msg); setOpen(null); reload(); }} />}
    </>
  );
}

function DeliveryModal({ d, mode, setMode, role, onClose, onDone }: {
  d: Delivery; mode: "view" | "void" | "adjust"; setMode: (m: "view" | "void" | "adjust") => void; role?: string; onClose: () => void; onDone: (msg: string) => void;
}) {
  const [reason, setReason] = useState("");
  const [kgDelta, setKgDelta] = useState("");
  const [amountDelta, setAmountDelta] = useState("");
  const act = useAction();
  const manager = role === "owner" || role === "accountant";

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (mode === "void") {
      const r = await act.run(() => post(`/deliveries/${d.id}/void/`, { reason }));
      if (r) onDone(`${d.receipt_no} voided.`);
    } else {
      const body: Record<string, string> = { reason };
      if (kgDelta) body.kg_delta = kgDelta;
      if (amountDelta) body.amount_delta = amountDelta;
      const r = await act.run(() => post(`/deliveries/${d.id}/adjust/`, body));
      if (r) onDone(`Adjustment added to ${d.receipt_no}.`);
    }
  };

  return (
    <Modal open onClose={onClose} title={d.receipt_no}>
      {mode === "view" && (
        <>
          <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
            <dt className="muted">Farmer</dt><dd>{d.farmer} · {d.farmer_name}</dd>
            <dt className="muted">Recorded by</dt><dd>{d.clerk_name}</dd>
            <dt className="muted">Gross / tare</dt><dd>{d.gross_kg} / {d.tare_kg} kg ({d.crate_count} crates)</dd>
            <dt className="muted">Net</dt><dd>{kg(d.net_kg)}</dd>
            <dt className="muted">Price</dt><dd>{kes(d.price_per_kg)}/kg</dd>
            <dt className="muted">Amount</dt><dd>{kes(d.amount)}</dd>
            {d.dry_matter_pct && (<><dt className="muted">Maturity</dt><dd>{d.dry_matter_pct}% DM · {d.maturity_pass ? "pass" : "fail"}</dd></>)}
            {d.lot_code && (<><dt className="muted">Lot</dt><dd>{d.lot_code}</dd></>)}
            <dt className="muted">Status</dt><dd><Badge value={d.status} /> {d.void_reason}</dd>
          </dl>
          {d.adjustments.length > 0 && (
            <div className="mt-4">
              <h4 className="mb-2 text-sm font-semibold">Adjustments</h4>
              <ul className="space-y-1 text-sm">
                {d.adjustments.map((a) => (
                  <li key={a.id}>{dateTime(a.created_at)} · {a.kg_delta} kg · {kes(a.amount_delta)} · {a.reason} <span className="muted">({a.created_by_name})</span></li>
                ))}
              </ul>
              <p className="mt-2 text-sm">Adjusted: <strong>{kg(d.adjusted_net_kg)} · {kes(d.adjusted_amount)}</strong></p>
            </div>
          )}
          <div className="mt-5 flex flex-wrap gap-2">
            {d.status === "recorded" && <Button variant="danger" onClick={() => setMode("void")}>Void</Button>}
            {d.status === "approved" && manager && <Button variant="secondary" onClick={() => setMode("adjust")}>Add adjustment</Button>}
          </div>
        </>
      )}
      {mode !== "view" && (
        <form onSubmit={submit} className="space-y-3">
          {act.error && <Alert>{act.error}</Alert>}
          {mode === "adjust" && (
            <>
              <p className="muted text-sm">Enter a signed change. A weight change is priced at the original {kes(d.price_per_kg)}/kg.</p>
              <div className="grid grid-cols-2 gap-3">
                <Field label="Weight change (kg)" error={act.fields.kg_delta}><Input type="number" step="0.01" placeholder="-3.00" value={kgDelta} onChange={(e) => setKgDelta(e.target.value)} /></Field>
                <Field label="Or amount change (KES)" error={act.fields.amount_delta}><Input type="number" step="0.01" placeholder="-210.00" value={amountDelta} onChange={(e) => setAmountDelta(e.target.value)} /></Field>
              </div>
            </>
          )}
          <Field label="Reason" error={act.fields.reason}><Input required value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
          <div className="flex gap-2">
            <Button type="submit" busy={act.busy} variant={mode === "void" ? "danger" : "primary"}>{mode === "void" ? "Void delivery" : "Save adjustment"}</Button>
            <Button type="button" variant="ghost" onClick={() => setMode("view")}>Back</Button>
          </div>
        </form>
      )}
    </Modal>
  );
}

export default function DeliveriesPage() {
  return <Suspense><DeliveriesInner /></Suspense>;
}
