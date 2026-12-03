"use client";

import { FormEvent, useState } from "react";

import FarmerPicker, { FarmerLite } from "@/components/FarmerPicker";
import { Alert, Button, Card, Field, Input, Modal, PageHeader, Pager, Select, Table, Td } from "@/components/ui";
import { get, Page, post, qs } from "@/lib/api";
import { date, kes, label, today } from "@/lib/format";
import { useAction, useLoad } from "@/lib/hooks";
import type { LedgerEntry } from "@/lib/types";

export default function LedgerPage() {
  const [type, setType] = useState("");
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState(false);
  const { data, error, reload } = useLoad(() => get<Page<LedgerEntry>>(`/ledger/entries/${qs({ entry_type: type, page })}`), [type, page]);
  const [farmer, setFarmer] = useState<FarmerLite | null>(null);
  const [f, setF] = useState({ entry_type: "advance", category: "advance", amount: "", reason: "", entry_date: today() });
  const act = useAction();

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!farmer) return;
    if (await act.run(() => post("/ledger/entries/", { ...f, farmer: farmer.id }))) {
      setOpen(false);
      setFarmer(null);
      setF({ ...f, amount: "", reason: "" });
      reload();
    }
  };

  return (
    <>
      <PageHeader title="Ledger" subtitle="Every shilling owed or paid is a row here. Rows are never edited or deleted."
        actions={<Button onClick={() => setOpen(true)}>Add deduction or advance</Button>} />
      {error && <Alert>{error}</Alert>}
      <Card>
        <div className="mb-4 max-w-xs">
          <Select value={type} onChange={(e) => { setType(e.target.value); setPage(1); }}>
            <option value="">All entry types</option>
            {["delivery_credit", "adjustment", "deduction", "advance", "payment"].map((t) => <option key={t} value={t}>{label(t)}</option>)}
          </Select>
        </div>
        <Table empty={!data?.results.length} head={["Date", "Farmer", "Type", "Note", "Amount", "By"]}>
          {data?.results.map((e) => (
            <tr key={e.id}>
              <Td className="whitespace-nowrap">{date(e.entry_date)}</Td>
              <Td>{e.farmer_code}<br /><span className="muted text-xs">{e.farmer_name}</span></Td>
              <Td>{label(e.entry_type)}</Td>
              <Td>{e.note}</Td>
              <Td right className={Number(e.amount) < 0 ? "text-red-700 dark:text-red-400" : ""}>{kes(e.amount)}</Td>
              <Td className="muted">{e.created_by_name ?? "system"}</Td>
            </tr>
          ))}
        </Table>
        <Pager page={page} count={data?.count ?? 0} onPage={setPage} />
      </Card>
      <Modal open={open} onClose={() => setOpen(false)} title="Add deduction or advance">
        <form onSubmit={submit} className="space-y-3">
          {act.error && <Alert>{act.error}</Alert>}
          <Field label="Farmer" error={act.fields.farmer}><FarmerPicker value={farmer} onChange={setFarmer} /></Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Type"><Select value={f.entry_type} onChange={(e) => setF({ ...f, entry_type: e.target.value })}>
              <option value="advance">Advance</option><option value="deduction">Deduction</option></Select></Field>
            <Field label="Category"><Select value={f.category} onChange={(e) => setF({ ...f, category: e.target.value })}>
              {["advance", "transport", "inputs", "loan_repayment", "other"].map((c) => <option key={c} value={c}>{label(c)}</option>)}</Select></Field>
            <Field label="Amount (KES)" error={act.fields.amount} hint="Enter a positive number; it is subtracted from the balance">
              <Input required type="number" step="0.01" min="0.01" value={f.amount} onChange={(e) => setF({ ...f, amount: e.target.value })} /></Field>
            <Field label="Date" error={act.fields.entry_date}><Input type="date" value={f.entry_date} onChange={(e) => setF({ ...f, entry_date: e.target.value })} /></Field>
          </div>
          <Field label="Reason" error={act.fields.reason}><Input required value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} /></Field>
          <Button type="submit" busy={act.busy} disabled={!farmer}>Save</Button>
        </form>
      </Modal>
    </>
  );
}
