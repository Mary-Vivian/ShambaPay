"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import FarmerForm from "@/components/FarmerForm";
import { Alert, Badge, Button, Card, Input, Modal, PageHeader, Pager, Select, Table, Td } from "@/components/ui";
import { get, Page, qs } from "@/lib/api";
import { kes } from "@/lib/format";
import { useLoad, useMe } from "@/lib/hooks";
import type { Farmer } from "@/lib/types";

function FarmersInner() {
  const router = useRouter();
  const params = useSearchParams();
  const { me } = useMe();
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [adding, setAdding] = useState(params.get("new") === "1");
  const { data, error, reload } = useLoad(() => get<Page<Farmer>>(`/farmers/${qs({ q, status, page })}`), [q, status, page]);
  const canRegister = me?.role === "clerk" || me?.role === "owner";
  const showBalance = me?.role !== "clerk";

  return (
    <>
      <PageHeader title="Farmers" subtitle={data ? `${data.count} registered` : undefined}
        actions={canRegister && <Button onClick={() => setAdding(true)}>Register farmer</Button>} />
      {error && <Alert>{error}</Alert>}
      <Card>
        <div className="mb-4 grid gap-3 sm:grid-cols-3">
          <Input placeholder="Search code, phone, name or ID" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} className="sm:col-span-2" />
          <Select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
            <option value="">All</option><option value="active">Active</option><option value="suspended">Suspended</option>
          </Select>
        </div>
        <Table empty={!data?.results.length} head={["Code", "Name", "Phone", "Location", "Group", showBalance ? "Balance" : "", "Status"]}>
          {data?.results.map((f) => (
            <tr key={f.id}>
              <Td><Link href={`/farmers/${f.id}`} className="font-medium text-leaf-600 hover:underline">{f.farmer_code}</Link></Td>
              <Td>{f.full_name}</Td>
              <Td>{f.mpesa_phone}</Td>
              <Td>{[f.village, f.ward].filter(Boolean).join(", ")}<br /><span className="muted text-xs">{f.collection_point_name}</span></Td>
              <Td>{f.group_name}</Td>
              <Td right>{showBalance && kes(f.balance)}</Td>
              <Td><Badge value={f.status} /></Td>
            </tr>
          ))}
        </Table>
        <Pager page={page} count={data?.count ?? 0} onPage={setPage} />
      </Card>
      <Modal open={adding} onClose={() => setAdding(false)} title="Register a farmer">
        <FarmerForm onSaved={(f) => { setAdding(false); reload(); router.push(`/farmers/${f.id}`); }} />
      </Modal>
    </>
  );
}

export default function FarmersPage() {
  return <Suspense><FarmersInner /></Suspense>;
}
