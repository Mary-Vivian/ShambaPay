"use client";

import { useState } from "react";

import { Badge, Card, PageHeader, Pager, Table, Td } from "@/components/ui";
import { get, Page, qs } from "@/lib/api";
import { dateTime, label } from "@/lib/format";
import { useLoad } from "@/lib/hooks";
import type { SmsRow } from "@/lib/types";

export default function SmsPage() {
  const [page, setPage] = useState(1);
  const { data } = useLoad(() => get<Page<SmsRow>>(`/sms/${qs({ page })}`), [page]);
  return (
    <>
      <PageHeader title="SMS log" subtitle="One row per message: receipts, corrections, payment statements and portal codes." />
      <Card>
        <Table empty={!data?.results.length} head={["Sent", "To", "Purpose", "Message", "Status"]}>
          {data?.results.map((s) => (
            <tr key={s.id}>
              <Td className="whitespace-nowrap">{dateTime(s.created_at)}</Td>
              <Td>{s.farmer_code}<br /><span className="muted text-xs">{s.phone}</span></Td>
              <Td>{label(s.purpose)}</Td>
              <Td className="max-w-md text-xs">{s.purpose === "portal_otp" ? "(one-time code hidden)" : s.message}</Td>
              <Td><Badge value={s.status} />{s.error && <span className="block text-xs text-red-600">{s.error}</span>}</Td>
            </tr>
          ))}
        </Table>
        <Pager page={page} count={data?.count ?? 0} onPage={setPage} />
      </Card>
    </>
  );
}
