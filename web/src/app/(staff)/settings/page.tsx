"use client";

import { FormEvent, useState } from "react";

import { Alert, Badge, Button, Card, Field, Input, Modal, PageHeader, Select, Table, Td } from "@/components/ui";
import { get, Page, patch, post } from "@/lib/api";
import { dateTime } from "@/lib/format";
import { useAction, useLoad } from "@/lib/hooks";
import type { CollectionPoint, StaffUser } from "@/lib/types";

interface Org { name: string; slug: string; min_payout: string; sms_signature: string }

export default function SettingsPage() {
  const { data: org, setData: setOrg } = useLoad(() => get<Org>("/organization/"));
  const { data: users, reload: reloadUsers } = useLoad(() => get<Page<StaffUser>>("/users/"));
  const { data: points, reload: reloadPoints } = useLoad(() => get<Page<CollectionPoint>>("/collection-points/"));
  const [userModal, setUserModal] = useState<Partial<StaffUser> | null>(null);
  const [pointModal, setPointModal] = useState(false);
  const act = useAction();
  const [saved, setSaved] = useState(false);

  const saveOrg = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const fd = new FormData(e.currentTarget);
    const r = await act.run(() => patch<Org>("/organization/", { name: fd.get("name"), min_payout: fd.get("min_payout"), sms_signature: fd.get("sms_signature") }));
    if (r) { setOrg(r); setSaved(true); }
  };

  return (
    <>
      <PageHeader title="Settings" />
      {act.error && <Alert>{act.error}</Alert>}
      {saved && <Alert tone="success">Saved.</Alert>}
      {org && (
        <Card className="mb-6" title="Business">
          <form onSubmit={saveOrg} className="grid gap-3 sm:grid-cols-4 sm:items-end">
            <Field label="Name"><Input name="name" defaultValue={org.name} /></Field>
            <Field label="Minimum payout (KES)" hint="Smaller balances carry forward"><Input name="min_payout" type="number" step="0.01" min="10" defaultValue={org.min_payout} /></Field>
            <Field label="SMS signature"><Input name="sms_signature" maxLength={30} defaultValue={org.sms_signature} /></Field>
            <Button type="submit" busy={act.busy}>Save</Button>
          </form>
          <p className="muted mt-3 text-xs">Farmer portal link: <code>/portal/{org.slug}</code></p>
        </Card>
      )}
      <Card className="mb-6" title="Staff" actions={<Button onClick={() => setUserModal({ role: "clerk", is_active: true })}>Add user</Button>}>
        <Table empty={!users?.results.length} head={["Name", "Email", "Role", "Collection point", "Last sign in", "Status", ""]}>
          {users?.results.map((u) => (
            <tr key={u.id}>
              <Td>{u.name}</Td><Td>{u.email}</Td><Td className="capitalize">{u.role}</Td><Td>{u.collection_point_name ?? "—"}</Td>
              <Td>{dateTime(u.last_login)}</Td><Td><Badge value={u.is_active ? "active" : "suspended"} text={u.is_active ? "active" : "inactive"} /></Td>
              <Td><Button variant="ghost" className="px-2 py-1 text-xs" onClick={() => setUserModal(u)}>Edit</Button></Td>
            </tr>
          ))}
        </Table>
      </Card>
      <Card title="Collection points" actions={<Button onClick={() => setPointModal(true)}>Add point</Button>}>
        <Table empty={!points?.results.length} head={["Name", "County", "Location", "Status"]}>
          {points?.results.map((p) => <tr key={p.id}><Td>{p.name}</Td><Td>{p.county}</Td><Td>{p.location}</Td><Td><Badge value={p.is_active ? "active" : "suspended"} text={p.is_active ? "active" : "inactive"} /></Td></tr>)}
        </Table>
      </Card>
      {userModal && <UserModal user={userModal} points={points?.results ?? []} onClose={() => setUserModal(null)} onSaved={() => { setUserModal(null); reloadUsers(); }} />}
      <Modal open={pointModal} onClose={() => setPointModal(false)} title="Add collection point">
        <form className="space-y-3" onSubmit={async (e) => {
          e.preventDefault();
          const fd = new FormData(e.currentTarget);
          if (await act.run(() => post("/collection-points/", { name: fd.get("name"), county: fd.get("county"), location: fd.get("location") }))) { setPointModal(false); reloadPoints(); }
        }}>
          <Field label="Name" error={act.fields.name}><Input name="name" required /></Field>
          <Field label="County"><Input name="county" required /></Field>
          <Field label="Location"><Input name="location" /></Field>
          <Button type="submit" busy={act.busy}>Save</Button>
        </form>
      </Modal>
    </>
  );
}

function UserModal({ user, points, onClose, onSaved }: { user: Partial<StaffUser>; points: CollectionPoint[]; onClose: () => void; onSaved: () => void }) {
  const [f, setF] = useState({ name: user.name ?? "", email: user.email ?? "", phone: user.phone ?? "", role: user.role ?? "clerk",
    collection_point: String(user.collection_point ?? ""), is_active: user.is_active ?? true, password: "" });
  const act = useAction();
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const body: Record<string, unknown> = { ...f, collection_point: f.collection_point ? Number(f.collection_point) : null };
    if (!f.password) delete body.password;
    if (await act.run(() => (user.id ? patch(`/users/${user.id}/`, body) : post("/users/", body)))) onSaved();
  };
  return (
    <Modal open onClose={onClose} title={user.id ? "Edit user" : "Add user"}>
      <form onSubmit={submit} className="grid grid-cols-2 gap-3">
        {act.error && <div className="col-span-2"><Alert>{act.error}</Alert></div>}
        <Field label="Name" error={act.fields.name} className="col-span-2"><Input required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
        <Field label="Email" error={act.fields.email}><Input required type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></Field>
        <Field label="Phone" error={act.fields.phone}><Input value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} /></Field>
        <Field label="Role"><Select value={f.role} onChange={(e) => setF({ ...f, role: e.target.value as StaffUser["role"] })}>
          <option value="clerk">Clerk</option><option value="accountant">Accountant</option><option value="owner">Owner</option></Select></Field>
        <Field label="Collection point" error={act.fields.collection_point}><Select value={f.collection_point} onChange={(e) => setF({ ...f, collection_point: e.target.value })}>
          <option value="">—</option>{points.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</Select></Field>
        <Field label={user.id ? "New password (optional)" : "Password"} error={act.fields.password} className="col-span-2">
          <Input type="password" autoComplete="new-password" required={!user.id} value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} /></Field>
        <label className="col-span-2 flex items-center gap-2 text-sm"><input type="checkbox" checked={f.is_active} onChange={(e) => setF({ ...f, is_active: e.target.checked })} /> Active</label>
        <div className="col-span-2"><Button type="submit" busy={act.busy}>Save</Button></div>
      </form>
    </Modal>
  );
}
