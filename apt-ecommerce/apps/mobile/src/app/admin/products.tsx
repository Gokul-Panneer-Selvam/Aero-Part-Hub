import { useMemo, useState } from "react";
import { Image, Linking, Pressable, ScrollView, StyleSheet, View } from "react-native";
import { Feather } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { useProducts } from "@aeroparthub/data";
import { colors, radii } from "@aeroparthub/design-tokens";
import { formatMoney, stockState } from "@aeroparthub/utils";
import { AdminCard, AdminHeading, AdminScroll, ListRow } from "@/components/admin-chrome";
import { Text, TextInput } from "@/components/text";
import { Button, Empty, Pill } from "@/components/ui";
import { productImage } from "@/lib/images";

const STORE_URL = process.env.EXPO_PUBLIC_STORE_URL ?? "http://localhost:3000";

export default function AdminProducts() {
  const router = useRouter();
  const { data: products = [], isLoading } = useProducts();
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("All gear");
  const categories = useMemo(() => ["All gear", ...new Set(products.map((p) => p.category))], [products]);
  const filtered = useMemo(() => products.filter((p) => {
    const text = `${p.name} ${p.brand} ${p.sku} ${p.specs.flat().join(" ")}`.toLowerCase();
    return text.includes(q.toLowerCase().trim()) && (category === "All gear" || p.category === category);
  }), [products, q, category]);

  return (
    <AdminScroll>
      <AdminHeading title="Products & categories" subtitle={`${products.length} active SKUs · changes appear in the storefront`} action={<Button label="Add product" icon="plus" onPress={() => router.push("/admin/product/new" as never)} />} />
      <View style={styles.search}><Feather name="search" size={15} color={colors.muted} /><TextInput style={{ flex: 1, fontSize: 13, paddingVertical: 0, color: colors.ink }} placeholder="Search by product, brand, SKU, or technical spec" value={q} onChangeText={setQ} /></View>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }}>
        {categories.map((c) => (
          <Pressable key={c} onPress={() => setCategory(c)} style={[styles.chip, category === c && styles.chipActive]} accessibilityRole="button" accessibilityState={{ selected: category === c }}>
            <Text style={{ fontSize: 12, fontWeight: "600", color: category === c ? "#fff" : colors.ink }}>{c}</Text>
          </Pressable>
        ))}
      </ScrollView>
      <AdminCard title="Product catalogue" subtitle={`${filtered.length} products match this view`} flush>
        {isLoading ? <View style={{ padding: 14 }}><Empty icon="loader" title="Loading products…" /></View> : filtered.length === 0 ? <View style={{ padding: 14 }}><Empty icon="search" title="No products match" /></View> : filtered.map((p, i) => (
          <ListRow key={p.id} last={i === filtered.length - 1}>
            <View style={{ flexDirection: "row", gap: 12, alignItems: "center" }}>
              <View style={styles.thumb}><Image source={productImage(p)} style={{ width: "80%", height: "80%" }} resizeMode="contain" /></View>
              <View style={{ flex: 1, gap: 2 }}>
                <Text style={{ fontWeight: "700", color: colors.ink, fontSize: 13 }} numberOfLines={2}>{p.name}</Text>
                <Text style={{ fontSize: 11, color: colors.muted }}>{p.brand}{p.bestSeller ? " · Best seller" : ""}</Text>
                <Text style={{ fontSize: 11, color: colors.muted }}>{p.sku} · {p.category}</Text>
              </View>
            </View>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
              <Text style={{ fontWeight: "700", color: colors.ink }}>{formatMoney(p.price)}</Text>
              {p.original ? <Text style={{ fontSize: 11, color: colors.muted }}>Was {formatMoney(p.original)}</Text> : null}
              <Pill>{stockState(p.stock, p.threshold)}</Pill><Pill>{p.preOrder ? "Pre-order" : "Published"}</Pill>
            </View>
            <View style={{ flexDirection: "row", gap: 8 }}>
              <Pressable style={styles.mini} onPress={() => router.push(`/admin/product/${p.id}` as never)} accessibilityRole="button" accessibilityLabel={`Edit ${p.name}`}><Text style={styles.miniText}>Edit</Text></Pressable>
              <Pressable style={styles.mini} onPress={() => void Linking.openURL(`${STORE_URL}/products/${p.id}`)} accessibilityRole="link"><Text style={styles.miniText}>Preview</Text></Pressable>
            </View>
          </ListRow>
        ))}
      </AdminCard>
    </AdminScroll>
  );
}

const styles = StyleSheet.create({
  search: { flexDirection: "row", alignItems: "center", gap: 8, backgroundColor: "#fff", borderRadius: radii.lg, borderWidth: 1, borderColor: colors.border, paddingHorizontal: 14, height: 46 },
  chip: { paddingVertical: 8, paddingHorizontal: 14, borderRadius: radii.pill, borderWidth: 1, borderColor: colors.border, backgroundColor: "#fff" },
  chipActive: { backgroundColor: colors.violet, borderColor: colors.violet },
  thumb: { width: 54, height: 54, borderRadius: 12, backgroundColor: "#e8edf9", alignItems: "center", justifyContent: "center" },
  mini: { paddingVertical: 7, paddingHorizontal: 14, borderRadius: radii.md, borderWidth: 1, borderColor: colors.border, backgroundColor: "#fff" },
  miniText: { fontSize: 12, fontWeight: "600", color: colors.ink },
});
