"use client";

import { FormEvent, useState } from "react";

import { get, patch, post } from "@/lib/api";
import { useAction, useLoad, useMe } from "@/lib/hooks";
import type { CollectionPoint, Farmer } from "@/lib/types";

import { Alert, Button, Field, Input, Select } from "./ui";

export default function FarmerForm({ farmer, onSaved }: { farmer?: Farmer; onSaved: (f: Farmer) => void }) {
  const { me } = useMe();
  const { data: points } = useLoad(() => get<{ results: CollectionPoint[] }>("/collection-points/").then((r) => r.results));
  const [f, setF] = useState({
    full_name: farmer?.full_name ?? "",
    national_id: farmer?.national_id ?? "",
    mpesa_phone: farmer?.mpesa_phone ?? "",
    collection_point: String(farmer?.collection_point ?? me?.collection_point?.id ?? ""),
    village: farmer?.village ?? "",
    ward: farmer?.ward ?? "",
    county: farmer?.county ?? me?.collection_point?.county ?? "",
    farm_size_acres: farmer?.farm_size_acres ?? "",
    crops: (farmer?.crops ?? []).join(", "),
    group_name: farmer?.group_name ?? "",
    consent_data: farmer?.consent_data ?? false,
    consent_sms: farmer?.consent_sms ?? false,
    language: farmer?.language ?? "en",
  });
  const act = useAction();
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setF({ ...f, [k]: e.target.type === "checkbox" ? (e.target as HTMLInputElement).checked : e.target.value });

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const body = {
      ...f,
      collection_point: Number(f.collection_point),
      farm_size_acres: f.farm_size_acres || null,
      crops: f.crops.split(",").map((c) => c.trim()).filter(Boolean),
    };
    const saved = await act.run(() => (farmer ? patch<Farmer>(`/farmers/${farmer.id}/`, body) : post<Farmer>("/farmers/", body)));
    if (saved) onSaved(saved);
  };

  const e = act.fields;
  return (
    <form onSubmit={submit} className="grid gap-3 sm:grid-cols-2">
      {act.error && <div className="sm:col-span-2"><Alert>{act.error}</Alert></div>}
      <Field label="Full name" error={e.full_name} className="sm:col-span-2"><Input required value={f.full_name} onChange={set("full_name")} /></Field>
      <Field label="National ID" error={e.national_id}><Input required inputMode="numeric" value={f.national_id} onChange={set("national_id")} /></Field>
      <Field label="M-Pesa phone" error={e.mpesa_phone} hint="07XX or 01XX, saved as 2547…"><Input required inputMode="tel" value={f.mpesa_phone} onChange={set("mpesa_phone")} /></Field>
      <Field label="Collection point" error={e.collection_point}>
        <Select required value={f.collection_point} onChange={set("collection_point")} disabled={me?.role === "clerk"}>
          <option value="">Choose…</option>
          {(points ?? []).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
        </Select>
      </Field>
      <Field label="County" error={e.county}><Input required value={f.county} onChange={set("county")} /></Field>
      <Field label="Village" error={e.village}><Input value={f.village} onChange={set("village")} /></Field>
      <Field label="Ward" error={e.ward}><Input value={f.ward} onChange={set("ward")} /></Field>
      <Field label="Farm size (acres)" error={e.farm_size_acres}><Input type="number" step="0.01" min="0" value={f.farm_size_acres} onChange={set("farm_size_acres")} /></Field>
      <Field label="Crops" hint="Comma separated, e.g. avocado, mango" error={e.crops}><Input value={f.crops} onChange={set("crops")} /></Field>
      <Field label="Group or cooperative" error={e.group_name}><Input value={f.group_name} onChange={set("group_name")} /></Field>
      <Field label="SMS language" error={e.language}>
        <Select value={f.language} onChange={set("language")}>
          <option value="en">English</option>
          <option value="sw">Kiswahili</option>
        </Select>
      </Field>
      <label className="flex items-start gap-2 text-sm sm:col-span-2">
        <input type="checkbox" className="mt-1" checked={f.consent_data} onChange={set("consent_data")} />
        <span>The farmer agrees that their details and deliveries are stored to calculate and make payments and to produce traceability reports for buyers.
          {e.consent_data && <span className="block text-xs text-red-600">{e.consent_data[0]}</span>}</span>
      </label>
      <label className="flex items-start gap-2 text-sm sm:col-span-2">
        <input type="checkbox" className="mt-1" checked={f.consent_sms} onChange={set("consent_sms")} />
        <span>The farmer agrees to receive SMS receipts and payment statements.</span>
      </label>
      <div className="sm:col-span-2"><Button type="submit" busy={act.busy}>{farmer ? "Save changes" : "Register farmer"}</Button></div>
    </form>
  );
}
