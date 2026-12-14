import { Image, Pressable, ScrollView, StyleSheet, View } from "react-native";
import { Text } from "@/components/text";
import { Feather } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { LinearGradient } from "expo-linear-gradient";
import { useHero, useHomeCategories, useStoreCatalog } from "@aeroparthub/data";
import { colors, radii, spacing } from "@aeroparthub/design-tokens";
import { DEALS_CATEGORY, formatMoney, getDiscountPercent } from "@aeroparthub/utils";
import { categoryParams, StoreScroll } from "@/components/chrome";
import { Button, Empty, ProductCard, SectionHeader } from "@/components/ui";
import { categoryImage, heroImage, productImage } from "@/lib/images";

const iconFor = (name: string) => (/motor/i.test(name) ? "motor" : /propeller|airframe|camera|drone/i.test(name) ? "drone" : /batter|cell/i.test(name) ? "battery" : /charger/i.test(name) ? "charger" : /remote|case/i.test(name) ? "toy" : "module") as Parameters<typeof categoryImage>[0];

export default function Home() {
  const router = useRouter();
  const { data: hero } = useHero();
  const { data: homeCategories = [] } = useHomeCategories();
  const { products, popularProducts, isLoading } = useStoreCatalog();
  const card = hero?.cards[0];
  const featured = products.find((p) => p.original) ?? products[0];
  const weekly = products.filter((p) => p.original).slice(0, 4);
  const browse = (params: Record<string, string>) => router.push({ pathname: "/products", params });

  const tiles = [{ id: "all", name: "All gear", label: "All gear", icon: null as null | ReturnType<typeof iconFor> }, ...homeCategories.filter((c) => c.visible).map((c) => ({ id: c.id, name: c.name, label: c.label || c.name, icon: iconFor(c.name) }))];

  return (
    <StoreScroll active="home">
      {card && (
        <View style={styles.hero}>
          <Image source={heroImage} style={styles.heroImage} resizeMode="cover" />
          <LinearGradient colors={["#0b1f5c", "#0c0721ed", "#2c135875", "#2c135800"]} locations={[0, 0.34, 0.62, 1]} start={{ x: 0, y: 0.5 }} end={{ x: 1, y: 0.5 }} style={StyleSheet.absoluteFill} />
          <LinearGradient colors={["#0c072100", "#0c072199"]} style={[StyleSheet.absoluteFill, { top: "55%" }]} />
          <View style={{ padding: 28, gap: 6 }}>
            <Text style={styles.heroEyebrow}>{card.eyebrow}</Text>
            <Text style={styles.heroTitle}>{card.headline.split(" ").join("\n")}</Text>
            <Text style={[styles.heroTitle, { color: colors.heroAccent }]}>{card.accent}</Text>
            <Text style={styles.heroCopy}>{card.description}</Text>
            <Button label={card.cta} icon="arrow-right" onPress={() => browse({ source: "browse" })} style={{ alignSelf: "flex-start", marginTop: 8, paddingHorizontal: 20 }} />
            <View style={styles.heroNote}><Feather name="star" size={15} color="#fff" /><Text style={{ color: "#f3f6fe", fontSize: 11 }}>Built for your next idea</Text></View>
          </View>
        </View>
      )}

      <View style={styles.tiles}>
        {tiles.map((t) => (
          <Pressable key={t.id} style={[styles.tile, t.id === "all" && styles.tileActive]} accessibilityRole="button" accessibilityLabel={t.label}
            onPress={() => (t.id === "all" ? browse({ source: "browse" }) : router.push(categoryParams(t.name)))}>
            {t.icon ? <Image source={categoryImage(t.icon)} style={{ width: 54, height: 44 }} resizeMode="contain" /> : <Feather name="layers" size={26} color={colors.violet} />}
            <Text style={[styles.tileText, t.id === "all" && { color: colors.violet }]} numberOfLines={3}>{t.label}</Text>
          </Pressable>
        ))}
        <Pressable style={styles.tile} onPress={() => router.push("/categories")} accessibilityRole="button" accessibilityLabel="View all categories">
          <Feather name="arrow-right" size={26} color={colors.violet} /><Text style={styles.tileText}>View all</Text>
        </Pressable>
      </View>

      <View style={styles.quote}>
        <View style={styles.quoteIcon}><Feather name="layers" size={19} color="#fff" /></View>
        <View style={{ flex: 1, gap: 2 }}>
          <Text style={{ fontSize: 17, fontWeight: "700", color: colors.ink, lineHeight: 22 }}>Building for a fleet or a very specific idea?</Text>
          <Text style={{ fontSize: 12, color: colors.muted, lineHeight: 18 }}>Get bulk pricing, compatibility checks, and a clear quote from our build desk.</Text>
        </View>
      </View>
      <Button label="Talk to the build desk" icon="arrow-right" onPress={() => router.push("/quotes")} style={{ marginTop: -8 }} />

      {isLoading || !featured ? <Empty icon="loader" title="Loading the workshop…" /> : (
        <>
          <View>
            <SectionHeader eyebrow="A good time to tinker" title="Today’s Deal" onViewAll={() => router.push(categoryParams(DEALS_CATEGORY))} />
            <View style={styles.deal}>
              <View style={styles.dealKicker}><Feather name="zap" size={12} color={colors.violet} /><Text style={{ fontSize: 11, fontWeight: "700", color: colors.violet }}>Limited-time deal</Text></View>
              <View style={styles.timer}><Feather name="clock" size={13} color={colors.plum} /><Text style={{ fontWeight: "700", color: colors.plum, fontSize: 13 }}>05 : 42 : 19</Text><Text style={{ fontSize: 10, color: colors.muted }}>left</Text></View>
              <Text style={{ fontSize: 22, fontWeight: "700", color: colors.ink, letterSpacing: -0.4 }}>{featured.name}</Text>
              <Text style={{ fontSize: 12, color: colors.muted }}>Reliable gear for your next build. While this offer lasts.</Text>
              <View style={{ flexDirection: "row", gap: 10, alignItems: "baseline" }}>
                <Text style={{ textDecorationLine: "line-through", color: colors.muted }}>{formatMoney(featured.original ?? featured.price)}</Text>
                <Text style={{ fontSize: 24, fontWeight: "700", color: colors.ink }}>{formatMoney(featured.price)}</Text>
              </View>
              <Pressable onPress={() => router.push(`/product/${featured.id}`)} style={styles.dealArt} accessibilityRole="button" accessibilityLabel={`View ${featured.name}`}>
                <Image source={productImage(featured)} style={{ width: "80%", height: "85%" }} resizeMode="contain" />
                <View style={styles.discount}><Text style={styles.discountText}>{getDiscountPercent(featured.price, featured.original ?? featured.price)}% off</Text></View>
              </Pressable>
              <Button label="Shop today’s deal" icon="arrow-right" onPress={() => router.push(`/product/${featured.id}`)} />
            </View>
          </View>

          <View>
            <SectionHeader eyebrow="Fresh picks for your next build" title="This Week’s Deals" onViewAll={() => router.push(categoryParams(DEALS_CATEGORY))} />
            <View style={styles.weekGrid}>
              {weekly.map((p) => (
                <Pressable key={p.id} style={styles.weekCard} onPress={() => router.push(`/product/${p.id}`)} accessibilityRole="button" accessibilityLabel={`View ${p.name}`}>
                  <View style={styles.weekImage}><Image source={productImage(p)} style={{ width: "80%", height: "80%" }} resizeMode="contain" /><View style={styles.discount}><Text style={styles.discountText}>{getDiscountPercent(p.price, p.original ?? p.price)}% off</Text></View></View>
                  <Text style={{ fontSize: 13, fontWeight: "700", color: colors.ink }} numberOfLines={2}>{p.name}</Text>
                  <View style={{ flexDirection: "row", alignItems: "baseline", gap: 6 }}><Text style={{ fontWeight: "700", color: colors.ink }}>{formatMoney(p.price)}</Text><Text style={{ fontSize: 10, color: colors.muted, textDecorationLine: "line-through" }}>{formatMoney(p.original ?? p.price)}</Text></View>
                </Pressable>
              ))}
            </View>
          </View>

          <View>
            <SectionHeader eyebrow="Trusted by curious builders" title="Popular Products" subtitle="Customer favorites for workbenches, workshops and weekends." onViewAll={() => browse({ source: "popular" })} />
            <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.md }}>
              {popularProducts.slice(0, 8).map((p) => <ProductCard key={p.id} product={p} width={236} badge={p.bestSeller ? "Best Seller" : undefined} />)}
            </ScrollView>
          </View>

          <View>
            <SectionHeader eyebrow="Keep exploring" title="Discover More Products" onViewAll={() => browse({ source: "discover" })} />
            <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.md }}>
              {products.slice(0, 16).map((p) => (
                <Pressable key={p.id} style={styles.discover} onPress={() => router.push(`/product/${p.id}`)} accessibilityRole="button" accessibilityLabel={`View ${p.name}`}>
                  <View style={styles.discoverImage}><Image source={productImage(p)} style={{ width: "80%", height: "80%" }} resizeMode="contain" /></View>
                  <Text style={{ fontSize: 12, fontWeight: "700", color: colors.ink }} numberOfLines={2}>{p.name}</Text>
                  <Text style={{ fontSize: 12, color: colors.muted }}>{formatMoney(p.price)}</Text>
                </Pressable>
              ))}
            </ScrollView>
          </View>
        </>
      )}

      <View style={styles.benefits}>
        {([["truck", "Fast Dispatch", "Tracked delivery options at checkout"], ["shield", "Secure Payments", "Safe checkout, every time"], ["life-buoy", "Expert Support", "Help when you need it"], ["rotate-ccw", "Easy Replacements", "Helpful, clear support"]] as const).map(([icon, title, sub]) => (
          <View key={title} style={styles.benefit}>
            <View style={styles.benefitIcon}><Feather name={icon} size={19} color={colors.violet} /></View>
            <Text style={{ fontWeight: "700", color: colors.ink, fontSize: 13 }}>{title}</Text>
            <Text style={{ fontSize: 11, color: colors.muted, lineHeight: 15 }}>{sub}</Text>
          </View>
        ))}
      </View>
    </StoreScroll>
  );
}

const styles = StyleSheet.create({
  hero: { borderRadius: 22, overflow: "hidden", backgroundColor: colors.midnight, minHeight: 360, justifyContent: "center" },
  heroImage: { position: "absolute", top: 0, bottom: 0, right: -44, width: 576 },
  heroEyebrow: { fontSize: 11, fontWeight: "700", letterSpacing: 2, color: "#cdd9f6", textTransform: "uppercase", marginBottom: 6 },
  heroTitle: { fontSize: 44, fontWeight: "700", color: "#fff", lineHeight: 46, letterSpacing: -2 },
  heroCopy: { fontSize: 13, color: "#dfe4f0", lineHeight: 20, maxWidth: 280, marginTop: 6 },
  heroNote: { flexDirection: "row", alignItems: "center", gap: 6, alignSelf: "flex-end", marginTop: 10, paddingHorizontal: 12, paddingVertical: 9, borderRadius: 10, borderWidth: 1, borderColor: "#ffffff35", backgroundColor: "#0c07218c" },
  tiles: { flexDirection: "row", flexWrap: "wrap", gap: 10 },
  tile: { width: "23%", flexGrow: 1, minHeight: 92, alignItems: "center", justifyContent: "center", gap: 8, paddingVertical: 12, paddingHorizontal: 4, backgroundColor: "#fff", borderRadius: radii.lg, borderWidth: 1, borderColor: colors.border },
  tileActive: { backgroundColor: colors.violetBg, borderColor: "#cad3e7" },
  tileText: { fontSize: 11, fontWeight: "700", color: colors.ink, textAlign: "center" },
  quote: { flexDirection: "row", gap: 14, alignItems: "center", backgroundColor: "#fff", borderRadius: radii.xl, borderWidth: 1, borderColor: colors.border, padding: 18, paddingBottom: 28 },
  quoteIcon: { width: 48, height: 48, borderRadius: 14, backgroundColor: colors.plum, alignItems: "center", justifyContent: "center" },
  deal: { backgroundColor: "#fff", borderRadius: radii.xl, borderWidth: 1, borderColor: colors.border, padding: 18, gap: 10 },
  dealKicker: { flexDirection: "row", alignItems: "center", gap: 5, alignSelf: "flex-start", backgroundColor: colors.violetBg, borderRadius: radii.pill, paddingHorizontal: 10, paddingVertical: 4 },
  timer: { flexDirection: "row", alignItems: "center", gap: 6, alignSelf: "flex-start", borderWidth: 1, borderColor: colors.border, borderRadius: 8, paddingHorizontal: 10, paddingVertical: 5 },
  dealArt: { height: 190, borderRadius: radii.lg, backgroundColor: "#e8edf9", alignItems: "center", justifyContent: "center" },
  discount: { position: "absolute", top: 10, right: 10, backgroundColor: colors.violet, borderRadius: radii.pill, paddingHorizontal: 10, paddingVertical: 4 },
  discountText: { color: "#fff", fontSize: 10, fontWeight: "700" },
  weekGrid: { flexDirection: "row", flexWrap: "wrap", gap: 12 },
  weekCard: { width: "47.5%", gap: 6 },
  weekImage: { height: 130, borderRadius: radii.lg, backgroundColor: "#e8edf9", alignItems: "center", justifyContent: "center" },
  discover: { width: 140, gap: 6 },
  discoverImage: { height: 120, borderRadius: radii.lg, backgroundColor: "#e8edf9", alignItems: "center", justifyContent: "center" },
  benefits: { flexDirection: "row", flexWrap: "wrap", gap: 12, backgroundColor: "#fff", borderRadius: radii.xl, borderWidth: 1, borderColor: colors.border, padding: 16 },
  benefit: { width: "46%", flexGrow: 1, gap: 4 },
  benefitIcon: { width: 40, height: 40, borderRadius: 12, backgroundColor: colors.violetBg, alignItems: "center", justifyContent: "center", marginBottom: 4 },
});
