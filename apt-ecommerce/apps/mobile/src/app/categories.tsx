import { useState } from "react";
import { Image, Pressable, ScrollView, StyleSheet, View } from "react-native";
import { Text } from "@/components/text";
import { Feather } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { useStoreCatalog } from "@aeroparthub/data";
import { colors, radii } from "@aeroparthub/design-tokens";
import { categoryParams, Crumbs, PageHeading, StoreScroll } from "@/components/chrome";
import { Button, Empty } from "@/components/ui";
import { categoryImage } from "@/lib/images";

const PAGE_SIZE = 10;

export default function Categories() {
  const router = useRouter();
  const { categorySections, isLoading } = useStoreCatalog();
  const [page, setPage] = useState(1);
  const pageCount = Math.max(1, Math.ceil(categorySections.length / PAGE_SIZE));
  const visible = categorySections.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);

  return (
    <StoreScroll>
      <Crumbs trail={[{ label: "Categories" }]} />
      <PageHeading eyebrow="Shop the right part, faster" title="Explore Categories" subtitle="Browse by product family, platform and use-case." />
      {isLoading ? <Empty icon="loader" title="Loading categories…" /> : visible.map((section, index) => {
        const number = String((page - 1) * PAGE_SIZE + index + 1).padStart(2, "0");
        const hasSub = section.items.some((i) => i.subcategory);
        return (
          <View key={section.name} style={styles.section}>
            <View style={styles.art}>
              <Image source={categoryImage(section.type)} style={{ width: "70%", height: "80%" }} resizeMode="contain" />
              <Text style={styles.number}>{number}</Text>
            </View>
            <View style={{ gap: 6 }}>
              <Text style={styles.kicker}>Category {number}</Text>
              <Text style={styles.title}>{section.name}</Text>
              <Text style={{ fontSize: 13, color: colors.muted, lineHeight: 19 }}>{section.description}</Text>
              <Text style={{ fontSize: 11, color: colors.muted }}>{section.items.length} {hasSub ? "subcategories" : "sample picks"} · {section.products.length ? `${section.products.length} catalogue samples` : "taxonomy preview"}</Text>
              <Button label="View All Products" icon="arrow-right" onPress={() => router.push(categoryParams(section.name))} style={{ alignSelf: "flex-start", marginTop: 4 }} />
            </View>
            <View>
              <Text style={{ fontSize: 12, fontWeight: "700", color: colors.ink, marginBottom: 8 }}>{hasSub ? "Subcategories & use-cases" : "Available products"}</Text>
              <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 10 }}>
                {section.items.map((item) => (
                  <Pressable key={item.key} style={styles.card} accessibilityRole="button"
                    onPress={() => (item.subcategory ? router.push(categoryParams(section.name, item.subcategory)) : item.product && router.push(`/product/${item.product.id}`))}>
                    {item.subcategory ? <View style={styles.cardIcon}><Feather name="layers" size={17} color={colors.violet} /></View> : <View style={styles.cardIcon}><Image source={categoryImage(item.product?.type ?? section.type)} style={{ width: 30, height: 30 }} resizeMode="contain" /></View>}
                    <Text style={{ fontSize: 10, color: colors.muted }} numberOfLines={1}>{item.group}</Text>
                    <Text style={{ fontSize: 12, fontWeight: "700", color: colors.ink }} numberOfLines={2}>{item.label}</Text>
                  </Pressable>
                ))}
              </ScrollView>
            </View>
          </View>
        );
      })}
      {pageCount > 1 && (
        <View style={styles.pager}>
          <Button label="Previous" variant="ghost" icon="chevron-left" disabled={page === 1} onPress={() => setPage((p) => p - 1)} style={{ paddingVertical: 9 }} />
          <Text style={{ fontSize: 12, color: colors.muted }}>Page {page} of {pageCount}</Text>
          <Button label="Next" variant="ghost" disabled={page === pageCount} onPress={() => setPage((p) => p + 1)} style={{ paddingVertical: 9 }} />
        </View>
      )}
    </StoreScroll>
  );
}

const styles = StyleSheet.create({
  section: { backgroundColor: "#fff", borderRadius: radii.xl, borderWidth: 1, borderColor: colors.border, padding: 14, gap: 14 },
  art: { height: 190, borderRadius: radii.lg, backgroundColor: "#e8edf9", alignItems: "center", justifyContent: "center" },
  number: { position: "absolute", top: 10, left: 14, fontSize: 22, fontWeight: "700", color: "#bbcaee" },
  kicker: { fontSize: 10, fontWeight: "700", letterSpacing: 1.3, color: colors.violet, textTransform: "uppercase" },
  title: { fontSize: 24, fontWeight: "700", color: colors.ink, letterSpacing: -0.5 },
  card: { width: 128, gap: 4, padding: 10, borderRadius: radii.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceTint },
  cardIcon: { width: 36, height: 36, borderRadius: 10, backgroundColor: "#e8edf9", alignItems: "center", justifyContent: "center", marginBottom: 4 },
  pager: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
});
