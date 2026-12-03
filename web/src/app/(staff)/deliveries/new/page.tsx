"use client";

import Link from "next/link";
import { FormEvent, useMemo, useState } from "react";

import FarmerPicker, { FarmerLite } from "@/components/FarmerPicker";
import { Alert, Button, Card, Field, Input, PageHeader, Select } from "@/components/ui";
import { get, post } from "@/lib/api";
import { dateTime, kes, kg, label, localInputToIso, nowLocalInput, uuid } from "@/lib/format";
import { useAction, useLoad } from "@/lib/hooks";
import type { Delivery, Price } from "@/lib/types";

const TARE_PER_CRATE = 1.25;

export default function RecordDeliveryPage() {
  const { data: prices } = useLoad(() => get<{ results: Price[] }>("/prices/current/").then((r) => r.results));
  const [farmer, setFarmer] = useState<FarmerLite | null>(null);
  const [crop, setCrop] = useState("");
  const [variety, setVariety] = useState("");
  const [grade, setGrade] = useState("");
  const [crates, setCrates] = useState("");
  const [gross, setGross] = useState("");
  const [tare, setTare] = useState("");
  const [dm, setDm] = useState("");
  const [maturity, setMaturity] = useState("");
  const [when, setWhen] = useState(nowLocalInput());
  const [clientUuid, setClientUuid] = useState(uuid());
  const [receipt, setReceipt] = useState<Delivery | null>(null);
  const { busy, error, fields, run } = useAction();

  const crops = useMemo(() => [...new Set((prices ?? []).map((p) => p.crop))], [prices]);
  const varieties = useMemo(() => [...new Set((prices ?? []).filter((p) => p.crop === crop).map((p) => p.variety))], [prices, crop]);
  const grades = (prices ?? []).filter((p) => p.crop === crop && p.variety === variety);
  const price = grades.find((g) => g.grade === grade);
  const tareValue = tare !== "" ? Number(tare) : Number(crates || 0) * TARE_PER_CRATE;
  const net = Math.max(0, Number(gross || 0) - tareValue);

  const reset = () => {
    setFarmer(null); setGross(""); setTare(""); setCrates(""); setDm(""); setMaturity("");
    setWhen(nowLocalInput()); setClientUuid(uuid());
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!farmer) return;
    const d = await run(() => post<Delivery>("/deliveries/", {
      client_uuid: clientUuid, farmer: farmer.farmer_code, crop, variety, grade,
      crate_count: Number(crates || 0), gross_kg: gross, tare_kg: tareValue.toFixed(2),
      dry_matter_pct: crop === "avocado" ? dm : null,
      maturity_pass: crop === "avocado" ? maturity === "pass" : null,
      delivered_at: localInputToIso(when),
    }));
    if (d) { setReceipt(d); reset(); }
  };

  return (
    <>
      <PageHeader title="Record a delivery" subtitle="The server looks up today's price and works out the amount." />
      {receipt && (
        <Card className="mb-6 border-leaf-500" title="Receipt" actions={<Button variant="secondary" onClick={() => window.print()}>Print</Button>}>
          <div className="grid gap-1 text-sm sm:grid-cols-2">
            <p><span className="muted">Receipt</span> <strong>{receipt.receipt_no}</strong></p>
            <p><span className="muted">Time</span> {dateTime(receipt.delivered_at)}</p>
            <p><span className="muted">Farmer</span> {receipt.farmer} · {receipt.farmer_name}</p>
            <p><span className="muted">Produce</span> {label(receipt.variety)} {label(receipt.crop)}, {label(receipt.grade)}</p>
            <p><span className="muted">Net</span> {kg(receipt.net_kg)} ({receipt.gross_kg} gross − {receipt.tare_kg} tare)</p>
            <p><span className="muted">Amount</span> <strong>{kes(receipt.amount)}</strong> at {kes(receipt.price_per_kg)}/kg</p>
          </div>
          <p className="muted mt-2 text-xs">An SMS receipt has been queued to the farmer if they consented to SMS.</p>
        </Card>
      )}
      <Card>
        {error && <Alert>{error}</Alert>}
        <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
          <Field label="Farmer" error={fields.farmer} className="sm:col-span-2">
            <FarmerPicker value={farmer} onChange={setFarmer} />
            <span className="muted mt-1 block text-xs">Not registered yet? <Link href="/farmers?new=1" className="text-leaf-600 hover:underline">Register the farmer</Link></span>
          </Field>
          <Field label="Crop">
            <Select required value={crop} onChange={(e) => { setCrop(e.target.value); setVariety(""); setGrade(""); }}>
              <option value="">Choose…</option>
              {crops.map((c) => <option key={c} value={c}>{label(c)}</option>)}
            </Select>
          </Field>
          <Field label="Variety">
            <Select value={variety} onChange={(e) => { setVariety(e.target.value); setGrade(""); }} disabled={!crop}>
              <option value="">Choose…</option>
              {varieties.map((v) => <option key={v} value={v}>{label(v) || "(none)"}</option>)}
            </Select>
          </Field>
          <Field label="Grade" error={fields.grade}>
            <Select required value={grade} onChange={(e) => setGrade(e.target.value)} disabled={!crop}>
              <option value="">Choose…</option>
              {grades.map((g) => <option key={g.grade} value={g.grade}>{label(g.grade)} · {kes(g.price_per_kg)}/kg</option>)}
            </Select>
          </Field>
          <Field label="Delivered at" error={fields.delivered_at}>
            <Input type="datetime-local" required value={when} onChange={(e) => setWhen(e.target.value)} />
          </Field>
          <Field label="Crates" hint={`Tare defaults to ${TARE_PER_CRATE} kg per crate`}>
            <Input type="number" min={0} inputMode="numeric" value={crates} onChange={(e) => setCrates(e.target.value)} />
          </Field>
          <Field label="Gross weight (kg)" error={fields.gross_kg}>
            <Input type="number" step="0.01" min="0.01" required inputMode="decimal" value={gross} onChange={(e) => setGross(e.target.value)} />
          </Field>
          <Field label="Tare (kg)" error={fields.tare_kg} hint="Leave blank to use the crate default">
            <Input type="number" step="0.01" min="0" inputMode="decimal" placeholder={tareValue.toFixed(2)} value={tare} onChange={(e) => setTare(e.target.value)} />
          </Field>
          {crop === "avocado" && (
            <>
              <Field label="Dry matter %" error={fields.dry_matter_pct}>
                <Input type="number" step="0.1" min="0" max="100" required value={dm} onChange={(e) => setDm(e.target.value)} />
              </Field>
              <Field label="Maturity test">
                <Select required value={maturity} onChange={(e) => setMaturity(e.target.value)}>
                  <option value="">Choose…</option>
                  <option value="pass">Pass</option>
                  <option value="fail">Fail</option>
                </Select>
              </Field>
            </>
          )}
          <div className="sm:col-span-2 flex flex-col gap-3 rounded-lg bg-leaf-50 p-3 text-sm dark:bg-white/5 sm:flex-row sm:items-center sm:justify-between">
            <span>Net <strong className="tabular">{kg(net)}</strong>{price && <> · estimate <strong className="tabular">{kes(net * Number(price.price_per_kg))}</strong></>}</span>
            <Button type="submit" busy={busy} disabled={!farmer || !grade || !gross}>Save delivery</Button>
          </div>
        </form>
      </Card>
    </>
  );
}
