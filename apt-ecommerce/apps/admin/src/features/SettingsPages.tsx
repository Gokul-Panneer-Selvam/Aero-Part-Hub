"use client";

import { useState, type FormEvent } from "react";
import { Check, Plus } from "lucide-react";
import { useAudit, usePolicies, useSavePolicy, useSaveStaff, useStaff } from "@aeroparthub/data";
import { ADMIN_ROLES, type AdminRole, type StaffMember } from "@aeroparthub/types";
import { useToast } from "@/lib/useToast";
import { Heading, ListCard, LoadingBlock, Modal, PageButton, Status, Tabs, matches } from "@/components/ui";

/* ───────────── Staff ───────────── */

function StaffForm({ member, onClose, onSave }: { member: StaffMember | null; onClose: () => void; onSave: (m: Omit<StaffMember, "id"> & { id?: string }) => void }) {
  const [name, setName] = useState(member?.name ?? "");
  const [email, setEmail] = useState(member?.email ?? "");
  const [roles, setRoles] = useState<AdminRole[]>(member?.roles ?? []);
  const [error, setError] = useState("");
  const toggle = (r: AdminRole) => setRoles((cur) => (cur.includes(r) ? cur.filter((x) => x !== r) : [...cur, r]));
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!name.trim() || !/^[^\s@]+@aeroparthub\.co$/i.test(email.trim()) || !roles.length) return setError("Add a name, a @aeroparthub.co email and at least one role.");
    onSave({ id: member?.id, name: name.trim(), email: email.trim(), roles, active: member?.active ?? true });
  };
  return (
    <Modal title={member ? "Edit staff roles" : "Invite a teammate"} onClose={onClose}>
      <form className="za-form-grid" onSubmit={submit}>
        <div className="za-field"><label>Full name</label><input value={name} onChange={(e) => setName(e.target.value)} placeholder="Teammate name" /></div>
        <div className="za-field"><label>AeroPartHub company email</label><input type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="name@aeroparthub.co" disabled={!!member} /></div>
        <div className="za-field full"><label>Assign one or more roles</label>
          <div className="za-role-checks">{ADMIN_ROLES.map((r) => <label key={r}><input type="checkbox" checked={roles.includes(r)} onChange={() => toggle(r)} />{r}</label>)}</div>
        </div>
        {error && <div className="za-notice full" role="alert" style={{ color: "#a0494b" }}>{error}</div>}
        <PageButton primary>{member ? "Save role changes" : "Send invitation"} <Check size={13} /></PageButton>
      </form>
    </Modal>
  );
}

export function Staff() {
  const { data: staff = [], isLoading } = useStaff();
  const save = useSaveStaff();
  const { toast, show } = useToast();
  const [editing, setEditing] = useState<StaffMember | "new" | null>(null);
  const [query, setQuery] = useState("");
  const staffRows = staff.filter((m) => matches(query, m.name, m.email, m.roles.join(" ")));
  const persist = (m: Omit<StaffMember, "id"> & { id?: string }, message: string) => save.mutate(m, { onSuccess: () => { setEditing(null); show(message); }, onError: (e) => show(e.message) });
  return (
    <>
      <Heading title="Staff" subtitle="Teammates and the roles that decide which admin pages they see." actions={<PageButton primary onClick={() => setEditing("new")}><Plus size={13} /> Add staff</PageButton>} />
      <ListCard query={query} onQuery={setQuery} count={staffRows.length} loading={isLoading}><table>
          <thead><tr><th>Teammate</th><th>Roles</th><th>Status</th><th>Actions</th></tr></thead>
          <tbody>{staffRows.map((m) => (
            <tr key={m.id}>
              <td><span className="adm-cust"><span className="adm-thumb">{m.name.split(" ").map((p) => p[0]).join("").slice(0, 2)}</span><span><b>{m.name}</b><small className="adm-sub">{m.email}</small></span></span></td>
              <td>{m.roles.map((r) => <span className="adm-type" key={r} style={{ marginRight: 4 }}>{r}</span>)}</td><td><Status>{m.active ? "Active" : "Inactive"}</Status></td>
              <td><div className="za-inline-actions"><button className="adm-mini" onClick={() => setEditing(m)}>Edit roles</button><button className="adm-mini" onClick={() => persist({ ...m, active: !m.active }, `${m.name} ${m.active ? "deactivated" : "reactivated"}.`)}>{m.active ? "Deactivate" : "Activate"}</button></div></td>
            </tr>
          ))}</tbody>
        </table></ListCard>
      {editing && <StaffForm member={editing === "new" ? null : editing} onClose={() => setEditing(null)} onSave={(m) => persist(m, m.id ? "Staff roles updated and added to the audit log." : "Invitation sent (demo).")} />}
      {toast}
    </>
  );
}

/* ───────────── Staff activity ───────────── */

export function StaffActivity() {
  const { data: entries = [], isLoading } = useAudit();
  const [query, setQuery] = useState("");
  const entryRows = entries.filter((e) => matches(query, e.actor, e.action, e.detail));
  return (
    <>
      <Heading title="Staff activity" subtitle="Every admin change is recorded here, newest first." />
      <ListCard query={query} onQuery={setQuery} count={entryRows.length} loading={isLoading}><table>
          <thead><tr><th>When</th><th>Who</th><th>Action</th><th>Details</th></tr></thead>
          <tbody>{entryRows.map((e) => <tr key={e.id}><td>{e.at}</td><td><strong>{e.actor}</strong></td><td>{e.action}</td><td>{e.detail}</td></tr>)}</tbody>
        </table></ListCard>
    </>
  );
}

/* ───────────── Store settings · policy pages ───────────── */

export function PolicyPages() {
  const { data: policies, isLoading } = usePolicies();
  const save = useSavePolicy();
  const { toast, show } = useToast();
  const [active, setActive] = useState("DGCA");
  const [draft, setDraft] = useState<{ key: string; title: string; summary: string; details: string } | null>(null);
  if (isLoading || !policies) return <LoadingBlock />;
  const key = policies[active] ? active : Object.keys(policies)[0];
  const policy = policies[key];
  const current = draft && draft.key === key ? draft : { key, title: policy.title, summary: policy.summary, details: policy.details.join("\n") };
  const submit = (event: FormEvent) => {
    event.preventDefault();
    const details = current.details.split("\n").map((l) => l.trim()).filter(Boolean);
    if (!current.title.trim() || !current.summary.trim() || !details.length) return show("A policy needs a title, a summary and at least one point.");
    save.mutate({ key, policy: { title: current.title.trim(), summary: current.summary.trim(), details } }, { onSuccess: () => { setDraft(null); show("Policy page published to the storefront."); } });
  };
  return (
    <>
      <Heading title="Store settings · Policy pages" subtitle="Edit the customer-facing policy and compliance pages." />
      <Tabs tabs={Object.keys(policies)} value={key} onChange={(k) => { setActive(k); setDraft(null); }} />
      <section className="adm-card" style={{ marginTop: 12 }}><form className="adm-card-body za-form-grid" onSubmit={submit}>
        <div className="za-field full"><label>Page title</label><input value={current.title} onChange={(e) => setDraft({ ...current, title: e.target.value })} /></div>
        <div className="za-field full"><label>Summary</label><textarea value={current.summary} onChange={(e) => setDraft({ ...current, summary: e.target.value })} /></div>
        <div className="za-field full"><label>Points · one per line</label><textarea style={{ minHeight: 140 }} value={current.details} onChange={(e) => setDraft({ ...current, details: e.target.value })} /></div>
        <div className="za-field full"><PageButton primary>Publish changes <Check size={13} /></PageButton></div>
      </form></section>
      {toast}
    </>
  );
}
