import { useState } from "react";
import { View } from "react-native";
import { useCoupons, useSaveCoupon } from "@aeroparthub/data";
import { colors } from "@aeroparthub/design-tokens";
import { useUiStore } from "@aeroparthub/store";
import type { Coupon, DiscountKind } from "@aeroparthub/types";
import { formatMoney } from "@aeroparthub/utils";
import { AdminCard, AdminHeading, AdminInput, AdminScroll, AdminSearch, Chips, Field, ListRow, MiniButton } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Button, Empty, Pill } from "@/components/ui";

const off = (k: DiscountKind, v: number) => (k === "percent" ? `${v}% off` : `${formatMoney(v)} off`);

export default function AdminCoupons() {
  const showToast = useUiStore((s) => s.showToast);
  const { data: coupons = [], isLoading } = useCoupons();
  const save = useSaveCoupon();
  const [form, setForm] = useState<{ id?: string; code: string; kind: DiscountKind; value: string; minOrder: string; limit: string; expires: string; active: boolean } | null>(null);
  const [query, setQuery] = useState("");
  const q = query.trim().toLowerCase();
  const rows = q ? coupons.filter((c) => c.code.toLowerCase().includes(q)) : coupons;

  const open = (c?: Coupon) => setForm(c ? { id: c.id, code: c.code, kind: c.kind, value: String(c.value), minOrder: String(c.minOrder), limit: String(c.usageLimit), expires: c.expires, active: c.active } : { code: "", kind: "percent", value: "10", minOrder: "2000", limit: "500", expires: "", active: true });
  const persist = (c: Omit<Coupon, "id" | "used"> & { id?: string }, message: string) => save.mutate(c, { onSuccess: () => { setForm(null); showToast(message); }, onError: (e) => showToast(e.message) });
  const submit = () => {
    if (!form) return;
    if (!form.code.trim() || !(Number(form.value) > 0) || !/^\d{4}-\d{2}-\d{2}$/.test(form.expires) || (form.kind === "percent" && Number(form.value) > 100)) return showToast("Enter a code, a valid discount and an expiry date (YYYY-MM-DD).");
    persist({ id: form.id, code: form.code, kind: form.kind, value: Number(form.value), minOrder: Number(form.minOrder) || 0, usageLimit: Number(form.limit) || 0, expires: form.expires, active: form.active }, form.id ? "Coupon updated." : "Coupon created.");
  };
  const set = (patch: Partial<NonNullable<typeof form>>) => setForm((f) => (f ? { ...f, ...patch } : f));

  return (
    <AdminScroll>
      <AdminHeading title="Coupons" subtitle="Discount codes customers can apply in the cart." action={<Button label="Create coupon" icon="plus" onPress={() => open()} />} />
      {form && (
        <AdminCard title={form.id ? "Edit coupon" : "Create coupon code"}>
          <Field label="Coupon code"><AdminInput value={form.code} onChangeText={(v) => set({ code: v.toUpperCase() })} editable={!form.id} autoCapitalize="characters" placeholder="BUILD10" /></Field>
          <Field label="Discount"><Chips options={[{ value: "percent", label: "Percentage off" }, { value: "flat", label: "Flat amount" }]} value={form.kind} onChange={(v) => set({ kind: v as DiscountKind })} /></Field>
          <View style={{ flexDirection: "row", gap: 10 }}>
            <View style={{ flex: 1 }}><Field label="Value"><AdminInput value={form.value} onChangeText={(v) => set({ value: v })} keyboardType="number-pad" /></Field></View>
            <View style={{ flex: 1 }}><Field label="Min. order (₹)"><AdminInput value={form.minOrder} onChangeText={(v) => set({ minOrder: v })} keyboardType="number-pad" /></Field></View>
          </View>
          <View style={{ flexDirection: "row", gap: 10 }}>
            <View style={{ flex: 1 }}><Field label="Usage limit"><AdminInput value={form.limit} onChangeText={(v) => set({ limit: v })} keyboardType="number-pad" /></Field></View>
            <View style={{ flex: 1 }}><Field label="Expires (YYYY-MM-DD)"><AdminInput value={form.expires} onChangeText={(v) => set({ expires: v })} placeholder="2026-12-31" autoCapitalize="none" /></Field></View>
          </View>
          <View style={{ flexDirection: "row", gap: 10 }}><Button label={form.id ? "Save coupon" : "Create coupon"} icon="check" onPress={submit} style={{ flex: 1 }} /><Button label="Cancel" variant="ghost" onPress={() => setForm(null)} /></View>
        </AdminCard>
      )}
      <AdminSearch value={query} onChangeText={setQuery} placeholder="Search coupon code…" />
      <AdminCard title="All coupons" subtitle={`${rows.length} codes`} flush>
        {isLoading ? <View style={{ padding: 14 }}><Empty icon="loader" title="Loading coupons…" /></View> : rows.map((c, i) => (
          <ListRow key={c.id} last={i === rows.length - 1}>
            <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}><Text style={{ fontWeight: "700", color: colors.ink }}>{c.code}</Text><Pill>{c.active ? "Active" : "Inactive"}</Pill></View>
            <Text style={{ fontSize: 12, color: colors.ink }}>{off(c.kind, c.value)} · min {formatMoney(c.minOrder)}</Text>
            <Text style={{ fontSize: 11, color: colors.muted }}>Used {c.used} / {c.usageLimit} · expires {c.expires}</Text>
            <View style={{ flexDirection: "row", gap: 8 }}><MiniButton label="Edit" onPress={() => open(c)} /><MiniButton label={c.active ? "Deactivate" : "Activate"} onPress={() => persist({ ...c, active: !c.active }, `${c.code} ${c.active ? "deactivated" : "activated"}.`)} /></View>
          </ListRow>
        ))}
      </AdminCard>
    </AdminScroll>
  );
}
