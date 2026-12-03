"use client";

import { Fragment, useState } from "react";

import { Card, Input, PageHeader, Pager, Table, Td } from "@/components/ui";
import { get, Page, qs } from "@/lib/api";
import { dateTime } from "@/lib/format";
import { useLoad } from "@/lib/hooks";
import type { AuditRow } from "@/lib/types";

export default function AuditPage() {
  const [entity, setEntity] = useState("");
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState<number | null>(null);
  const { data } = useLoad(() => get<Page<AuditRow>>(`/audit-logs/${qs({ entity, page })}`), [entity, page]);
  return (
    <>
      <PageHeader title="Audit log" subtitle="Written on every create, update, approval, export and payment. It cannot be edited." />
      <Card>
        <div className="mb-4 max-w-xs"><Input placeholder="Filter by table, e.g. deliveries" value={entity} onChange={(e) => { setEntity(e.target.value); setPage(1); }} /></div>
        <Table empty={!data?.results.length} head={["When", "Who", "Action", "Record", "IP", ""]}>
          {data?.results.map((a) => (
            <Fragment key={a.id}>
              <tr>
                <Td className="whitespace-nowrap">{dateTime(a.created_at)}</Td>
                <Td>{a.user_name ?? "system"}</Td>
                <Td>{a.action}</Td>
                <Td>{a.entity} #{a.entity_id}</Td>
                <Td className="muted text-xs">{a.ip}</Td>
                <Td><button className="text-xs text-leaf-600 hover:underline" onClick={() => setOpen(open === a.id ? null : a.id)}>{open === a.id ? "Hide" : "Details"}</button></Td>
              </tr>
              {open === a.id && (
                <tr><Td className="text-xs">
                  <pre className="max-w-[80vw] overflow-x-auto whitespace-pre-wrap">{JSON.stringify({ before: a.before, after: a.after }, null, 2)}</pre>
                </Td></tr>
              )}
            </Fragment>
          ))}
        </Table>
        <Pager page={page} count={data?.count ?? 0} onPage={setPage} />
      </Card>
    </>
  );
}
