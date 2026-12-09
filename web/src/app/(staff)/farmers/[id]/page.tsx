"use client";

import { use, useState } from "react";

import FarmerForm from "@/components/FarmerForm";
import { Alert, Badge, Button, Card, Field, Input, Modal, PageHeader, Stat, Table, Td } from "@/components/ui";
import { download, get, Page, patch, qs } from "@/lib/api";
import { date, dateTime, kes, kg, label, today } from "@/lib/format";
import { useAction, useLoad, useMe } from "@/lib/hooks";
import type { Delivery, Farmer, LedgerEntry } from "@/lib/types";

interface Statement {
  opening_balance: string;
  closing_balance: string;
  totals: Record<string, string>;
  entries: LedgerEntry[];
}

export default function FarmerPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const { me } = useMe();
  const manager = me?.role === "owner" || me?.role === "accountant";
  const [from, setFrom] = useState(today(-30));
  const [to, setTo] = useState(today());
  const [editing, setEditing] = useState(false);
  const { data: farmer, error, setData } = useLoad(() => get<Farmer>(`/farmers/${id}/`), [id]);
  const { data: deliveries } = useLoad(() => get<Page<Delivery>>(`/deliveries/${qs({ farmer: id })}`), [id]);
  const { data: st } = useLoad(() => (manager ? get<Statement>(`/farmers/${id}/statement/${qs({ from, to })}`) : Promise.resolve(null)), [id, from, to, manager]);
  const act = useAction();

  const toggleStatus = async () => {
    if (!farmer) return;
    const f = await act.run(() => patch<Farmer>(`/farmers/${farmer.id}/`, { status: farmer.status === "active" ? "suspended" : "active" }));
    if (f) setData(f);
  };

  if (!farmer) return error ? <Alert>{error}</Alert> : null;
  return (
    <>
      <PageHeader title={farmer.full_name} subtitle={<>{farmer.farmer_code} · {farmer.mpesa_phone} · {farmer.collection_point_name} <Badge value={farmer.status} /></>}
        actions={<>
          {(me?.role === "owner" || me?.role === "clerk") && <Button variant="secondary" onClick={() => setEditing(true)}>Edit</Button>}
          {me?.role === "owner" && <Button variant={farmer.status === "active" ? "danger" : "secondary"} busy={act.busy} onClick={toggleStatus}>{farmer.status === "active" ? "Suspend" : "Reactivate"}</Button>}
        </>} />
      {act.error && <Alert>{act.error}</Alert>}
      <div className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {manager && <Stat icon="cash" tone="leaf" label="Balance owed" value={kes(farmer.balance)} />}
        <Stat icon="audit" tone="sky" label="National ID" value={<span className="text-lg">{farmer.national_id}</span>} />
        <Stat icon="sprout" tone="amber" label="Location" value={<span className="text-lg">{farmer.village || "—"}</span>} hint={[farmer.ward, farmer.county].filter(Boolean).join(", ")} />
        <Stat icon="leaf" tone="violet" label="Farm" value={<span className="text-lg">{farmer.farm_size_acres ? `${farmer.farm_size_acres} acres` : "—"}</span>} hint={farmer.crops.map(label).join(", ")} />
      </div>

      {manager && st && (
        <Card className="mb-6" title="Statement" actions={
          <div className="flex flex-wrap items-end gap-2">
            <Field label="From"><Input type="date" value={from} onChange={(e) => setFrom(e.target.value)} /></Field>
            <Field label="To"><Input type="date" value={to} onChange={(e) => setTo(e.target.value)} /></Field>
            <Button variant="secondary" onClick={() => download(`/farmers/${id}/statement/${qs({ from, to, format: "csv" })}`, "statement.csv")}>CSV</Button>
            <Button variant="secondary" onClick={() => download(`/farmers/${id}/statement/${qs({ from, to, format: "pdf" })}`, "statement.pdf")}>PDF</Button>
          </div>}>
          <Table empty={!st.entries.length} head={["Date", "Type", "Note", "Amount", "Balance"]}>
            <tr><Td /><Td className="muted">Opening balance</Td><Td /><Td /><Td right>{kes(st.opening_balance)}</Td></tr>
            {st.entries.map((e) => (
              <tr key={e.id}>
                <Td className="whitespace-nowrap">{date(e.entry_date)}</Td>
                <Td>{label(e.entry_type)}</Td>
                <Td>{e.note}</Td>
                <Td right className={Number(e.amount) < 0 ? "text-red-700 dark:text-red-400" : ""}>{kes(e.amount)}</Td>
                <Td right>{kes(e.running_balance)}</Td>
              </tr>
            ))}
            <tr><Td /><Td className="font-semibold">Closing balance</Td><Td /><Td /><Td right className="font-semibold">{kes(st.closing_balance)}</Td></tr>
          </Table>
        </Card>
      )}

      <Card title="Recent deliveries">
        <Table empty={!deliveries?.results.length} head={["Receipt", "Delivered", "Produce", "Net", "Amount", "Status"]}>
          {deliveries?.results.map((d) => (
            <tr key={d.id}>
              <Td>{d.receipt_no}</Td>
              <Td className="whitespace-nowrap">{dateTime(d.delivered_at)}</Td>
              <Td>{label(d.variety)} {label(d.crop)} · {label(d.grade)}</Td>
              <Td right>{kg(d.adjusted_net_kg)}</Td>
              <Td right>{kes(d.adjusted_amount)}</Td>
              <Td><Badge value={d.status} /></Td>
            </tr>
          ))}
        </Table>
      </Card>
      <Modal open={editing} onClose={() => setEditing(false)} title="Edit farmer">
        <FarmerForm farmer={farmer} onSaved={(f) => { setData({ ...farmer, ...f }); setEditing(false); }} />
      </Modal>
    </>
  );
}
