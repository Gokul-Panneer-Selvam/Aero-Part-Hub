"use client";

import { useState, type FormEvent } from "react";
import { Check, Clock, Info, KeyRound, Plus, ShieldCheck } from "lucide-react";
import { useAudit, usePolicies, useSavePolicy, useSaveStaff, useStaff } from "@aeroparthub/data";
import { ADMIN_ROLES, type AdminRole, type AuditEntry, type StaffMember } from "@aeroparthub/types";
import { useToast } from "@/lib/useToast";
import { Heading, IconCell, ListCard, LoadingBlock, Modal, PageButton, Status, Tabs, matches } from "@/components/ui";

/* ───────────── Staff Management ───────────── */

function StaffForm({
  member,
  onClose,
  onSave,
}: {
  member: StaffMember | null;
  onClose: () => void;
  onSave: (m: Omit<StaffMember, "id"> & { id?: string }) => void;
}) {
  const [name, setName] = useState(member?.name ?? "");
  const [email, setEmail] = useState(member?.email ?? "");
  const [roles, setRoles] = useState<AdminRole[]>(member?.roles ?? []);
  const [error, setError] = useState("");

  const toggle = (r: AdminRole) =>
    setRoles((cur) => (cur.includes(r) ? cur.filter((x) => x !== r) : [...cur, r]));

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!name.trim() || !/^[^\s@]+@aeroparthub\.co$/i.test(email.trim()) || !roles.length) {
      return setError("Add a full name, an @aeroparthub.co email, and at least one role.");
    }
    onSave({ id: member?.id, name: name.trim(), email: email.trim(), roles, active: member?.active ?? true });
  };

  return (
    <Modal title={member ? "Edit staff roles" : "Invite a teammate"} onClose={onClose}>
      <form className="za-form-grid" onSubmit={submit}>
        <div className="za-field">
          <label>
            Full name
            <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Teammate name" />
          </label>
        </div>
        <div className="za-field">
          <label>
            AeroPartHub email
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@aeroparthub.co"
              disabled={!!member}
            />
          </label>
        </div>
        <div className="za-field full">
          <fieldset className="za-staff-role-group">
            <legend>Assign roles &amp; workspace access</legend>
            <div className="za-staff-role-options">
              {ADMIN_ROLES.map((r) => (
                <label key={r}>
                  <input type="checkbox" checked={roles.includes(r)} onChange={() => toggle(r)} />
                  <span>{r}</span>
                </label>
              ))}
            </div>
            <small>Users only see sidebar modules and actions permitted by their assigned role(s).</small>
          </fieldset>
        </div>
        {error && (
          <div className="za-notice full" role="alert" style={{ color: "#a0494b" }}>
            {error}
          </div>
        )}
        <div className="za-modal-actions full">
          <PageButton type="button" onClick={onClose}>
            Cancel
          </PageButton>
          <PageButton primary>
            <Check size={13} /> {member ? "Save role changes" : "Send invitation"}
          </PageButton>
        </div>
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

  const persist = (m: Omit<StaffMember, "id"> & { id?: string }, message: string) =>
    save.mutate(m, {
      onSuccess: () => {
        setEditing(null);
        show(message);
      },
      onError: (e) => show(e.message),
    });

  return (
    <>
      <Heading
        group="Staff and settings"
        title="Staff & permissions"
        subtitle="Manage team members and role-based access across console modules."
        actions={
          <PageButton primary onClick={() => setEditing("new")}>
            <Plus size={13} /> Invite staff
          </PageButton>
        }
      />
      <ListCard query={query} onQuery={setQuery} count={staffRows.length} loading={isLoading}>
        <table>
          <thead>
            <tr>
              <th>Teammate</th>
              <th>Roles</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {staffRows.map((m) => (
              <tr key={m.id}>
                <td>
                  <IconCell
                    icon={<ShieldCheck size={14} />}
                    title={m.name}
                    sub={m.email}
                  />
                </td>
                <td>
                  <div className="za-inline">
                    {m.roles.map((r) => (
                      <span className="za-pill neutral" key={r}>
                        {r}
                      </span>
                    ))}
                  </div>
                </td>
                <td>
                  <Status>{m.active ? "Active" : "Inactive"}</Status>
                </td>
                <td>
                  <div className="za-inline">
                    <button className="za-mini" onClick={() => setEditing(m)}>
                      Edit roles
                    </button>
                    <button
                      className="za-mini"
                      onClick={() => show(`Password setup link sent to ${m.email}.`)}
                    >
                      <KeyRound size={11} /> Setup link
                    </button>
                    <button
                      className="za-mini"
                      onClick={() =>
                        persist(
                          { ...m, active: !m.active },
                          `${m.name} ${m.active ? "deactivated" : "reactivated"}.`
                        )
                      }
                    >
                      {m.active ? "Deactivate" : "Activate"}
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </ListCard>

      {editing && (
        <StaffForm
          member={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onSave={(m) =>
            persist(
              m,
              m.id ? "Staff roles updated and recorded in audit log." : "Staff invitation sent."
            )
          }
        />
      )}
      {toast}
    </>
  );
}

/* ───────────── Staff Activity Audit Ledger ───────────── */

export function StaffActivity() {
  const { data: entries = [], isLoading } = useAudit();
  const [query, setQuery] = useState("");
  const [actionFilter, setActionFilter] = useState("All actions");
  const [selected, setSelected] = useState<AuditEntry | null>(null);
  const actions = ["All actions", ...new Set(entries.map((e) => e.action))];
  const entryRows = entries.filter(
    (e) => (actionFilter === "All actions" || e.action === actionFilter) && matches(query, e.actor, e.action, e.detail)
  );

  return (
    <div className="za-activity">
      <Heading
        group="Staff and settings"
        title="Staff activity"
        subtitle="Immutable chronological ledger of catalogue, order, pricing, and staff access mutations."
      />
      <div className="za-notice">
        <Info size={14} />
        <span>
          <b>Audit ledger active.</b> Select any row to inspect the change summary and before/after state.
        </span>
      </div>

      <ListCard
        query={query}
        onQuery={setQuery}
        count={entryRows.length}
        loading={isLoading}
        filters={
          <select
            className="za-filter-input"
            style={{ flex: "0 0 auto", minWidth: 165, minHeight: 34, padding: "0 10px" }}
            aria-label="Filter by action"
            value={actionFilter}
            onChange={(e) => setActionFilter(e.target.value)}
          >
            {actions.map((a) => (
              <option key={a}>{a}</option>
            ))}
          </select>
        }
      >
        <table className="za-activity-table">
          <thead>
            <tr>
              <th>Timestamp</th>
              <th>Actor</th>
              <th>Action</th>
              <th>Summary</th>
            </tr>
          </thead>
          <tbody>
            {entryRows.map((e) => (
              <tr key={e.id} className="za-clickable-row" onClick={() => setSelected(e)}>
                <td>
                  <div className="za-activity-time">
                    <Clock size={12} />
                    <span>{e.at}</span>
                  </div>
                </td>
                <td>
                  <strong>{e.actor}</strong>
                </td>
                <td>
                  <span className="za-pill neutral">{e.action}</span>
                </td>
                <td>
                  <div className="za-cell-main">{e.detail}</div>
                  <span className="za-activity-sub">Click row for diff</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </ListCard>

      {selected && (
        <Modal
          title={`Audit · ${selected.action}`}
          onClose={() => setSelected(null)}
          className="za-activity-detail"
        >
          <div className="za-detail-list">
            <div className="za-detail-item">
              <span>Performed by</span>
              <b>{selected.actor}</b>
            </div>
            <div className="za-detail-item">
              <span>Timestamp</span>
              <b>{selected.at}</b>
            </div>
            <div className="za-detail-item full">
              <span>Operation</span>
              <b>{selected.action}</b>
            </div>
          </div>

          <div className="za-activity-diff">
            <section>
              <span>Before state</span>
              <pre>{`Previous state before “${selected.action}”`}</pre>
            </section>
            <section>
              <span>After state</span>
              <pre>{selected.detail}</pre>
            </section>
          </div>

          <div className="za-modal-actions">
            <PageButton type="button" onClick={() => setSelected(null)}>
              Close
            </PageButton>
          </div>
        </Modal>
      )}
    </div>
  );
}

/* ───────────── Policy Pages ───────────── */

export function PolicyPages() {
  const { data: policies, isLoading } = usePolicies();
  const save = useSavePolicy();
  const { toast, show } = useToast();
  const [active, setActive] = useState("DGCA");
  const [draft, setDraft] = useState<{ key: string; title: string; summary: string; details: string } | null>(null);

  if (isLoading || !policies) return <LoadingBlock />;

  const key = policies[active] ? active : Object.keys(policies)[0];
  const policy = policies[key];
  const current =
    draft && draft.key === key
      ? draft
      : { key, title: policy.title, summary: policy.summary, details: policy.details.join("\n") };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const details = current.details
      .split("\n")
      .map((l) => l.trim())
      .filter(Boolean);
    if (!current.title.trim() || !current.summary.trim() || !details.length) {
      return show("A policy needs a title, summary, and at least one policy clause.");
    }
    save.mutate(
      { key, policy: { title: current.title.trim(), summary: current.summary.trim(), details } },
      {
        onSuccess: () => {
          setDraft(null);
          show("Policy page published to the storefront.");
        },
      }
    );
  };

  return (
    <>
      <Heading
        group="Staff and settings"
        title="Policy pages"
        subtitle="Manage customer-facing compliance, warranty, privacy, and terms displayed in web & mobile footers."
        actions={<span className="za-pill good">Published on storefront</span>}
      />

      <section className="za-card">
        <Tabs
          tabs={Object.keys(policies)}
          value={key}
          onChange={(k) => {
            setActive(k);
            setDraft(null);
          }}
        />
        <form className="za-card-body za-form-grid" onSubmit={submit}>
          <div className="za-field full">
            <label>
              Policy document heading
              <input
                value={current.title}
                onChange={(e) => setDraft({ ...current, title: e.target.value })}
              />
            </label>
          </div>
          <div className="za-field full">
            <label>
              Executive summary
              <textarea
                value={current.summary}
                onChange={(e) => setDraft({ ...current, summary: e.target.value })}
              />
            </label>
          </div>
          <div className="za-field full">
            <label>
              Clauses · one per line
              <textarea
                style={{ minHeight: 155 }}
                value={current.details}
                onChange={(e) => setDraft({ ...current, details: e.target.value })}
              />
            </label>
          </div>
          <div className="za-field full" style={{ display: "flex", justifyContent: "flex-end" }}>
            <PageButton primary>
              <Check size={13} /> Save &amp; publish policy
            </PageButton>
          </div>
        </form>
      </section>
      {toast}
    </>
  );
}
