import { useState } from "react";
import { View } from "react-native";
import { useDeals, useProducts, useSaveDeal } from "@aeroparthub/data";
import { colors } from "@aeroparthub/design-tokens";
import { useUiStore } from "@aeroparthub/store";
import type { Deal, DiscountKind } from "@aeroparthub/types";
import { formatMoney } from "@aeroparthub/utils";
import { AdminCard, AdminHeading, AdminInput, AdminScroll, AdminSearch, Chips, Field, ListRow, MiniButton } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Button, Empty, Pill } from "@/components/ui";

const off = (k: DiscountKind, v: number) => (k === "percent" ? `${v}% off` : `${formatMoney(v)} off`);
type Form = { id?: string; name: string; productId: number; kind: DiscountKind; value: string; starts: string; ends: string; active: boolean };

export default function AdminDeals() {
  const showToast = useUiStore((s) => s.showToast);
  const { data: deals = [], isLoading } = useDeals();
  const { data: products = [] } = useProducts();
  const save = useSaveDeal();
  const [form, setForm] = useState<Form | null>(null);
  const [query, setQuery] = useState("");
  const [listQuery, setListQuery] = useState("");

  const open = (d?: Deal) => { setQuery(""); setForm(d ? { id: d.id, name: d.name, productId: d.productId, kind: d.kind, value: String(d.value), starts: d.starts, ends: d.ends, active: d.active } : { name: "", productId: 0, kind: "percent", value: "15", starts: "", ends: "", active: true }); };
  const persist = (d: Omit<Deal, "id"> & { id?: string }, message: string) => save.mutate(d, { onSuccess: () => { setForm(null); showToast(message); } });
  const set = (patch: Partial<Form>) => setForm((f) => (f ? { ...f, ...patch } : f));
  const submit = () => {
    if (!form) return;
    const date = /^\d{4}-\d{2}-\d{2}$/;
    if (!form.name.trim() || !form.productId || !(Number(form.value) > 0) || !date.test(form.starts) || !date.test(form.ends) || form.ends < form.starts) return showToast("Enter a name, product, discount and a valid date range (YYYY-MM-DD).");
    persist({ id: form.id, name: form.name.trim(), productId: form.productId, kind: form.kind, value: Number(form.value), starts: form.starts, ends: form.ends, active: form.active }, form.id ? "Deal updated." : "Deal created.");
  };
  const choices = products.filter((p) => p.name.toLowerCase().includes(query.toLowerCase().trim()) || p.sku.toLowerCase().includes(query.toLowerCase().trim())).slice(0, 6);
  const lq = listQuery.trim().toLowerCase();
  const visible = lq ? deals.filter((d) => d.name.toLowerCase().includes(lq) || (products.find((p) => p.id === d.productId)?.name.toLowerCase().includes(lq) ?? false)) : deals;

  return (
    <AdminScroll>
      <AdminHeading title="Deals" subtitle="Time-boxed offers on featured products." action={<Button label="New deal" icon="plus" onPress={() => open()} />} />
      {form && (
        <AdminCard title={form.id ? "Edit deal" : "New deal"}>
          <Field label="Promotion name"><AdminInput value={form.name} onChangeText={(v) => set({ name: v })} placeholder="Today’s Deal" /></Field>
          <Field label="Featured product"><AdminInput value={query} onChangeText={setQuery} placeholder="Search products by name or SKU" /></Field>
          <Chips options={choices.map((p) => ({ value: p.id, label: p.sku }))} value={form.productId} onChange={(v) => set({ productId: v })} />
          <Text style={{ fontSize: 12, color: colors.muted }}>{products.find((p) => p.id === form.productId)?.name ?? "Select a product above"}</Text>
          <Field label="Discount type"><Chips options={[{ value: "percent", label: "Percentage" }, { value: "flat", label: "Flat amount" }]} value={form.kind} onChange={(v) => set({ kind: v as DiscountKind })} /></Field>
          <Field label="Discount value"><AdminInput value={form.value} onChangeText={(v) => set({ value: v })} keyboardType="number-pad" /></Field>
          <View style={{ flexDirection: "row", gap: 10 }}>
            <View style={{ flex: 1 }}><Field label="Starts"><AdminInput value={form.starts} onChangeText={(v) => set({ starts: v })} placeholder="2026-11-01" autoCapitalize="none" /></Field></View>
            <View style={{ flex: 1 }}><Field label="Ends"><AdminInput value={form.ends} onChangeText={(v) => set({ ends: v })} placeholder="2026-11-30" autoCapitalize="none" /></Field></View>
          </View>
          <View style={{ flexDirection: "row", gap: 10 }}><Button label={form.id ? "Save deal" : "Create deal"} icon="check" onPress={submit} style={{ flex: 1 }} /><Button label="Cancel" variant="ghost" onPress={() => setForm(null)} /></View>
        </AdminCard>
      )}
      <AdminSearch value={listQuery} onChangeText={setListQuery} placeholder="Search deals or product name…" />
      <AdminCard title="All deals" subtitle={`${visible.length} promotions`} flush>
        {isLoading ? <View style={{ padding: 14 }}><Empty icon="loader" title="Loading deals…" /></View> : visible.map((d, i) => (
          <ListRow key={d.id} last={i === visible.length - 1}>
            <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 8 }}><Text style={{ fontWeight: "700", color: colors.ink, flex: 1 }}>{d.name}</Text><Pill>{d.active ? "Active" : "Inactive"}</Pill></View>
            <Text style={{ fontSize: 12, color: colors.ink }}>{products.find((p) => p.id === d.productId)?.name ?? `#${d.productId}`}</Text>
            <Text style={{ fontSize: 11, color: colors.muted }}>{off(d.kind, d.value)} · {d.starts} → {d.ends}</Text>
            <View style={{ flexDirection: "row", gap: 8 }}><MiniButton label="Edit" onPress={() => open(d)} /><MiniButton label={d.active ? "Pause" : "Activate"} onPress={() => persist({ ...d, active: !d.active }, `${d.name} ${d.active ? "paused" : "activated"}.`)} /></View>
          </ListRow>
        ))}
      </AdminCard>
    </AdminScroll>
  );
}
