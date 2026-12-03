"use client";

import { FormEvent, useState } from "react";

import { Alert, Button, Card, Field, Input, Modal, PageHeader, Select, Table, Td } from "@/components/ui";
import { get, Page, post } from "@/lib/api";
import { label } from "@/lib/format";
import { useAction, useLoad } from "@/lib/hooks";
import type { Buyer } from "@/lib/types";

export default function BuyersPage() {
  const { data, reload } = useLoad(() => get<Page<Buyer>>("/buyers/"));
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ name: "", type: "exporter", phone: "", email: "" });
  const act = useAction();
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (await act.run(() => post("/buyers/", f))) { setOpen(false); setF({ name: "", type: "exporter", phone: "", email: "" }); reload(); }
  };
  return (
    <>
      <PageHeader title="Buyers" subtitle="Exporters, oil processors and local buyers you sell lots to." actions={<Button onClick={() => setOpen(true)}>Add buyer</Button>} />
      <Card>
        <Table empty={!data?.results.length} head={["Name", "Type", "Phone", "Email"]}>
          {data?.results.map((b) => <tr key={b.id}><Td>{b.name}</Td><Td>{label(b.type)}</Td><Td>{b.phone}</Td><Td>{b.email}</Td></tr>)}
        </Table>
      </Card>
      <Modal open={open} onClose={() => setOpen(false)} title="Add buyer">
        <form onSubmit={submit} className="space-y-3">
          {act.error && <Alert>{act.error}</Alert>}
          <Field label="Name" error={act.fields.name}><Input required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
          <Field label="Type"><Select value={f.type} onChange={(e) => setF({ ...f, type: e.target.value })}>
            <option value="exporter">Exporter</option><option value="oil_processor">Oil processor</option><option value="local">Local buyer</option></Select></Field>
          <Field label="Phone" error={act.fields.phone}><Input value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} /></Field>
          <Field label="Email" error={act.fields.email}><Input type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></Field>
          <Button type="submit" busy={act.busy}>Save</Button>
        </form>
      </Modal>
    </>
  );
}
