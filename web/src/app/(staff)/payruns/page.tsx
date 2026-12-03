"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import { Alert, Badge, Button, Card, Field, Input, Modal, PageHeader, Table, Td } from "@/components/ui";
import { get, Page, post } from "@/lib/api";
import { date, kes, today } from "@/lib/format";
import { useAction, useLoad } from "@/lib/hooks";
import type { PayRun } from "@/lib/types";

export default function PayRunsPage() {
  const router = useRouter();
  const { data, error } = useLoad(() => get<Page<PayRun>>("/payruns/"));
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ period_start: today(-7), period_end: today(-1), note: "" });
  const act = useAction();

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const run = await act.run(() => post<PayRun>("/payruns/", f));
    if (run) router.push(`/payruns/${run.id}`);
  };

  return (
    <>
      <PageHeader title="Pay runs" subtitle="Draft, then approval by a second person, then M-Pesa."
        actions={<Button onClick={() => setOpen(true)}>New pay run</Button>} />
      {error && <Alert>{error}</Alert>}
      <Card>
        <Table empty={!data?.results.length} head={["Run", "Period", "Total", "Payments", "Created by", "Approved by", "Status"]}>
          {data?.results.map((r) => (
            <tr key={r.id}>
              <Td><Link href={`/payruns/${r.id}`} className="font-medium text-leaf-600 hover:underline">#{r.id}</Link></Td>
              <Td className="whitespace-nowrap">{date(r.period_start)} – {date(r.period_end)}</Td>
              <Td right>{kes(r.total)}</Td>
              <Td className="text-xs">{Object.entries(r.counts).filter(([, n]) => n).map(([s, n]) => `${n} ${s}`).join(", ")}</Td>
              <Td>{r.created_by_name}</Td>
              <Td>{r.approved_by_name ?? "—"}</Td>
              <Td><Badge value={r.status} /></Td>
            </tr>
          ))}
        </Table>
      </Card>
      <Modal open={open} onClose={() => setOpen(false)} title="New pay run">
        <form onSubmit={submit} className="space-y-3">
          {act.error && <Alert>{act.error}</Alert>}
          <p className="muted text-sm">Each farmer is paid their balance for deliveries up to the end date, minus deductions and advances, rounded down to whole shillings. Balances under the minimum payout carry forward.</p>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Period start" error={act.fields.period_start}><Input type="date" required value={f.period_start} onChange={(e) => setF({ ...f, period_start: e.target.value })} /></Field>
            <Field label="Period end" error={act.fields.period_end}><Input type="date" required max={today()} value={f.period_end} onChange={(e) => setF({ ...f, period_end: e.target.value })} /></Field>
          </div>
          <Field label="Note"><Input value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} /></Field>
          <Button type="submit" busy={act.busy}>Create draft</Button>
        </form>
      </Modal>
    </>
  );
}
