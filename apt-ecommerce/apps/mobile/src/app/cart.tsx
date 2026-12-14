import { useMemo, useState } from "react";
import { Image, Pressable, StyleSheet, View } from "react-native";
import { Text, TextInput } from "@/components/text";
import { Feather } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { useStoreCatalog } from "@aeroparthub/data";
import { colors, radii } from "@aeroparthub/design-tokens";
import { useCartStore, useUiStore } from "@aeroparthub/store";
import { buildCartLines, computeCartTotals, formatMoney } from "@aeroparthub/utils";
import { Crumbs, PageHeading, StoreScroll } from "@/components/chrome";
import { Button, Card, Empty } from "@/components/ui";
import { productImage } from "@/lib/images";

export default function Cart() {
  const router = useRouter();
  const showToast = useUiStore((s) => s.showToast);
  const { products, isLoading } = useStoreCatalog();
  const items = useCartStore((s) => s.items);
  const couponApplied = useCartStore((s) => s.couponApplied);
  const adjust = useCartStore((s) => s.adjust);
  const applyCoupon = useCartStore((s) => s.applyCoupon);
  const [code, setCode] = useState("");
  const lines = useMemo(() => buildCartLines(products, items), [products, items]);
  const totals = computeCartTotals(lines, couponApplied);
  const change = (id: number, delta: number, stock: number) => {
    const { cappedAt } = adjust(id, delta, stock);
    if (cappedAt) showToast(`Only ${cappedAt} left in stock.`);
  };
  const browse = () => router.push({ pathname: "/products", params: { source: "browse" } });

  return (
    <StoreScroll>
      <Crumbs trail={[{ label: "Your cart" }]} />
      <PageHeading title="Your cart" subtitle={`${totals.count} ${totals.count === 1 ? "item" : "items"} ready for your workbench`} />
      <Button label="Continue shopping" icon="arrow-right" variant="ghost" onPress={browse} style={{ alignSelf: "flex-start" }} />
      {isLoading ? <Empty icon="loader" title="Loading your cart…" /> : lines.length === 0 ? (
        <Empty icon="shopping-bag" title="It's a little lonely in here." hint="Let's find something you'll love." action={<Button label="Explore the workshop" icon="arrow-right" onPress={browse} />} />
      ) : (
        <>
          <Card style={{ padding: 0, overflow: "hidden" }}>
            <View style={styles.head}><Text style={styles.h2}>Selected gear</Text><Text style={{ fontSize: 11, color: colors.muted }}>Stock is reserved at order placement</Text></View>
            {lines.map(({ product, quantity }) => (
              <View key={product.id} style={styles.line}>
                <Pressable onPress={() => router.push(`/product/${product.id}`)} style={styles.thumb}><Image source={productImage(product)} style={{ width: "80%", height: "80%" }} resizeMode="contain" /></Pressable>
                <View style={{ flex: 1, gap: 4 }}>
                  <Text style={{ fontSize: 13, fontWeight: "700", color: colors.ink }} numberOfLines={2}>{product.name}</Text>
                  <Text style={{ fontSize: 11, color: colors.muted }}>{product.sku} · {product.stock > 0 ? `${product.stock} available` : "Pre-order"}</Text>
                  <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
                    <Pressable style={styles.qtyBtn} onPress={() => change(product.id, -1, product.stock)} accessibilityLabel="Decrease quantity"><Text style={styles.qtyText}>−</Text></Pressable>
                    <Text style={{ fontWeight: "700", minWidth: 18, textAlign: "center", color: colors.ink }}>{quantity}</Text>
                    <Pressable style={styles.qtyBtn} onPress={() => change(product.id, 1, product.stock)} accessibilityLabel="Increase quantity"><Text style={styles.qtyText}>+</Text></Pressable>
                    <Pressable onPress={() => change(product.id, -quantity, product.stock)} accessibilityRole="button"><Text style={{ color: colors.dangerText, fontSize: 12, marginLeft: 6 }}>Remove</Text></Pressable>
                  </View>
                </View>
                <Text style={{ fontWeight: "700", color: colors.ink }}>{formatMoney(product.price * quantity)}</Text>
              </View>
            ))}
          </Card>
          <Card style={{ gap: 10 }}>
            <Text style={styles.h2}>Order summary</Text>
            <Row label="Subtotal" value={formatMoney(totals.subtotal)} />
            <Row label="Shipping · DTDC standard" value={totals.shipping ? formatMoney(totals.shipping) : "Free"} />
            <Row label="GST estimate" value={formatMoney(totals.tax)} />
            {couponApplied && <Row label="BUILD10 discount" value={`−${formatMoney(totals.discount)}`} />}
            <View style={styles.coupon}>
              <Feather name="tag" size={15} color={colors.violet} />
              <TextInput style={{ flex: 1, fontSize: 13, paddingVertical: 8, color: colors.ink }} placeholder="Coupon code" autoCapitalize="characters" value={code} onChangeText={setCode} />
              <Pressable onPress={() => (applyCoupon(code) ? showToast("Coupon applied. 10% off your gear.") : showToast("That code doesn't look valid. Try BUILD10."))} accessibilityRole="button"><Text style={{ color: colors.violet, fontWeight: "700" }}>Apply</Text></Pressable>
            </View>
            <Row label="Total inc. GST" value={formatMoney(totals.total)} bold />
            <Button label="Proceed to checkout" icon="arrow-right" onPress={() => router.push("/checkout")} />
            <Text style={{ fontSize: 11, color: colors.muted, textAlign: "center" }}>🔒 Secure payment · card details handled by Razorpay</Text>
          </Card>
        </>
      )}
    </StoreScroll>
  );
}

function Row({ label, value, bold }: { label: string; value: string; bold?: boolean }) {
  return <View style={{ flexDirection: "row", justifyContent: "space-between" }}><Text style={{ fontSize: 13, color: bold ? colors.ink : colors.muted, fontWeight: bold ? "700" : "400" }}>{label}</Text><Text style={{ fontSize: bold ? 17 : 13, fontWeight: bold ? "700" : "500", color: colors.ink }}>{value}</Text></View>;
}

const styles = StyleSheet.create({
  head: { padding: 14, borderBottomWidth: 1, borderBottomColor: colors.border, gap: 2 },
  h2: { fontSize: 17, fontWeight: "700", color: colors.ink },
  line: { flexDirection: "row", gap: 12, alignItems: "center", padding: 14, borderBottomWidth: 1, borderBottomColor: "#eef0f6" },
  thumb: { width: 68, height: 68, borderRadius: 12, backgroundColor: "#e8edf9", alignItems: "center", justifyContent: "center" },
  qtyBtn: { width: 28, height: 28, borderRadius: 7, borderWidth: 1, borderColor: colors.border, alignItems: "center", justifyContent: "center" },
  qtyText: { fontSize: 16, color: colors.ink },
  coupon: { flexDirection: "row", alignItems: "center", gap: 8, borderWidth: 1, borderColor: colors.border, borderRadius: radii.md, paddingHorizontal: 12 },
});
