"use client";

import { use, useEffect, useState } from "react";

import { Alert, Badge, Button, Card, Field, Input, Modal, PageHeader, Select, Stat, Table, Td } from "@/components/ui";
import { download, get, post } from "@/lib/api";
import { date, dateTime, kes } from "@/lib/format";
import { useAction, useLoad, useMe } from "@/lib/hooks";
import type { Payment, PayRun } from "@/lib/types";

interface FloatReading { utility_available: string | null; checked_at: string | null; requested_at: string; result_desc: string }
interface FloatInfo { latest: FloatReading | null; request: FloatReading | null; max_age_minutes: number }

/** The B2C Utility Account balance, which must cover the run before it is sent. */
function FloatCheck({ needed }: { needed: number }) {
  const { data, reload, setData } = useLoad(() => get<FloatInfo>("/mpesa/balance/"), []);
  const [waitingSince, setWaitingSince] = useState<number | null>(null);
  const act = useAction();
  // The answer comes back from Safaricom by callback, usually within seconds: poll for up to 30 s.
  useEffect(() => {
    if (waitingSince === null) return;
    const t = setInterval(() => (Date.now() - waitingSince > 30000 ? setWaitingSince(null) : reload()), 2000);
    return () => clearInterval(t);
  }, [waitingSince, reload]);
  useEffect(() => {
    const checked = data?.latest?.checked_at;
    if (waitingSince !== null && checked && Date.parse(checked) >= waitingSince - 5000) setWaitingSince(null);
  }, [data, waitingSince]);
  const waiting = waitingSince !== null;
  if (!data || data.max_age_minutes === 0) return null;
  const latest = data.latest;
  const fresh = latest?.checked_at && Date.now() - Date.parse(latest.checked_at) < data.max_age_minutes * 60000;
  const enough = fresh && latest?.utility_available != null && Number(latest.utility_available) >= needed;
  return (
    <Alert tone={enough ? "success" : "info"}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <span>
          M-Pesa float (B2C Utility Account): {latest?.utility_available != null ? kes(latest.utility_available) : "not checked"}
          {latest?.checked_at && ` · checked ${dateTime(latest.checked_at)}`}
          {!fresh && latest && ` · older than ${data.max_age_minutes} minutes, check again`}
          {fresh && !enough && ` · short of ${kes(needed)} for this run`}
          {latest?.result_desc && ` · ${latest.result_desc}`}
        </span>
        <Button variant="secondary" busy={waiting || act.busy} onClick={async () => {
          const r = await act.run(() => post<FloatInfo>("/mpesa/balance/"));
          if (r) { setData(r); if (r.request?.checked_at == null) setWaitingSince(Date.now()); }
        }}>Check float</Button>
      </div>
      {act.error && <span className="block pt-1">{act.error}</span>}
    </Alert>
  );
}

export default function PayRunPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const { me } = useMe();
  const { data: run, error, reload, setData } = useLoad(() => get<PayRun>(`/payruns/${id}/`), [id]);
  const { data: org } = useLoad(() => get<{ payouts_locked: boolean }>("/organization/"), []);
  const [cancelling, setCancelling] = useState(false);
  const [reason, setReason] = useState("");
  const [resolving, setResolving] = useState<Payment | null>(null);
  const [resolution, setResolution] = useState({ outcome: "success", receipt: "", reason: "" });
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

  const paymentCall = async (p: Payment, path: string, body: unknown = {}) => {
    const r = await act.run(() => post<Payment>(`/payments/${p.id}/${path}/`, body));
    if (r) reload();
    return r;
  };

  if (!run) return error ? <Alert>{error}</Alert> : null;
  const isCreator = me?.id === run.created_by;
  const payments = run.payments ?? [];
  const failed = payments.filter((p) => p.status === "failed").length;
  const review = payments.filter((p) => p.needs_review).length;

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
      {org?.payouts_locked && (run.status === "approved" || failed > 0) && (
        <Alert tone="info">
          Real M-Pesa payouts are not switched on for this business yet. ShambaPay switches them on after checking a new business; until then
          you can prepare and approve pay runs, but they cannot be sent.
        </Alert>
      )}
      {review > 0 && (
        <Alert>
          M-Pesa has not confirmed {review} payment{review > 1 ? "s" : ""} after repeated status checks. Look each one up on the M-Pesa statement,
          then {me?.role === "owner" ? "use Resolve to record whether it was paid" : "ask the owner to resolve it"}.
        </Alert>
      )}
      {(run.status === "approved" || (failed > 0 && run.status !== "processing")) && (
        <FloatCheck needed={run.status === "approved" ? Number(run.total) : payments.filter((p) => p.status === "failed").reduce((t, p) => t + Number(p.amount), 0)} />
      )}
      {run.status === "draft" && isCreator && <Alert tone="info">You created this run, so someone else (the owner) must approve it.</Alert>}
      {run.status === "draft" && me?.role === "accountant" && !isCreator && <Alert tone="info">Waiting for the owner to approve.</Alert>}
      <div className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat icon="cash" tone="leaf" label="Total" value={kes(run.total)} hint={`${payments.length} farmers · minimum ${kes(run.min_payout)}`} />
        <Stat icon="check" tone="leaf" label="Paid" value={run.counts.success} hint={kes(payments.filter((p) => p.status === "success").reduce((s, p) => s + Number(p.amount), 0))} />
        <Stat icon="clock" tone="sky" label="In flight" value={run.counts.queued + run.counts.sent} />
        <Stat icon="alert" tone={run.counts.failed ? "rose" : "violet"} label="Failed" value={run.counts.failed} />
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
                <Td>
                  <Badge value={p.status} />
                  {p.needs_review && <span className="block pt-1"><Badge value="failed" text="needs review" /></span>}
                  {p.attempts > 1 && <span className="muted block text-xs">{p.attempts} attempts</span>}
                  {p.status_checks > 0 && <span className="muted block text-xs">{p.status_checks} status check{p.status_checks > 1 ? "s" : ""}</span>}
                </Td>
                <Td>{p.mpesa_receipt}</Td>
                <Td className="max-w-56 text-xs">
                  {p.result_desc}
                  {p.status === "sent" && (
                    <span className="mt-1 flex gap-2">
                      <Button variant="secondary" busy={act.busy} onClick={() => paymentCall(p, "check-status")}>Check now</Button>
                      {me?.role === "owner" && p.needs_review && (
                        <Button variant="secondary" onClick={() => { setResolution({ outcome: "success", receipt: "", reason: "" }); setResolving(p); }}>Resolve</Button>
                      )}
                    </span>
                  )}
                </Td>
              </tr>
            );
          })}
        </Table>
      </Card>
      <Modal open={!!resolving} onClose={() => setResolving(null)} title={`Resolve payment to ${resolving?.farmer_code ?? ""}`}>
        <p className="muted mb-3 text-sm">
          Find {resolving && kes(resolving.amount)} to {resolving?.phone} on the M-Pesa statement. If it is there, record the receipt number.
          If it is not, mark it failed so it can be retried.
        </p>
        <Field label="Outcome" className="mb-3">
          <Select value={resolution.outcome} onChange={(e) => setResolution({ ...resolution, outcome: e.target.value })}>
            <option value="success">Paid: it is on the statement</option>
            <option value="failed">Not paid: mark failed</option>
          </Select>
        </Field>
        {resolution.outcome === "success" && (
          <Field label="M-Pesa receipt number" className="mb-3"><Input value={resolution.receipt} onChange={(e) => setResolution({ ...resolution, receipt: e.target.value })} /></Field>
        )}
        {act.error && <Alert>{act.error}</Alert>}
        <Field label="Reason" className="mb-3"><Input value={resolution.reason} onChange={(e) => setResolution({ ...resolution, reason: e.target.value })} /></Field>
        <Button
          disabled={!resolution.reason || (resolution.outcome === "success" && !resolution.receipt)}
          busy={act.busy}
          onClick={async () => { if (resolving && (await paymentCall(resolving, "resolve", resolution))) setResolving(null); }}
        >Save</Button>
      </Modal>
      <Modal open={cancelling} onClose={() => setCancelling(false)} title="Cancel pay run">
        <Field label="Reason" className="mb-3"><Input value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
        <Button variant="danger" disabled={!reason} busy={act.busy} onClick={async () => { await call("cancel", { reason }); setCancelling(false); }}>Cancel run</Button>
      </Modal>
    </>
  );
}
