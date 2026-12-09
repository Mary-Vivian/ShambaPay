"use client";

import { FormEvent, use, useState } from "react";

import { Alert, Badge, Button, Card, Field, Input, Modal, PageHeader, Select, Stat, Table, Td } from "@/components/ui";
import { download, get, Page, patch, post, qs } from "@/lib/api";
import { date, dateTime, kes, kg, label, today } from "@/lib/format";
import { useAction, useLoad } from "@/lib/hooks";
import type { Buyer, Delivery, Lot } from "@/lib/types";

interface TraceRow {
  id: number;
  receipt_no: string; farmer_code: string; farmer_name: string; village: string; ward: string; county: string;
  delivered_at: string; collection_point: string; grade: string; net_kg: string; dry_matter_pct: string | null; maturity_pass: boolean | null;
}

export default function LotPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const { data, error, reload } = useLoad(() => get<{ lot: Lot; rows: TraceRow[] }>(`/lots/${id}/traceability/`), [id]);
  const lot = data?.lot;
  const { data: available, reload: reloadAvail } = useLoad(
    () => (lot && lot.status === "open" ? get<Page<Delivery>>(`/deliveries/${qs({ unassigned: true, crop: lot.crop, status: "approved" })}`) : Promise.resolve(null)),
    [lot?.id, lot?.status, lot?.crop],
  );
  const { data: buyers } = useLoad(() => get<Page<Buyer>>("/buyers/"));
  const [picked, setPicked] = useState<number[]>([]);
  const [selling, setSelling] = useState(false);
  const [sale, setSale] = useState({ buyer: "", kg_sold: "", price_per_kg: "", sold_at: today(), invoice_ref: "" });
  const act = useAction();

  const refresh = () => { reload(); reloadAvail(); setPicked([]); };
  const call = async (fn: () => Promise<unknown>) => { if (await act.run(fn)) refresh(); };

  const recordSale = async (e: FormEvent) => {
    e.preventDefault();
    if (await act.run(() => post(`/lots/${id}/sale/`, { ...sale, buyer: Number(sale.buyer) }))) { setSelling(false); refresh(); }
  };

  if (!lot) return error ? <Alert>{error}</Alert> : null;
  return (
    <>
      <PageHeader title={lot.lot_code} subtitle={<>{label(lot.variety)} {label(lot.crop)} · {label(lot.grade) || "mixed grades"} · <Badge value={lot.status} /></>}
        actions={<>
          {lot.status === "open" && <Button variant="secondary" busy={act.busy} onClick={() => call(() => post(`/lots/${id}/close/`))}>Close lot</Button>}
          {lot.status === "closed" && <Button variant="ghost" busy={act.busy} onClick={() => call(() => post(`/lots/${id}/reopen/`))}>Reopen</Button>}
          {lot.status === "closed" && <Button onClick={() => { setSale({ ...sale, kg_sold: lot.totals.net_kg }); setSelling(true); }}>Record sale</Button>}
          <Button variant="secondary" onClick={() => download(`/lots/${id}/traceability.pdf`, `${lot.lot_code}.pdf`)}>Traceability PDF</Button>
        </>} />
      {act.error && <Alert>{act.error}</Alert>}
      <div className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat icon="scale" tone="leaf" label="Net weight" value={kg(lot.totals.net_kg)} hint={`${lot.totals.deliveries} deliveries · ${lot.totals.farmers} farmers`} />
        <Stat icon="farmers" tone="amber" label="Paid to farmers" value={kes(lot.totals.cost)} />
        <Stat icon="buyers" tone="sky" label="Sale" value={lot.sale ? kes(lot.sale.amount) : "—"} hint={lot.sale ? `${lot.sale.buyer_name} · ${date(lot.sale.sold_at)}` : undefined} />
        <Stat icon="reports" tone="violet" label="Margin" value={lot.margin ? kes(lot.margin.margin) : "—"} hint={lot.margin ? `${lot.margin.margin_pct}% of revenue` : undefined} />
      </div>
      {lot.sale && (
        <Card className="mb-6" title="Buyer payment">
          {lot.sale.buyer_paid_at ? <p className="text-sm">Paid {date(lot.sale.buyer_paid_at)} · ref {lot.sale.buyer_payment_ref || "—"}</p> : (
            <form className="flex flex-wrap items-end gap-2" onSubmit={(e) => { e.preventDefault(); const fd = new FormData(e.currentTarget);
              call(() => patch(`/lots/${id}/sale/`, { buyer_paid_at: fd.get("paid"), buyer_payment_ref: fd.get("ref") })); }}>
              <Field label="Buyer paid on"><Input name="paid" type="date" required defaultValue={today()} /></Field>
              <Field label="Reference"><Input name="ref" /></Field>
              <Button type="submit" busy={act.busy}>Mark paid</Button>
            </form>
          )}
        </Card>
      )}
      <Card className="mb-6" title="Traceability">
        <Table empty={!data.rows.length} head={["Receipt", "Farmer", "Village / ward", "Delivered", "Collection point", "Grade", "Net", "DM %", "Maturity", ""]}>
          {data.rows.map((r) => (
            <tr key={r.receipt_no}>
              <Td>{r.receipt_no}</Td><Td>{r.farmer_code}<br /><span className="muted text-xs">{r.farmer_name}</span></Td>
              <Td>{[r.village, r.ward].filter(Boolean).join(", ")}<br /><span className="muted text-xs">{r.county}</span></Td>
              <Td className="whitespace-nowrap">{dateTime(r.delivered_at)}</Td><Td>{r.collection_point}</Td><Td>{label(r.grade)}</Td>
              <Td right>{kg(r.net_kg)}</Td><Td right>{r.dry_matter_pct ?? ""}</Td>
              <Td>{r.maturity_pass === null ? "n/a" : r.maturity_pass ? "Pass" : <span className="text-red-600">Fail</span>}</Td>
              <Td>{lot.status === "open" && <Button variant="ghost" className="px-2 py-1 text-xs" onClick={() => call(() => post(`/lots/${id}/remove-deliveries/`, { delivery_ids: [r.id] }))}>Remove</Button>}</Td>
            </tr>
          ))}
        </Table>
      </Card>
      {lot.status === "open" && (
        <Card title="Approved deliveries not in a lot" actions={picked.length > 0 && <Button busy={act.busy} onClick={() => call(() => post(`/lots/${id}/add-deliveries/`, { delivery_ids: picked }))}>Add {picked.length} to lot</Button>}>
          <Table empty={!available?.results.length} head={["", "Receipt", "Farmer", "Delivered", "Grade", "Net", "Maturity"]}>
            {available?.results.map((d) => (
              <tr key={d.id}>
                <Td><input type="checkbox" checked={picked.includes(d.id)} aria-label={`Pick ${d.receipt_no}`}
                  onChange={(e) => setPicked((p) => (e.target.checked ? [...p, d.id] : p.filter((x) => x !== d.id)))} /></Td>
                <Td>{d.receipt_no}</Td><Td>{d.farmer} · {d.farmer_name}</Td><Td>{dateTime(d.delivered_at)}</Td>
                <Td>{label(d.grade)}</Td><Td right>{kg(d.adjusted_net_kg)}</Td>
                <Td>{d.maturity_pass === null ? "n/a" : d.maturity_pass ? "Pass" : <span className="text-red-600">Fail</span>}</Td>
              </tr>
            ))}
          </Table>
        </Card>
      )}
      <Modal open={selling} onClose={() => setSelling(false)} title="Record sale">
        <form onSubmit={recordSale} className="grid grid-cols-2 gap-3">
          {act.error && <div className="col-span-2"><Alert>{act.error}</Alert></div>}
          <Field label="Buyer" error={act.fields.buyer} className="col-span-2">
            <Select required value={sale.buyer} onChange={(e) => setSale({ ...sale, buyer: e.target.value })}>
              <option value="">Choose…</option>
              {buyers?.results.map((b) => <option key={b.id} value={b.id}>{b.name} ({label(b.type)})</option>)}
            </Select>
          </Field>
          <Field label="Kg sold" error={act.fields.kg_sold}><Input required type="number" step="0.01" value={sale.kg_sold} onChange={(e) => setSale({ ...sale, kg_sold: e.target.value })} /></Field>
          <Field label="Price per kg (KES)" error={act.fields.price_per_kg}><Input required type="number" step="0.01" value={sale.price_per_kg} onChange={(e) => setSale({ ...sale, price_per_kg: e.target.value })} /></Field>
          <Field label="Sold on"><Input required type="date" value={sale.sold_at} onChange={(e) => setSale({ ...sale, sold_at: e.target.value })} /></Field>
          <Field label="Invoice ref"><Input value={sale.invoice_ref} onChange={(e) => setSale({ ...sale, invoice_ref: e.target.value })} /></Field>
          <div className="col-span-2"><Button type="submit" busy={act.busy}>Save sale</Button></div>
        </form>
      </Modal>
    </>
  );
}
