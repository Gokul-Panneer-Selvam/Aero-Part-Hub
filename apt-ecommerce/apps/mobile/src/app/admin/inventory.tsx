import { useState } from "react";
import { Modal, Pressable, StyleSheet, View } from "react-native";
import { Feather } from "@expo/vector-icons";
import { useProducts, useUpdateStock } from "@aeroparthub/data";
import { colors, radii, spacing } from "@aeroparthub/design-tokens";
import { useUiStore } from "@aeroparthub/store";
import type { Product } from "@aeroparthub/types";
import { stockState } from "@aeroparthub/utils";
import { AdminCard, AdminHeading, AdminScroll, AdminSearch, Field, ListRow, MiniStat } from "@/components/admin-chrome";
import { Text, TextInput } from "@/components/text";
import { Button, Empty, Pill } from "@/components/ui";

export default function AdminInventory() {
  const showToast = useUiStore((s) => s.showToast);
  const { data: products = [], isLoading } = useProducts();
  const update = useUpdateStock();
  const [editing, setEditing] = useState<Product | null>(null);
  const [stock, setStock] = useState("");
  const [threshold, setThreshold] = useState("");
  const [query, setQuery] = useState("");

  const q = query.trim().toLowerCase();
  const visible = q ? products.filter((p) => p.name.toLowerCase().includes(q) || p.sku.toLowerCase().includes(q)) : products;
  const states = products.map((p) => stockState(p.stock, p.threshold));
  const count = (s: string) => states.filter((x) => x === s).length;
  const lowest = products.filter((p) => stockState(p.stock, p.threshold) !== "Available").sort((a, b) => a.stock - b.stock)[0];
  const adjust = (p: Product, next: number, message: string) => update.mutate({ productId: p.id, stock: Math.max(0, next) }, { onSuccess: () => showToast(message) });
  const open = (p: Product) => { setEditing(p); setStock(String(p.stock)); setThreshold(String(p.threshold)); };
  const save = () => {
    if (!editing) return;
    update.mutate({ productId: editing.id, stock: Number(stock) || 0, threshold: Math.max(1, Number(threshold) || 1) }, { onSuccess: () => { setEditing(null); showToast("Stock level updated."); } });
  };

  return (
    <AdminScroll>
      <AdminHeading title="Inventory & alerts" subtitle="Keep stock healthy and tell customers when gear is back." />
      <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 12 }}>
        <MiniStat label="Available" value={`${count("Available")} SKUs`} /><MiniStat label="Low stock" value={`${count("Low stock")} SKUs`} />
        <MiniStat label="Out of stock" value={`${count("Out of stock")} SKUs`} /><MiniStat label="Total units" value={String(products.reduce((s, p) => s + p.stock, 0))} />
      </View>
      <AdminSearch value={query} onChangeText={setQuery} placeholder="Search SKU or product name…" />
      {lowest && (
        <View style={styles.notice}><Feather name="bell" size={15} color={colors.violet} /><Text style={{ flex: 1, fontSize: 12, color: colors.plum, lineHeight: 18 }}>Low-stock alert: <Text style={{ fontWeight: "700" }}>{lowest.name}</Text> has {lowest.stock} in stock, threshold {lowest.threshold}.</Text></View>
      )}
      <AdminCard title="Stock levels" subtitle={`${visible.length} SKUs · adjust counts or thresholds`} flush>
        {isLoading ? <View style={{ padding: 14 }}><Empty icon="loader" title="Loading stock…" /></View> : visible.map((p, i) => (
          <ListRow key={p.id} last={i === visible.length - 1}>
            <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}>
              <View style={{ flex: 1 }}><Text style={{ fontWeight: "700", color: colors.ink, fontSize: 13 }} numberOfLines={2}>{p.name}</Text><Text style={{ fontSize: 11, color: colors.muted }}>{p.sku} · threshold {p.threshold}</Text></View>
              <Pill>{stockState(p.stock, p.threshold)}</Pill>
            </View>
            <Text style={{ fontSize: 13, color: colors.muted }}><Text style={{ fontSize: 18, fontWeight: "700", color: colors.ink }}>{p.stock}</Text> units on hand</Text>
            <View style={{ flexDirection: "row", gap: 8, flexWrap: "wrap" }}>
              <Pressable style={styles.mini} onPress={() => adjust(p, p.stock + 10, `+10 units added to ${p.sku}.`)} accessibilityRole="button" accessibilityLabel={`Add 10 units to ${p.sku}`}><Feather name="plus" size={12} color={colors.ink} /><Text style={styles.miniText}>+10</Text></Pressable>
              <Pressable style={styles.mini} onPress={() => adjust(p, p.stock + 1, `${p.sku} increased by 1.`)} accessibilityRole="button"><Text style={styles.miniText}>+1</Text></Pressable>
              <Pressable style={styles.mini} onPress={() => adjust(p, p.stock - 1, `${p.sku} reduced by 1.`)} accessibilityRole="button"><Text style={styles.miniText}>−1</Text></Pressable>
              <Pressable style={styles.mini} onPress={() => open(p)} accessibilityRole="button"><Text style={styles.miniText}>Edit threshold</Text></Pressable>
            </View>
          </ListRow>
        ))}
      </AdminCard>

      <Modal visible={!!editing} transparent animationType="slide" onRequestClose={() => setEditing(null)}>
        <Pressable style={styles.backdrop} onPress={() => setEditing(null)} accessibilityLabel="Close"><Pressable style={styles.sheet}>
          <Text style={{ fontSize: 18, fontWeight: "700", color: colors.ink }}>Update stock threshold</Text>
          <Field label="Product"><TextInput style={[styles.input, { backgroundColor: colors.surfaceTint }]} value={editing?.name ?? ""} editable={false} /></Field>
          <View style={{ flexDirection: "row", gap: 10 }}>
            <View style={{ flex: 1 }}><Field label="Current available"><TextInput style={styles.input} keyboardType="number-pad" value={stock} onChangeText={setStock} /></Field></View>
            <View style={{ flex: 1 }}><Field label="Low-stock threshold"><TextInput style={styles.input} keyboardType="number-pad" value={threshold} onChangeText={setThreshold} /></Field></View>
          </View>
          <Button label="Save stock level" icon="check" onPress={save} disabled={update.isPending} />
        </Pressable></Pressable>
      </Modal>
    </AdminScroll>
  );
}

const styles = StyleSheet.create({
  notice: { flexDirection: "row", gap: 10, alignItems: "center", backgroundColor: colors.violetBg, borderRadius: radii.md, padding: 12 },
  mini: { flexDirection: "row", alignItems: "center", gap: 4, paddingVertical: 7, paddingHorizontal: 12, borderRadius: radii.md, borderWidth: 1, borderColor: colors.border, backgroundColor: "#fff" },
  miniText: { fontSize: 12, fontWeight: "600", color: colors.ink },
  backdrop: { flex: 1, backgroundColor: "#0c072166", justifyContent: "flex-end" },
  sheet: { backgroundColor: "#fff", borderTopLeftRadius: 22, borderTopRightRadius: 22, padding: 18, paddingBottom: 28, gap: spacing.md },
  input: { borderWidth: 1, borderColor: colors.border, borderRadius: radii.md, paddingHorizontal: 12, height: 44, fontSize: 14, color: colors.ink, backgroundColor: "#fff" },
});
