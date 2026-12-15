import { useState } from "react";
import { View } from "react-native";
import { useSaveStaff, useStaff } from "@aeroparthub/data";
import { colors } from "@aeroparthub/design-tokens";
import { useUiStore } from "@aeroparthub/store";
import { ADMIN_ROLES, type AdminRole, type StaffMember } from "@aeroparthub/types";
import { AdminCard, AdminHeading, AdminInput, AdminScroll, AdminSearch, Chips, Field, ListRow, MiniButton } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Button, Empty, Pill } from "@/components/ui";

type Form = { id?: string; name: string; email: string; roles: AdminRole[]; active: boolean };

export default function AdminStaff() {
  const showToast = useUiStore((s) => s.showToast);
  const { data: staff = [], isLoading } = useStaff();
  const save = useSaveStaff();
  const [form, setForm] = useState<Form | null>(null);
  const [query, setQuery] = useState("");
  const q = query.trim().toLowerCase();
  const rows = q ? staff.filter((m) => [m.name, m.email, m.roles.join(" ")].some((v) => v.toLowerCase().includes(q))) : staff;

  const open = (m?: StaffMember) => setForm(m ? { id: m.id, name: m.name, email: m.email, roles: m.roles, active: m.active } : { name: "", email: "", roles: [], active: true });
  const persist = (m: Omit<StaffMember, "id"> & { id?: string }, message: string) => save.mutate(m, { onSuccess: () => { setForm(null); showToast(message); }, onError: (e) => showToast(e.message) });
  const submit = () => {
    if (!form) return;
    if (!form.name.trim() || !/^[^\s@]+@aeroparthub\.co$/i.test(form.email.trim()) || !form.roles.length) return showToast("Add a name, a @aeroparthub.co email and at least one role.");
    persist({ id: form.id, name: form.name.trim(), email: form.email.trim(), roles: form.roles, active: form.active }, form.id ? "Staff roles updated and added to the audit log." : "Invitation sent.");
  };
  const toggleRole = (r: AdminRole) => setForm((f) => (f ? { ...f, roles: f.roles.includes(r) ? f.roles.filter((x) => x !== r) : [...f.roles, r] } : f));

  return (
    <AdminScroll>
      <AdminHeading title="Staff" subtitle="Teammates and the roles that decide which admin pages they see." action={<Button label="Invite teammate" icon="plus" onPress={() => open()} />} />
      {form && (
        <AdminCard title={form.id ? "Edit staff roles" : "Invite a teammate"}>
          <Field label="Full name"><AdminInput value={form.name} onChangeText={(v) => setForm({ ...form, name: v })} placeholder="Teammate name" /></Field>
          <Field label="AeroPartHub company email"><AdminInput value={form.email} onChangeText={(v) => setForm({ ...form, email: v })} editable={!form.id} autoCapitalize="none" keyboardType="email-address" placeholder="name@aeroparthub.co" /></Field>
          <Field label="Assign one or more roles"><Chips multi options={ADMIN_ROLES.map((r) => ({ value: r, label: r }))} value={form.roles} onChange={toggleRole} /></Field>
          <View style={{ flexDirection: "row", gap: 10 }}><Button label={form.id ? "Save role changes" : "Send invitation"} icon="check" onPress={submit} style={{ flex: 1 }} /><Button label="Cancel" variant="ghost" onPress={() => setForm(null)} /></View>
        </AdminCard>
      )}
      <AdminSearch value={query} onChangeText={setQuery} placeholder="Search teammate name, email, role…" />
      <AdminCard title="Team" subtitle={`${rows.length} teammates`} flush>
        {isLoading ? <View style={{ padding: 14 }}><Empty icon="loader" title="Loading staff…" /></View> : rows.map((m, i) => (
          <ListRow key={m.id} last={i === rows.length - 1}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
              <View style={{ width: 40, height: 40, borderRadius: 20, backgroundColor: colors.violet, alignItems: "center", justifyContent: "center" }}><Text style={{ color: "#fff", fontWeight: "700", fontSize: 12 }}>{m.name.split(" ").map((p) => p[0]).join("").slice(0, 2)}</Text></View>
              <View style={{ flex: 1 }}><Text style={{ fontWeight: "700", color: colors.ink }}>{m.name}</Text><Text style={{ fontSize: 11, color: colors.muted }}>{m.email}</Text></View>
              <Pill>{m.active ? "Active" : "Inactive"}</Pill>
            </View>
            <Text style={{ fontSize: 12, color: colors.ink }}>{m.roles.join(", ")}</Text>
            <View style={{ flexDirection: "row", gap: 8, flexWrap: "wrap" }}>
              <MiniButton label="Edit roles" onPress={() => open(m)} />
              <MiniButton label="Setup link" onPress={() => showToast(`Password setup link sent to ${m.email}.`)} />
              <MiniButton label={m.active ? "Deactivate" : "Activate"} onPress={() => persist({ ...m, active: !m.active }, `${m.name} ${m.active ? "deactivated" : "reactivated"}.`)} />
            </View>
          </ListRow>
        ))}
      </AdminCard>
    </AdminScroll>
  );
}
