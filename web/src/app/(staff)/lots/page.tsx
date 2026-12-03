"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import { Alert, Badge, Button, Card, Field, Input, Modal, PageHeader, Table, Td } from "@/components/ui";
import { get, Page, post } from "@/lib/api";
import { date, kes, kg, label } from "@/lib/format";
import { useAction, useLoad } from "@/lib/hooks";
import type { Lot } from "@/lib/types";

export default function LotsPage() {
  const router = useRouter();
  const { data, error } = useLoad(() => get<Page<Lot>>("/lots/"));
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ crop: "avocado", variety: "hass", grade: "", notes: "" });
  const act = useAction();

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const lot = await act.run(() => post<Lot>("/lots/", f));
    if (lot) router.push(`/lots/${lot.id}`);
  };

  return (
    <>
      <PageHeader title="Lots & sales" subtitle="Bulk deliveries into a lot, hand the buyer a traceability report, record the sale and see the margin."
        actions={<Button onClick={() => setOpen(true)}>New lot</Button>} />
      {error && <Alert>{error}</Alert>}
      <Card>
        <Table empty={!data?.results.length} head={["Lot", "Produce", "Deliveries", "Net", "Farmer cost", "Buyer", "Margin", "Status"]}>
          {data?.results.map((l) => (
            <tr key={l.id}>
              <Td><Link href={`/lots/${l.id}`} className="font-medium text-leaf-600 hover:underline">{l.lot_code}</Link><br /><span className="muted text-xs">{date(l.created_at)}</span></Td>
              <Td>{label(l.variety)} {label(l.crop)}<br /><span className="muted text-xs">{label(l.grade) || "mixed grades"}</span></Td>
              <Td right>{l.totals.deliveries} <span className="muted text-xs">({l.totals.farmers} farmers)</span></Td>
              <Td right>{kg(l.totals.net_kg)}</Td>
              <Td right>{kes(l.totals.cost)}</Td>
              <Td>{l.buyer_name ?? "—"}</Td>
              <Td right>{l.margin ? <>{kes(l.margin.margin)}<span className="muted block text-xs">{l.margin.margin_pct}%</span></> : "—"}</Td>
              <Td><Badge value={l.status} /></Td>
            </tr>
          ))}
        </Table>
      </Card>
      <Modal open={open} onClose={() => setOpen(false)} title="New lot">
        <form onSubmit={submit} className="grid grid-cols-2 gap-3">
          {act.error && <div className="col-span-2"><Alert>{act.error}</Alert></div>}
          <Field label="Crop" error={act.fields.crop}><Input required value={f.crop} onChange={(e) => setF({ ...f, crop: e.target.value })} /></Field>
          <Field label="Variety"><Input value={f.variety} onChange={(e) => setF({ ...f, variety: e.target.value })} /></Field>
          <Field label="Grade" hint="Blank for mixed"><Input value={f.grade} onChange={(e) => setF({ ...f, grade: e.target.value })} /></Field>
          <Field label="Notes"><Input value={f.notes} onChange={(e) => setF({ ...f, notes: e.target.value })} /></Field>
          <div className="col-span-2"><Button type="submit" busy={act.busy}>Create lot</Button></div>
        </form>
      </Modal>
    </>
  );
}
