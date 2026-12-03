"use client";

import { use, useEffect, useState } from "react";

import { Alert, Badge, Button, Card, Field, Input, Modal, PageHeader, Stat, Table, Td } from "@/components/ui";
import { download, get, post } from "@/lib/api";
import { date, dateTime, kes } from "@/lib/format";
import { useAction, useLoad, useMe } from "@/lib/hooks";
import type { PayRun } from "@/lib/types";

export default function PayRunPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const { me } = useMe();
  const { data: run, error, reload, setData } = useLoad(() => get<PayRun>(`/payruns/${id}/`), [id]);
  const [cancelling, setCancelling] = useState(false);
  const [reason, setReason] = useState("");
  const act = useAction();

  // Poll while M-Pesa results are still arriving.
  useEffect(() => {
    if (run?.status !== "processing") return;
    const t = setInterval(reload, 4000);
    return () => clearInterval(t);
  }, [run?.status, reload]);

  const call = async (path: string, body: unknown = {}) => {
    const r = await act.run(() => post<PayRun>(`/payruns/${id}/${path}/`, body));
    if (r) setData(r);
  };

  if (!run) return error ? <Alert>{error}</Alert> : null;
  const isCreator = me?.id === run.created_by;
  const payments = run.payments ?? [];
  const failed = payments.filter((p) => p.status === "failed").length;

  return (
    <>
      <PageHeader title={`Pay run #${run.id}`} subtitle={<>{date(run.period_start)} to {date(run.period_end)} · <Badge value={run.status} /></>}
        actions={<>
          {run.status === "draft" && me?.role === "owner" && !isCreator && <Button busy={act.busy} onClick={() => call("approve")}>Approve</Button>}
          {run.status === "approved" && <Button busy={act.busy} onClick={() => call("execute")}>Send M-Pesa payments</Button>}
          {failed > 0 && run.status !== "processing" && <Button variant="secondary" busy={act.busy} onClick={() => call("retry-failed")}>Retry {failed} failed</Button>}
          {(run.status === "draft" || run.status === "approved") && <Button variant="danger" onClick={() => setCancelling(true)}>Cancel</Button>}
          <Button variant="secondary" onClick={() => download(`/reports/payments.csv?pay_run=${run.id}`, `payrun-${run.id}.csv`)}>CSV</Button>
        </>} />
      {act.error && <Alert>{act.error}</Alert>}
      {run.status === "draft" && isCreator && <Alert tone="info">You created this run, so someone else (the owner) must approve it.</Alert>}
      {run.status === "draft" && me?.role === "accountant" && !isCreator && <Alert tone="info">Waiting for the owner to approve.</Alert>}
      <div className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Total" value={kes(run.total)} hint={`${payments.length} farmers · minimum ${kes(run.min_payout)}`} />
        <Stat label="Paid" value={run.counts.success} hint={kes(payments.filter((p) => p.status === "success").reduce((s, p) => s + Number(p.amount), 0))} />
        <Stat label="In flight" value={run.counts.queued + run.counts.sent} />
        <Stat label="Failed" value={run.counts.failed} />
      </div>
      <Card>
        <p className="muted mb-3 text-xs">Created by {run.created_by_name} {dateTime(run.created_at)}{run.approved_by_name && ` · approved by ${run.approved_by_name} ${dateTime(run.approved_at)}`}{run.note && ` · ${run.note}`}</p>
        <Table empty={!payments.length} head={["Farmer", "Phone", "Credits", "Deductions", "Amount", "Status", "M-Pesa ref", "Result"]}>
          {payments.map((p) => {
            const b = p.breakdown || {};
            const credits = Number(b.delivery_credit ?? 0) + Number(b.adjustment ?? 0);
            const deductions = Number(b.deduction ?? 0) + Number(b.advance ?? 0) + Number(b.payment ?? 0);
            return (
              <tr key={p.id}>
                <Td>{p.farmer_code}<br /><span className="muted text-xs">{p.farmer_name}</span></Td>
                <Td>{p.phone}</Td>
                <Td right>{kes(credits)}</Td>
                <Td right>{kes(deductions)}</Td>
                <Td right className="font-semibold">{kes(p.amount)}</Td>
                <Td><Badge value={p.status} />{p.attempts > 1 && <span className="muted block text-xs">{p.attempts} attempts</span>}</Td>
                <Td>{p.mpesa_receipt}</Td>
                <Td className="max-w-56 text-xs">{p.result_desc}</Td>
              </tr>
            );
          })}
        </Table>
      </Card>
      <Modal open={cancelling} onClose={() => setCancelling(false)} title="Cancel pay run">
        <Field label="Reason" className="mb-3"><Input value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
        <Button variant="danger" disabled={!reason} busy={act.busy} onClick={async () => { await call("cancel", { reason }); setCancelling(false); }}>Cancel run</Button>
      </Modal>
    </>
  );
}
