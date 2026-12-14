import { useState } from "react";
import { View } from "react-native";
import { useIncomingStock, useProducts, useRecordIncomingStock } from "@aeroparthub/data";
import { colors } from "@aeroparthub/design-tokens";
import { useUiStore } from "@aeroparthub/store";
import { AdminCard, AdminHeading, AdminInput, AdminScroll, Chips, Field, ListRow } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Button, Empty } from "@/components/ui";

export default function IncomingStock() {
  const showToast = useUiStore((s) => s.showToast);
  const { data: products = [] } = useProducts();
  const { data: history = [], isLoading } = useIncomingStock();
  const record = useRecordIncomingStock();
  const [productId, setProductId] = useState<number>(0);
  const [quantity, setQuantity] = useState("10");
  const [supplier, setSupplier] = useState("");
  const [query, setQuery] = useState("");
  const choices = products.filter((p) => p.name.toLowerCase().includes(query.toLowerCase().trim())).slice(0, 6);
  const selected = products.find((p) => p.id === productId);

  const submit = () => {
    if (!selected || !(Number(quantity) > 0) || !supplier.trim()) return showToast("Choose a product, a quantity above zero and a supplier.");
    record.mutate({ productId: selected.id, quantity: Number(quantity), supplier: supplier.trim() }, { onSuccess: (r) => { showToast(`${r.quantity} units added to ${r.productName}.`); setSupplier(""); } });
  };

  return (
    <AdminScroll>
      <AdminHeading title="Incoming stock" subtitle="Record deliveries from suppliers. Stock levels update immediately." />
      <AdminCard title="Record a delivery">
        <Field label="Find product"><AdminInput value={query} onChangeText={setQuery} placeholder="Search products" /></Field>
        <Chips options={choices.map((p) => ({ value: p.id, label: p.sku }))} value={productId} onChange={setProductId} />
        <Text style={{ fontSize: 12, color: colors.muted }}>{selected ? `${selected.name} · ${selected.stock} on hand` : "Select a product above"}</Text>
        <View style={{ flexDirection: "row", gap: 10 }}>
          <View style={{ flex: 1 }}><Field label="Quantity"><AdminInput value={quantity} onChangeText={setQuantity} keyboardType="number-pad" /></Field></View>
          <View style={{ flex: 2 }}><Field label="Supplier"><AdminInput value={supplier} onChangeText={setSupplier} placeholder="Supplier name" /></Field></View>
        </View>
        <Button label="Record incoming stock" icon="check" onPress={submit} disabled={record.isPending} />
      </AdminCard>
      <AdminCard title="Receipts" subtitle={`${history.length} recorded`} flush>
        {isLoading ? <View style={{ padding: 14 }}><Empty icon="loader" title="Loading…" /></View> : history.map((h, i) => (
          <ListRow key={h.id} last={i === history.length - 1}><Text style={{ fontWeight: "700", color: colors.ink, fontSize: 13 }}>{h.productName}</Text><Text style={{ fontSize: 12, color: colors.muted }}>+{h.quantity} units · {h.supplier} · {h.at}</Text></ListRow>
        ))}
      </AdminCard>
    </AdminScroll>
  );
}
