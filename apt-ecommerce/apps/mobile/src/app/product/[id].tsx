import { useState } from "react";
import { Image, Pressable, ScrollView, StyleSheet, View } from "react-native";
import { Text, TextInput } from "@/components/text";
import { Feather } from "@expo/vector-icons";
import { useLocalSearchParams, useRouter } from "expo-router";
import { useProduct, useStoreCatalog } from "@aeroparthub/data";
import { colors, radii, spacing } from "@aeroparthub/design-tokens";
import { useCartStore, useUiStore, useWishlistStore } from "@aeroparthub/store";
import {
  buildProductReviews, formatMoney, formatMoneyWithPaise, getDiscountPercent, getProductPriceBreakdown, getProductSubcategory, getTopLevelCategory,
} from "@aeroparthub/utils";
import { categoryParams, Crumbs, StoreScroll } from "@/components/chrome";
import { Button, Card, Empty, Pill, ProductCard, SectionHeader } from "@/components/ui";
import { productImage } from "@/lib/images";

type Tab = "details" | "specifications" | "reviews" | "shipping";
const TABS: { id: Tab; label: string }[] = [{ id: "details", label: "Product Details" }, { id: "specifications", label: "Specifications" }, { id: "reviews", label: "Ratings & Reviews" }, { id: "shipping", label: "Shipping & Returns" }];

export default function ProductScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const showToast = useUiStore((s) => s.showToast);
  const addToCart = useCartStore((s) => s.add);
  const toggleWishlist = useWishlistStore((s) => s.toggle);
  const saved = useWishlistStore((s) => s.ids.includes(Number(id)));
  const { data: product, isLoading } = useProduct(Number(id));
  const { products } = useStoreCatalog();
  const [quantity, setQuantity] = useState(1);
  const [tab, setTab] = useState<Tab>("details");
  const [thumb, setThumb] = useState(0);
  const [pinEditing, setPinEditing] = useState(false);
  const [pin, setPin] = useState("");

  if (isLoading) return <StoreScroll><Empty icon="loader" title="Loading product…" /></StoreScroll>;
  if (!product) return <StoreScroll><Empty icon="alert-circle" title="We couldn’t find that product." hint="It may have been removed from the catalogue." action={<Button label="Browse all gear" onPress={() => router.push({ pathname: "/products", params: { source: "browse" } })} />} /></StoreScroll>;

  const price = getProductPriceBreakdown(product);
  const discount = product.original ? getDiscountPercent(price.customerPrice, product.original) : 0;
  const top = getTopLevelCategory(product);
  const sub = getProductSubcategory(product);
  const others = products.filter((p) => p.id !== product.id);
  const related = [...others.filter((p) => p.category === product.category || p.type === product.type), ...others.filter((p) => p.category !== product.category && p.type !== product.type)].slice(0, 4);
  const stockState = product.stock === 0 ? "Pre-order" : product.stock <= product.threshold ? "Low stock" : "In stock";
  const reviews = buildProductReviews(product);
  const rows: [string, string][] = [...product.specs, ["Model / SKU", product.sku], ["Brand", product.brand], ["Category", product.category], ["Availability", product.stock > 0 ? `${product.stock} in stock` : "Pre-order"]];

  return (
    <StoreScroll>
      <Crumbs trail={[{ label: top, href: undefined }, { label: product.name }]} />

      <View style={styles.gallery}>
        <Image source={productImage(product)} style={{ width: "86%", height: "86%", transform: [{ scale: 1 + thumb * 0.06 }] }} resizeMode="contain" />
        <Pressable style={styles.heart} onPress={() => showToast(toggleWishlist(product.id) ? "Saved to your wishlist." : "Removed from your wishlist.")} accessibilityRole="button" accessibilityLabel={saved ? "Remove from wishlist" : "Add to wishlist"}>
          <Feather name="heart" size={18} color={saved ? colors.violet : colors.ink} />
        </Pressable>
      </View>
      <View style={{ flexDirection: "row", gap: 10 }}>
        {[0, 1, 2, 3].map((i) => (
          <Pressable key={i} onPress={() => setThumb(i)} style={[styles.thumb, thumb === i && { borderColor: colors.violet, borderWidth: 2 }]} accessibilityRole="button" accessibilityLabel={`Show product image ${i + 1}`}>
            <Image source={productImage(product)} style={{ width: "75%", height: "75%" }} resizeMode="contain" />
          </Pressable>
        ))}
      </View>

      <View style={{ gap: 8 }}>
        <View style={{ flexDirection: "row", gap: 8, flexWrap: "wrap" }}>
          <Pill>{stockState}</Pill>
          {product.bestSeller && <View style={styles.badge}><Text style={styles.badgeText}>Best Seller</Text></View>}
          {product.preOrder && <View style={styles.badge}><Text style={styles.badgeText}>Pre-order</Text></View>}
          {discount > 0 && <View style={[styles.badge, { backgroundColor: colors.violetBg }]}><Text style={[styles.badgeText, { color: colors.violet }]}>{discount}% off</Text></View>}
        </View>
        <Text style={styles.eyebrow}>{product.category} · {product.brand}</Text>
        <Text style={styles.title}>{product.name}</Text>
        <Text style={{ fontSize: 13, color: colors.muted }}><Text style={{ color: "#d9a420" }}>★ </Text><Text style={{ fontWeight: "700", color: "#9b6b00" }}>{product.rating}</Text> ({product.reviews} verified reviews)  <Text style={{ color: colors.violet, fontWeight: "700" }} onPress={() => setTab("reviews")}>Write a review</Text></Text>
        <Text style={{ fontSize: 14, color: colors.muted, lineHeight: 21 }}>{product.description || "Product description is being updated. Please review the specifications below."}</Text>
        <View style={{ flexDirection: "row", alignItems: "baseline", gap: 10, flexWrap: "wrap", marginTop: 4 }}>
          <Text style={{ fontSize: 34, fontWeight: "700", color: colors.ink, letterSpacing: -1 }}>{formatMoney(price.customerPrice)}</Text>
          {product.original ? <Text style={{ color: colors.muted, textDecorationLine: "line-through" }}>{formatMoney(product.original)}</Text> : null}
          {product.original ? <Text style={{ color: colors.success, fontWeight: "700", fontSize: 12 }}>Save {formatMoney(product.original - price.customerPrice)} ({discount}%)</Text> : null}
        </View>
        <Text style={{ fontSize: 11, color: colors.muted }}>Customer price includes GST · GST invoice available</Text>
      </View>

      <Card style={{ gap: 6, backgroundColor: colors.surfaceTint }}>
        {([["Base price", formatMoneyWithPaise(price.basePrice)], [`GST total · ${price.gstRate}%${price.hasConfiguredRate ? "" : " · demo rate"}`, formatMoneyWithPaise(price.totalGst)]] as const).map(([l, v]) => <TaxRow key={l} label={l} value={v} />)}
        <Text style={styles.taxHead}>Intra-state supply</Text>
        <TaxRow label={`CGST · ${price.gstRate / 2}%`} value={formatMoneyWithPaise(price.cgst)} /><TaxRow label={`SGST · ${price.gstRate / 2}%`} value={formatMoneyWithPaise(price.sgst)} />
        <Text style={styles.taxHead}>Inter-state alternative</Text>
        <TaxRow label={`IGST · ${price.gstRate}%`} value={formatMoneyWithPaise(price.igst)} />
        <Text style={{ fontSize: 10, color: colors.muted, lineHeight: 15, marginTop: 4 }}>CGST and SGST apply to intra-state supply; IGST is the alternative for inter-state orders. Confirm the GST rate from the verified product classification.</Text>
      </Card>

      <View style={{ flexDirection: "row", gap: 8, flexWrap: "wrap" }}>
        {([["shield", "Manufacturer warranty"], ["award", "Compliance guidance"], ["life-buoy", "Expert support"]] as const).map(([icon, label]) => <View key={label} style={styles.highlight}><Feather name={icon} size={14} color={colors.violet} /><Text style={{ fontSize: 11, color: colors.ink }}>{label}</Text></View>)}
      </View>
      <Text style={{ fontSize: 13, color: colors.success, fontWeight: "600" }}>{product.stock > 0 ? `${product.stock} in stock · dispatches in 24 hours` : "Pre-order available · estimated availability 18 Nov 2026"}</Text>

      <View style={{ flexDirection: "row", gap: 10, alignItems: "center" }}>
        <View style={styles.qty}>
          <Pressable disabled={quantity <= 1} onPress={() => setQuantity((v) => Math.max(1, v - 1))} style={styles.qtyBtn} accessibilityLabel="Decrease quantity"><Text style={styles.qtyText}>−</Text></Pressable>
          <Text style={{ fontWeight: "700", minWidth: 24, textAlign: "center", color: colors.ink }}>{quantity}</Text>
          <Pressable disabled={product.stock > 0 && quantity >= product.stock} onPress={() => setQuantity((v) => (product.stock > 0 ? Math.min(product.stock, v + 1) : v + 1))} style={styles.qtyBtn} accessibilityLabel="Increase quantity"><Text style={styles.qtyText}>+</Text></Pressable>
        </View>
        <Button label="Add to Cart" icon="shopping-cart" onPress={() => { addToCart(product.id, quantity); showToast("Boom! Added to your cart."); }} style={{ flex: 1 }} />
      </View>
      <Button label="Buy Now" variant="ghost" onPress={() => { addToCart(product.id, quantity); router.push("/checkout"); }} />
      <View style={{ flexDirection: "row", gap: 10 }}>
        <Button label={saved ? "Saved to Wishlist" : "Add to Wishlist"} icon="heart" variant="ghost" onPress={() => showToast(toggleWishlist(product.id) ? "Saved to your wishlist." : "Removed from your wishlist.")} style={{ flex: 1, paddingHorizontal: 8 }} />
        <Button label="Bulk Order Quote" icon="file-text" variant="ghost" onPress={() => router.push("/quotes")} style={{ flex: 1, paddingHorizontal: 8 }} />
      </View>

      <Card style={{ gap: 10 }}>
        <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
          <View style={{ flexDirection: "row", gap: 8, alignItems: "center" }}><Feather name="truck" size={15} color={colors.violet} /><Text style={{ fontWeight: "700", color: colors.ink }}>Delivery information</Text></View>
          <Pressable onPress={() => setPinEditing((e) => !e)} accessibilityRole="button"><Text style={{ color: colors.violet, fontWeight: "700", fontSize: 12 }}>{pinEditing ? "Cancel" : "Change"}</Text></Pressable>
        </View>
        {pinEditing ? (
          <View style={{ flexDirection: "row", gap: 8 }}>
            <TextInput style={styles.pinInput} value={pin} onChangeText={(v) => setPin(v.replace(/\D/g, "").slice(0, 6))} placeholder="Enter delivery pincode" keyboardType="number-pad" />
            <Button label="Check" onPress={() => { if (pin.length === 6) setPinEditing(false); showToast(pin.length === 6 ? "Great news — delivery is available." : "Enter a valid 6-digit pincode."); }} style={{ paddingVertical: 10 }} />
          </View>
        ) : <Text style={{ fontSize: 13, color: colors.ink }}><Feather name="map-pin" size={12} /> Arjun Mehta · Bengaluru, Karnataka <Text style={{ fontWeight: "700" }}>{pin || "560038"}</Text></Text>}
        <View><Text style={{ fontWeight: "700", color: colors.ink, fontSize: 13 }}>Estimated delivery</Text><Text style={{ fontSize: 12, color: colors.muted }}>3–6 business days · DTDC standard</Text></View>
      </Card>

      <View style={styles.strip}>
        {([["truck", "Fast Dispatch", "Tracked delivery options at checkout"], ["shield", "Secure Payments", "Safe checkout every time"], ["rotate-ccw", "Easy Returns", "Helpful replacement support"], ["life-buoy", "Expert Support", "Build advice when you need it"]] as const).map(([icon, t, s]) => (
          <View key={t} style={styles.stripItem}><Feather name={icon} size={20} color={colors.violet} /><View style={{ flex: 1 }}><Text style={{ fontWeight: "700", fontSize: 13, color: colors.ink }}>{t}</Text><Text style={{ fontSize: 11, color: colors.muted }}>{s}</Text></View></View>
        ))}
      </View>

      <View style={{ gap: 12 }}>
        <View><Text style={styles.eyebrow}>Everything you need to know</Text><Text style={styles.h2}>Product information</Text></View>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }}>
          {TABS.map((t) => <Pressable key={t.id} onPress={() => setTab(t.id)} style={[styles.tab, tab === t.id && styles.tabActive]} accessibilityRole="tab" accessibilityState={{ selected: tab === t.id }}><Text style={{ fontSize: 12, fontWeight: "700", color: tab === t.id ? "#fff" : colors.ink }}>{t.label}</Text></Pressable>)}
        </ScrollView>
        {tab === "details" && (
          <Card style={{ gap: 8 }}>
            <Text style={styles.eyebrow}>Made for your workbench</Text><Text style={styles.h3}>Product overview</Text>
            <Text style={styles.body}>{product.description || `${product.name} is built for reliable performance. Review the specifications before pairing it with other components.`}</Text>
            <Text style={styles.h4}>Key features</Text>
            {product.specs.slice(0, 4).map(([l, v]) => <Text key={l} style={styles.body}><Text style={{ color: colors.muted }}>{l}: </Text><Text style={{ fontWeight: "700" }}>{v}</Text></Text>)}
            <Text style={styles.h4}>What’s included</Text><Text style={styles.body}>Core product, setup guidance and manufacturer documentation. Exact in-box accessories may vary by product batch.</Text>
            {product.type === "drone" && <Text style={[styles.body, { color: colors.plum }]}>Check current DGCA guidance, airspace restrictions and local permissions before flying.</Text>}
          </Card>
        )}
        {tab === "specifications" && <Card style={{ padding: 0, overflow: "hidden" }}>{rows.map(([l, v], i) => <View key={l} style={[styles.specRow, i > 0 && { borderTopWidth: 1, borderTopColor: colors.border }]}><Text style={{ fontSize: 12, color: colors.muted }}>{l}</Text><Text style={{ fontSize: 13, fontWeight: "700", color: colors.ink, flexShrink: 1, textAlign: "right" }}>{v}</Text></View>)}</Card>}
        {tab === "reviews" && (
          <View style={{ gap: 10 }}>
            <Card style={{ flexDirection: "row", gap: 14, alignItems: "center" }}><Text style={{ fontSize: 40, fontWeight: "700", color: colors.ink }}>{product.rating.toFixed(1)}</Text><View><Text style={{ color: "#d9a420", fontSize: 16 }}>★★★★★</Text><Text style={{ fontSize: 12, color: colors.muted }}>{product.reviews} customer reviews</Text></View></Card>
            {reviews.map((r) => (
              <Card key={r.id} style={{ gap: 4 }}>
                <Text style={{ fontWeight: "700", color: colors.ink }}>{r.title}</Text>
                <Text style={{ fontSize: 11, color: colors.muted }}>{r.author} · {r.date} · ★ {r.rating.toFixed(1)}{r.verified ? " · Verified purchase" : ""}</Text>
                <Text style={styles.body}>{r.body}</Text>
              </Card>
            ))}
          </View>
        )}
        {tab === "shipping" && (
          <View style={{ gap: 10 }}>
            {([["truck", "Delivery", "Standard DTDC shipping across serviceable Indian pincodes. Delivery timing is confirmed after checking your location."], ["rotate-ccw", "Replacement support", "If an item arrives damaged or has a covered issue, contact support for guidance on the replacement process."], ["shield", "Warranty & care", "Manufacturer coverage and care guidance vary by product. Check the package documentation or contact our support team."]] as const).map(([icon, t, b]) => (
              <Card key={t} style={{ gap: 6 }}><Feather name={icon} size={20} color={colors.violet} /><Text style={styles.h3}>{t}</Text><Text style={styles.body}>{b}</Text></Card>
            ))}
          </View>
        )}
      </View>

      <View>
        <SectionHeader eyebrow="Parts that pair well" title="Related Products" subtitle="Compatible categories and useful additions." onViewAll={() => router.push(categoryParams(top, sub))} />
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.md }}>
          {related.map((p) => <ProductCard key={p.id} product={p} width={230} />)}
        </ScrollView>
      </View>
    </StoreScroll>
  );
}

function TaxRow({ label, value }: { label: string; value: string }) {
  return <View style={{ flexDirection: "row", justifyContent: "space-between" }}><Text style={{ fontSize: 12, color: colors.muted }}>{label}</Text><Text style={{ fontSize: 12, fontWeight: "700", color: colors.ink }}>{value}</Text></View>;
}

const styles = StyleSheet.create({
  gallery: { height: 310, borderRadius: 24, backgroundColor: "#e8edf9", alignItems: "center", justifyContent: "center", overflow: "hidden" },
  heart: { position: "absolute", top: 14, right: 14, width: 42, height: 42, borderRadius: 21, backgroundColor: "#fff", alignItems: "center", justifyContent: "center" },
  thumb: { flex: 1, height: 70, borderRadius: 12, backgroundColor: "#e8edf9", alignItems: "center", justifyContent: "center", borderWidth: 1, borderColor: "transparent" },
  badge: { backgroundColor: "#fff", borderWidth: 1, borderColor: colors.border, borderRadius: radii.pill, paddingHorizontal: 10, paddingVertical: 3, alignSelf: "flex-start" },
  badgeText: { fontSize: 10, fontWeight: "700", color: colors.plum },
  eyebrow: { fontSize: 10, fontWeight: "700", letterSpacing: 1.4, color: colors.violet, textTransform: "uppercase" },
  title: { fontSize: 34, fontWeight: "700", color: colors.ink, letterSpacing: -1.2, lineHeight: 38 },
  h2: { fontSize: 24, fontWeight: "700", color: colors.ink, letterSpacing: -0.5 },
  h3: { fontSize: 18, fontWeight: "700", color: colors.ink },
  h4: { fontSize: 14, fontWeight: "700", color: colors.ink, marginTop: 6 },
  body: { fontSize: 13, color: colors.muted, lineHeight: 20 },
  taxHead: { fontSize: 10, fontWeight: "700", letterSpacing: 0.8, color: colors.violet, textTransform: "uppercase", marginTop: 4 },
  highlight: { flexDirection: "row", alignItems: "center", gap: 6, backgroundColor: "#fff", borderRadius: radii.md, borderWidth: 1, borderColor: colors.border, paddingHorizontal: 10, paddingVertical: 8 },
  qty: { flexDirection: "row", alignItems: "center", backgroundColor: "#fff", borderWidth: 1, borderColor: colors.border, borderRadius: radii.md },
  qtyBtn: { width: 38, height: 44, alignItems: "center", justifyContent: "center" },
  qtyText: { fontSize: 18, color: colors.ink },
  pinInput: { flex: 1, borderWidth: 1, borderColor: colors.border, borderRadius: radii.md, paddingHorizontal: 12, fontSize: 14 },
  strip: { backgroundColor: "#fff", borderRadius: radii.xl, borderWidth: 1, borderColor: colors.border, padding: 16, gap: 14 },
  stripItem: { flexDirection: "row", gap: 12, alignItems: "center" },
  tab: { paddingVertical: 9, paddingHorizontal: 14, borderRadius: radii.pill, borderWidth: 1, borderColor: colors.border, backgroundColor: "#fff" },
  tabActive: { backgroundColor: colors.violet, borderColor: colors.violet },
  specRow: { flexDirection: "row", justifyContent: "space-between", gap: 12, padding: 14 },
});
