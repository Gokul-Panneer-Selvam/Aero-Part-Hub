import type { ReactNode } from "react";
import { Image, Pressable, StyleSheet, View, type StyleProp, type ViewStyle } from "react-native";
import { Text } from "@/components/text";
import { Feather } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import type { Product } from "@aeroparthub/types";
import { colors, radii, spacing } from "@aeroparthub/design-tokens";
import { statusKind, formatMoney, getAvailability, getDiscountPercent, getProductBadge } from "@aeroparthub/utils";
import { useCartStore, useUiStore, useWishlistStore } from "@aeroparthub/store";
import { productImage } from "@/lib/images";

export const text = StyleSheet.create({
  h1: { fontSize: 26, fontWeight: "700", color: colors.ink, letterSpacing: -0.5 },
  h2: { fontSize: 18, fontWeight: "700", color: colors.ink },
  body: { fontSize: 14, color: colors.ink },
  muted: { fontSize: 12, color: colors.muted },
  eyebrow: { fontSize: 10, fontWeight: "700", letterSpacing: 1.4, color: colors.violet, textTransform: "uppercase" },
});

export function Button({ label, onPress, variant = "primary", icon, disabled, style }: {
  label: string; onPress: () => void; variant?: "primary" | "ghost"; icon?: keyof typeof Feather.glyphMap; disabled?: boolean; style?: StyleProp<ViewStyle>;
}) {
  const primary = variant === "primary";
  return (
    <Pressable
      onPress={onPress} disabled={disabled} accessibilityRole="button" accessibilityLabel={label}
      style={({ pressed }) => [styles.button, primary ? styles.buttonPrimary : styles.buttonGhost, pressed && { opacity: 0.85 }, disabled && { opacity: 0.5 }, style]}
    >
      {icon && <Feather name={icon} size={15} color={primary ? "#fff" : colors.violet} />}
      <Text style={[styles.buttonLabel, { color: primary ? "#fff" : colors.violet }]}>{label}</Text>
    </Pressable>
  );
}

export function Pill({ children }: { children: string }) {
  const kind = statusKind(children);
  const map = {
    success: [colors.successText, colors.successBg], warning: [colors.warningText, colors.warningBg],
    danger: [colors.dangerText, colors.dangerBg], violet: [colors.violet, colors.violetBg],
  } as const;
  const [fg, bg] = map[kind];
  return <View style={[styles.pill, { backgroundColor: bg }]}><Text style={{ color: fg, fontSize: 10, fontWeight: "700" }}>● {children}</Text></View>;
}

export function Card({ children, style }: { children: ReactNode; style?: StyleProp<ViewStyle> }) {
  return <View style={[styles.card, style]}>{children}</View>;
}

export function SectionHeader({ eyebrow, title, subtitle, onViewAll }: { eyebrow?: string; title: string; subtitle?: string; onViewAll?: () => void }) {
  return (
    <View style={styles.sectionHeader}>
      <View style={{ flex: 1, gap: 2 }}>
        {eyebrow ? <Text style={text.eyebrow}>{eyebrow}</Text> : null}
        <Text style={{ fontSize: 22, fontWeight: "700", color: colors.ink, letterSpacing: -0.4 }}>{title}</Text>
        {subtitle ? <Text style={text.muted}>{subtitle}</Text> : null}
      </View>
      {onViewAll ? <Pressable onPress={onViewAll} accessibilityRole="link" style={{ paddingBottom: 3 }}><Text style={{ color: colors.violet, fontWeight: "700", fontSize: 12 }}>View all →</Text></Pressable> : null}
    </View>
  );
}

export function Empty({ icon, title, hint, action }: { icon: keyof typeof Feather.glyphMap; title: string; hint?: string; action?: ReactNode }) {
  return (
    <View style={styles.empty}>
      <Feather name={icon} size={26} color={colors.violet} />
      <Text style={[text.h2, { marginTop: 8, textAlign: "center" }]}>{title}</Text>
      {hint ? <Text style={[text.muted, { textAlign: "center", marginTop: 4 }]}>{hint}</Text> : null}
      {action ? <View style={{ marginTop: 14 }}>{action}</View> : null}
    </View>
  );
}

/** Product card — same anatomy as the web card: lavender image area, badge, heart, category · brand, rating, price, Add. */
export function ProductCard({ product, width, detailed = false, badge }: { product: Product; width?: number; detailed?: boolean; badge?: string }) {
  const router = useRouter();
  const addToCart = useCartStore((s) => s.add);
  const showToast = useUiStore((s) => s.showToast);
  const saved = useWishlistStore((s) => s.ids.includes(product.id));
  const toggleWishlist = useWishlistStore((s) => s.toggle);
  const availability = getAvailability(product);

  return (
    <View style={[styles.productCard, width ? { width } : { flex: 1 }]}>
      <Pressable onPress={() => router.push(`/product/${product.id}`)} accessibilityRole="button" accessibilityLabel={`View ${product.name}`}>
        <View style={styles.productImageWrap}>
          <Image source={productImage(product)} style={styles.productImage} resizeMode="contain" />
          <Text style={styles.productCaption} numberOfLines={1}>{product.brand} · {product.sku}</Text>
          <View style={styles.cardBadge}><Text style={styles.cardBadgeText}>{badge ?? getProductBadge(product)}</Text></View>
        </View>
        <View style={{ padding: spacing.md, gap: 4 }}>
          <Text style={styles.cardKicker} numberOfLines={1}>{product.category} · {product.brand}</Text>
          <Text style={styles.cardName} numberOfLines={3}>{product.name}</Text>
          <Text style={{ fontSize: 12, color: colors.muted }}><Text style={{ color: "#d9a420" }}>★ </Text><Text style={{ fontWeight: "700", color: colors.ink }}>{product.rating}</Text> ({product.reviews})</Text>
          {detailed && (
            <View style={{ gap: 3, marginTop: 2 }}>
              <Text style={styles.sku}>Model / SKU: {product.sku}</Text>
              {product.specs.slice(0, 3).map(([label, value]) => <Text key={label} style={styles.spec}><Text style={{ fontWeight: "700" }}>{label}:</Text> {value}</Text>)}
              <View style={{ flexDirection: "row", alignItems: "center", gap: 6, marginTop: 4, flexWrap: "wrap" }}>
                <Pill>{availability}</Pill>
                <Text style={styles.avail}>{product.stock > 0 ? `${product.stock} AVAILABLE` : product.preOrder ? "AVAILABLE TO PRE-ORDER" : "CURRENTLY UNAVAILABLE"}</Text>
              </View>
            </View>
          )}
        </View>
      </Pressable>
      <View style={styles.cardFoot}>
        <View style={{ flex: 1 }}>
          <Text style={{ fontSize: 16, fontWeight: "700", color: colors.ink }}>{formatMoney(product.price)}</Text>
          {product.original ? <Text style={{ fontSize: 10, color: colors.muted }}>Was {formatMoney(product.original)} · {getDiscountPercent(product.price, product.original)}% off</Text> : null}
        </View>
        <Pressable style={styles.addButton} onPress={() => { addToCart(product.id); showToast("Boom! Added to your cart."); }} accessibilityRole="button" accessibilityLabel={`Add ${product.name} to cart`}>
          <Feather name="plus" size={14} color={colors.ink} /><Text style={{ color: colors.ink, fontWeight: "600", fontSize: 12 }}>Add</Text>
        </Pressable>
      </View>
      <Pressable style={styles.heart} onPress={() => toggleWishlist(product.id)} hitSlop={6} accessibilityRole="button" accessibilityLabel={saved ? "Remove from wishlist" : "Add to wishlist"}>
        <Feather name="heart" size={15} color={saved ? colors.violet : colors.ink} />
      </Pressable>
    </View>
  );
}

export function Toast() {
  const toast = useUiStore((s) => s.toast);
  if (!toast) return null;
  return <View style={styles.toast} pointerEvents="none"><Feather name="check" size={15} color="#fff" /><Text style={{ color: "#fff", fontSize: 13, fontWeight: "600", flexShrink: 1 }}>{toast}</Text></View>;
}

const styles = StyleSheet.create({
  button: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 6, paddingVertical: 12, paddingHorizontal: 16, borderRadius: radii.md },
  buttonPrimary: { backgroundColor: colors.violet },
  buttonGhost: { backgroundColor: "#fff", borderWidth: 1, borderColor: colors.border },
  buttonLabel: { fontSize: 14, fontWeight: "700" },
  pill: { alignSelf: "flex-start", paddingHorizontal: 8, paddingVertical: 3, borderRadius: radii.pill },
  card: { backgroundColor: "#fff", borderRadius: radii.lg, borderWidth: 1, borderColor: colors.border, padding: spacing.lg },
  sectionHeader: { flexDirection: "row", justifyContent: "space-between", alignItems: "flex-end", marginBottom: spacing.md, gap: 8 },
  empty: { alignItems: "center", padding: spacing.xxl, backgroundColor: "#fff", borderRadius: radii.lg, borderWidth: 1, borderColor: colors.border, borderStyle: "dashed" },
  productCard: { backgroundColor: "#fff", borderRadius: radii.lg, borderWidth: 1, borderColor: colors.border, overflow: "hidden" },
  productImageWrap: { backgroundColor: "#e8edf9", height: 132, alignItems: "center", justifyContent: "center" },
  productImage: { width: "78%", height: "70%" },
  productCaption: { position: "absolute", left: 10, bottom: 8, fontSize: 9, color: "#5f6b85", fontWeight: "600", maxWidth: "85%" },
  cardBadge: { position: "absolute", top: 10, left: 10, backgroundColor: "#fff", borderRadius: 6, paddingHorizontal: 8, paddingVertical: 4 },
  cardBadgeText: { fontSize: 9, fontWeight: "700", color: colors.plum },
  cardKicker: { fontSize: 9, letterSpacing: 0.6, color: colors.muted, textTransform: "uppercase" },
  cardName: { fontSize: 14, fontWeight: "700", color: colors.ink, lineHeight: 19 },
  sku: { fontSize: 10, color: colors.muted },
  spec: { fontSize: 10, color: colors.ink },
  avail: { fontSize: 9, fontWeight: "700", letterSpacing: 0.5, color: colors.muted },
  cardFoot: { flexDirection: "row", alignItems: "center", gap: 8, paddingHorizontal: spacing.md, paddingBottom: spacing.md },
  addButton: { flexDirection: "row", alignItems: "center", gap: 4, paddingVertical: 8, paddingHorizontal: 12, borderRadius: radii.md, borderWidth: 1, borderColor: colors.border, backgroundColor: "#fff" },
  heart: { position: "absolute", top: 10, right: 10, width: 34, height: 34, borderRadius: 17, backgroundColor: "#fff", alignItems: "center", justifyContent: "center" },
  toast: { position: "absolute", bottom: 96, left: 20, right: 20, flexDirection: "row", alignItems: "center", gap: 8, alignSelf: "center", backgroundColor: colors.plum, paddingVertical: 12, paddingHorizontal: 16, borderRadius: radii.lg },
});
