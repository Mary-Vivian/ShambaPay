"use client";

import { FormEvent, useState } from "react";

import { Alert, Button, Card, Field, Input, Modal, PageHeader, Table, Td } from "@/components/ui";
import { get, Page, post } from "@/lib/api";
import { date, kes, label, today } from "@/lib/format";
import { useAction, useLoad, useMe } from "@/lib/hooks";
import type { Price } from "@/lib/types";

export default function PricesPage() {
  const { me } = useMe();
  const { data: current, reload } = useLoad(() => get<{ date: string; results: Price[] }>("/prices/current/"));
  const { data: history, reload: reloadHistory } = useLoad(() => get<Page<Price>>("/prices/?ordering=-created_at"));
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ crop: "", variety: "", grade: "", price_per_kg: "", effective_from: today(), note: "" });
  const act = useAction();

  const startFrom = (p?: Price) => {
    setF({ crop: p?.crop ?? "", variety: p?.variety ?? "", grade: p?.grade ?? "", price_per_kg: p?.price_per_kg ?? "", effective_from: today(), note: "" });
    setOpen(true);
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (await act.run(() => post("/prices/", f))) {
      setOpen(false);
      reload();
      reloadHistory();
    }
  };

  return (
    <>
      <PageHeader title="Price list" subtitle="A change adds a new row from a date. Past deliveries keep the price they were recorded at."
        actions={me?.role === "owner" && <Button onClick={() => startFrom()}>Set a price</Button>} />
      <Card className="mb-6" title={`In force today`}>
        <Table empty={!current?.results.length} head={["Crop", "Variety", "Grade", "Price / kg", "Since", "Set by", ""]}>
          {current?.results.map((p) => (
            <tr key={p.id}>
              <Td>{label(p.crop)}</Td><Td>{label(p.variety)}</Td><Td>{label(p.grade)}</Td>
              <Td right className="font-semibold">{kes(p.price_per_kg)}</Td>
              <Td>{date(p.effective_from)}</Td><Td>{p.set_by_name}</Td>
              <Td>{me?.role === "owner" && <Button variant="ghost" className="px-2 py-1 text-xs" onClick={() => startFrom(p)}>Change</Button>}</Td>
            </tr>
          ))}
        </Table>
      </Card>
      <Card title="History">
        <Table empty={!history?.results.length} head={["Crop / variety / grade", "Price / kg", "Effective from", "Note", "Set by"]}>
          {history?.results.map((p) => (
            <tr key={p.id}>
              <Td>{label(p.crop)} · {label(p.variety)} · {label(p.grade)}</Td>
              <Td right>{kes(p.price_per_kg)}</Td><Td>{date(p.effective_from)}</Td><Td>{p.note}</Td><Td>{p.set_by_name}</Td>
            </tr>
          ))}
        </Table>
      </Card>
      <Modal open={open} onClose={() => setOpen(false)} title="Set a price">
        <form onSubmit={submit} className="grid gap-3 sm:grid-cols-2">
          {act.error && <div className="sm:col-span-2"><Alert>{act.error}</Alert></div>}
          <Field label="Crop" error={act.fields.crop}><Input required placeholder="avocado" value={f.crop} onChange={(e) => setF({ ...f, crop: e.target.value })} /></Field>
          <Field label="Variety" error={act.fields.variety}><Input placeholder="hass" value={f.variety} onChange={(e) => setF({ ...f, variety: e.target.value })} /></Field>
          <Field label="Grade" error={act.fields.grade}><Input required placeholder="grade 1 export" value={f.grade} onChange={(e) => setF({ ...f, grade: e.target.value })} /></Field>
          <Field label="Price per kg (KES)" error={act.fields.price_per_kg}><Input required type="number" step="0.01" min="0.01" value={f.price_per_kg} onChange={(e) => setF({ ...f, price_per_kg: e.target.value })} /></Field>
          <Field label="Effective from" error={act.fields.effective_from}><Input required type="date" value={f.effective_from} onChange={(e) => setF({ ...f, effective_from: e.target.value })} /></Field>
          <Field label="Note"><Input value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} /></Field>
          <div className="sm:col-span-2"><Button type="submit" busy={act.busy}>Save price</Button></div>
        </form>
      </Modal>
    </>
  );
}
