import { useState } from "react";
import { Pressable, StyleSheet, View } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { useProducts, useSaveProduct } from "@aeroparthub/data";
import { LEGACY_CATEGORY_ORDER } from "@aeroparthub/mock-data";
import { colors, radii } from "@aeroparthub/design-tokens";
import { useUiStore } from "@aeroparthub/store";
import type { Product, ProductType } from "@aeroparthub/types";
import { formatMoneyWithPaise } from "@aeroparthub/utils";
import { AdminCard, AdminHeading, AdminScroll, Field } from "@/components/admin-chrome";
import { Text, TextInput } from "@/components/text";
import { Button, Empty } from "@/components/ui";

const CATEGORIES = LEGACY_CATEGORY_ORDER.filter((c) => c !== "Life's Deals");
const TYPE_BY_CATEGORY: Record<string, ProductType> = { Drones: "drone", Batteries: "battery", Motors: "motor", Chargers: "charger", "Power Modules": "module", "Technical Toys": "toy" };

export default function AdminProductScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { data: products = [], isLoading } = useProducts();
  const product = id === "new" ? null : products.find((p) => p.id === Number(id)) ?? null;

  if (isLoading) return <AdminScroll><Empty icon="loader" title="Loading…" /></AdminScroll>;
  if (id !== "new" && !product) return <AdminScroll><Empty icon="alert-circle" title="Product not found" /></AdminScroll>;
  return <AdminScroll><ProductForm key={product?.id ?? "new"} product={product} /></AdminScroll>;
}

function ProductForm({ product }: { product: Product | null }) {
  const router = useRouter();
  const showToast = useUiStore((s) => s.showToast);
  const save = useSaveProduct();
  const gst0 = product?.gstRate ?? 18;
  const [name, setName] = useState(product?.name ?? "");
  const [sku, setSku] = useState(product?.sku ?? "");
  const [category, setCategory] = useState(product?.category ?? CATEGORIES[0]);
  const [base, setBase] = useState(product ? String(product.basePrice ?? Math.round((product.price / (1 + gst0 / 100)) * 100) / 100) : "");
  const [gst, setGst] = useState(String(gst0));
  const [stock, setStock] = useState(String(product?.stock ?? 15));
  const [description, setDescription] = useState(product?.description ?? "");
  const [specs, setSpecs] = useState(product?.specs.map(([l, v]) => `${l}: ${v}`).join("\n") ?? "");
  const [error, setError] = useState("");

  const submit = () => {
    const basePrice = Number(base);
    const gstRate = Number(gst);
    const parsed = specs.split("\n").map((l) => l.trim()).filter(Boolean).map((line): [string, string] => {
      const i = line.indexOf(":");
      return i > 0 ? [line.slice(0, i).trim(), line.slice(i + 1).trim()] : ["Specification", line];
    });
    if (!name.trim() || !sku.trim() || !(basePrice > 0) || !Number.isFinite(gstRate) || gstRate < 0 || gstRate > 100 || !description.trim() || !parsed.length) {
      return setError("Complete the name, SKU, description, specifications, base price and a valid GST rate.");
    }
    const price = Math.round((basePrice * (1 + gstRate / 100) + Number.EPSILON) * 100) / 100;
    save.mutate(
      { rating: 0, reviews: 0, threshold: 5, brand: "AeroPartHub Select", ...(product ?? {}), id: product?.id ?? 0, name: name.trim(), sku: sku.trim().toUpperCase(), category, basePrice, gstRate, price, description: description.trim(), stock: Number(stock) || 0, specs: parsed, type: TYPE_BY_CATEGORY[category] ?? product?.type ?? "module" },
      { onSuccess: () => { showToast(product ? "Product updated in the catalogue." : "Product added to the catalogue."); router.replace("/admin/products" as never); } },
    );
  };

  return (
    <>
      <AdminHeading title={product ? "Edit product" : "Add a product"} subtitle="Changes appear in the storefront." />
      <Button label="Back to products" icon="chevron-left" variant="ghost" onPress={() => router.replace("/admin/products" as never)} style={{ alignSelf: "flex-start" }} />
      <AdminCard title="Product details">
        <Field label="Product name"><TextInput style={styles.input} value={name} onChangeText={setName} placeholder="Product name" /></Field>
        <Field label="SKU"><TextInput style={styles.input} value={sku} onChangeText={setSku} autoCapitalize="characters" placeholder="SKU-001" /></Field>
        <Field label="Category">
          <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>
            {CATEGORIES.map((c) => <Pressable key={c} onPress={() => setCategory(c)} style={[styles.chip, category === c && styles.chipActive]} accessibilityRole="radio" accessibilityState={{ selected: category === c }}><Text style={{ fontSize: 12, fontWeight: "600", color: category === c ? "#fff" : colors.ink }}>{c}</Text></Pressable>)}
          </View>
        </Field>
        <Field label="Base price before GST · INR"><TextInput style={styles.input} value={base} onChangeText={setBase} keyboardType="decimal-pad" /></Field>
        <Field label="GST rate · %"><TextInput style={styles.input} value={gst} onChangeText={setGst} keyboardType="decimal-pad" /></Field>
        <Field label="Available stock"><TextInput style={styles.input} value={stock} onChangeText={setStock} keyboardType="number-pad" /></Field>
        <Field label="Product description"><TextInput style={[styles.input, styles.multi]} value={description} onChangeText={setDescription} multiline placeholder="Shown on the customer product page." /></Field>
        <Field label="Specifications · one per line"><TextInput style={[styles.input, styles.multi]} value={specs} onChangeText={setSpecs} multiline placeholder={"Frame: 5-inch carbon fibre\nMotor KV: 1750KV"} /></Field>
        <View style={styles.price}><Text style={{ fontSize: 13, color: colors.plum }}>Customer price with GST: <Text style={{ fontWeight: "700" }}>{formatMoneyWithPaise(Math.max(0, Number(base) || 0) * (1 + (Number(gst) || 0) / 100))}</Text></Text></View>
        {error ? <Text style={{ color: colors.dangerText, fontSize: 12 }}>{error}</Text> : null}
        <Button label={product ? "Save product" : "Add to catalogue"} icon="check" onPress={submit} disabled={save.isPending} />
      </AdminCard>
    </>
  );
}

const styles = StyleSheet.create({
  input: { backgroundColor: "#fff", borderWidth: 1, borderColor: colors.border, borderRadius: radii.md, paddingHorizontal: 14, height: 46, fontSize: 14, color: colors.ink },
  multi: { height: 100, paddingTop: 12, textAlignVertical: "top" },
  chip: { paddingVertical: 8, paddingHorizontal: 12, borderRadius: radii.pill, borderWidth: 1, borderColor: colors.border, backgroundColor: "#fff" },
  chipActive: { backgroundColor: colors.violet, borderColor: colors.violet },
  price: { backgroundColor: colors.violetBg, borderRadius: radii.md, padding: 12 },
});
