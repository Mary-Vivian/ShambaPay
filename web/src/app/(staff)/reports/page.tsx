"use client";

import { useState } from "react";

import { Alert, Button, Card, Field, Input, PageHeader, Table, Td } from "@/components/ui";
import { download, get, qs } from "@/lib/api";
import { kes, kg, label, today } from "@/lib/format";
import { useLoad, useMe } from "@/lib/hooks";

interface Daily {
  date: string;
  rows: { collection_point: string; crop: string; variety: string; grade: string; deliveries: number; farmers: number; approved: number; net_kg: string; amount: string }[];
  totals: { deliveries: number; farmers: number; net_kg: string; amount: string };
}

export default function ReportsPage() {
  const { me } = useMe();
  const [day, setDay] = useState(today());
  const [from, setFrom] = useState(today(-30));
  const [to, setTo] = useState(today());
  const { data, error } = useLoad(() => get<Daily>(`/reports/daily-collection/${qs({ date: day })}`), [day]);
  const manager = me?.role !== "clerk";

  return (
    <>
      <PageHeader title="Reports" />
      {error && <Alert>{error}</Alert>}
      <Card className="mb-6" title="Daily collection" actions={
        <div className="flex items-end gap-2">
          <Input type="date" value={day} onChange={(e) => setDay(e.target.value)} aria-label="Day" />
          <Button variant="secondary" onClick={() => download(`/reports/daily-collection/${qs({ date: day, format: "csv" })}`, `daily-${day}.csv`)}>CSV</Button>
        </div>}>
        <Table empty={!data?.rows.length} head={["Collection point", "Produce", "Deliveries", "Farmers", "Approved", "Net", "Value"]}>
          {data?.rows.map((r, i) => (
            <tr key={i}>
              <Td>{r.collection_point}</Td><Td>{label(r.variety)} {label(r.crop)} · {label(r.grade)}</Td>
              <Td right>{r.deliveries}</Td><Td right>{r.farmers}</Td><Td right>{r.approved}</Td><Td right>{kg(r.net_kg)}</Td><Td right>{kes(r.amount)}</Td>
            </tr>
          ))}
          {data && data.rows.length > 0 && (
            <tr className="font-semibold"><Td>Total</Td><Td /><Td right>{data.totals.deliveries}</Td><Td right>{data.totals.farmers}</Td><Td /><Td right>{kg(data.totals.net_kg)}</Td><Td right>{kes(data.totals.amount)}</Td></tr>
          )}
        </Table>
      </Card>
      {manager && (
        <Card title="Payments export">
          <div className="flex flex-wrap items-end gap-3">
            <Field label="Created from"><Input type="date" value={from} onChange={(e) => setFrom(e.target.value)} /></Field>
            <Field label="To"><Input type="date" value={to} onChange={(e) => setTo(e.target.value)} /></Field>
            <Button variant="secondary" onClick={() => download(`/reports/payments.csv${qs({ date_from: from, date_to: to })}`, "payments.csv")}>Download payments CSV</Button>
          </div>
          <p className="muted mt-3 text-sm">Farmer statements (PDF or CSV) are on each farmer&apos;s page. Lot traceability PDFs are on each lot.</p>
        </Card>
      )}
    </>
  );
}
