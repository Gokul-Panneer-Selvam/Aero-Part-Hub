import { useMemo, useState } from "react";
import { FlatList, Modal, Pressable, ScrollView, StyleSheet, View } from "react-native";
import { Text, TextInput } from "@/components/text";
import { Feather } from "@expo/vector-icons";
import { useLocalSearchParams } from "expo-router";
import { useStoreCatalog } from "@aeroparthub/data";
import { colors, radii, spacing } from "@aeroparthub/design-tokens";
import type { CatalogQuery, DiscoverySource, ProductSort } from "@aeroparthub/types";
import {
  ALL_GEAR, CATALOG_PAGE_SIZE, buildFacets, clearFilters, countActiveFilters, emptyCatalogQuery, filterCatalog, formatMoney,
  getCatalogBreadcrumb, getCatalogTitle, getCategoryProducts, getSourceProducts,
} from "@aeroparthub/utils";
import { Crumbs, StoreTop } from "@/components/chrome";
import { Button, Empty, ProductCard } from "@/components/ui";

const SORTS: { value: ProductSort; label: string }[] = [
  { value: "relevance", label: "Relevance" }, { value: "popular", label: "Popularity – High to Low" }, { value: "newest", label: "Newest First" },
  { value: "price-asc", label: "Price – Low to High" }, { value: "price-desc", label: "Price – High to Low" },
];
const toggle = (list: string[], value: string) => (list.includes(value) ? list.filter((v) => v !== value) : [...list, value]);

/** Same engine as the web catalog (`@aeroparthub/utils`); the query is local state seeded from route params. */
export default function Catalog() {
  const params = useLocalSearchParams<{ source?: string; q?: string; category?: string; subcategory?: string }>();
  const { products, isLoading } = useStoreCatalog();
  const [query, setQuery] = useState<CatalogQuery>(() => ({
    ...emptyCatalogQuery((params.source as DiscoverySource) ?? "browse"),
    q: params.q ?? "", category: params.category ?? ALL_GEAR, subcategories: params.subcategory ? [params.subcategory] : [],
  }));
  const [sheet, setSheet] = useState<"filters" | "sort" | null>(null);
  const [shown, setShown] = useState(CATALOG_PAGE_SIZE);

  const source = useMemo(() => getSourceProducts(products, query), [products, query]);
  const inCategory = useMemo(() => getCategoryProducts(products, source, query), [products, source, query]);
  const results = useMemo(() => filterCatalog(inCategory, query), [inCategory, query]);
  const facets = useMemo(() => buildFacets(source, inCategory, query), [source, inCategory, query]);
  const active = countActiveFilters(query);
  const patch = (next: Partial<CatalogQuery>) => { setShown(CATALOG_PAGE_SIZE); setQuery((q) => ({ ...q, ...next })); };
  const sortLabel = SORTS.find((s) => s.value === query.sort)?.label ?? "Relevance";

  return (
    <View style={{ flex: 1 }}>
      <FlatList
        data={results.slice(0, shown)}
        keyExtractor={(p) => String(p.id)}
        numColumns={2}
        columnWrapperStyle={{ gap: 12, paddingHorizontal: spacing.lg }}
        contentContainerStyle={{ gap: 12, paddingBottom: 110 }}
        keyboardShouldPersistTaps="handled"
        onEndReached={() => setShown((n) => n + CATALOG_PAGE_SIZE)}
        onEndReachedThreshold={0.6}
        ListHeaderComponent={
          <View>
            <StoreTop />
            <View style={{ padding: spacing.lg, gap: spacing.md }}>
              <Crumbs trail={getCatalogBreadcrumb(query).map((label) => ({ label }))} />
              <View>
                <Text style={styles.h1}>{getCatalogTitle(query)}</Text>
                <Text style={{ fontSize: 13, color: colors.muted }}>{results.length} {results.length === 1 ? "product" : "products"} found</Text>
              </View>
              <View style={{ flexDirection: "row", gap: 10 }}>
                <Pressable style={styles.control} onPress={() => setSheet("filters")} accessibilityRole="button" accessibilityLabel="Filters">
                  <Feather name="sliders" size={14} color={colors.ink} /><Text style={styles.controlText}>Filters</Text>
                  {active > 0 && <View style={styles.count}><Text style={styles.countText}>{active}</Text></View>}
                </Pressable>
                <Pressable style={[styles.control, { flex: 1, justifyContent: "space-between" }]} onPress={() => setSheet("sort")} accessibilityRole="button" accessibilityLabel="Sort products">
                  <Text style={styles.controlText} numberOfLines={1}><Text style={{ color: colors.muted }}>Sort by </Text>{sortLabel}</Text><Feather name="chevron-down" size={14} color={colors.ink} />
                </Pressable>
              </View>
              {query.q.trim() ? <Text style={{ fontSize: 12, color: colors.muted }}>Search: “{query.q}”</Text> : null}
            </View>
          </View>
        }
        ListEmptyComponent={<View style={{ padding: spacing.lg }}>{isLoading ? <Empty icon="loader" title="Loading products…" /> : <Empty icon="search" title="No products match these filters." hint="Try clearing one or more filters, or search by a model, brand, or specification." action={<Button label="Clear filters" onPress={() => patch(clearFilters(query))} />} />}</View>}
        renderItem={({ item }) => <ProductCard product={item} detailed />}
      />

      <Modal visible={sheet !== null} transparent animationType="slide" onRequestClose={() => setSheet(null)}>
        <Pressable style={styles.backdrop} onPress={() => setSheet(null)} accessibilityLabel="Close">
          <Pressable style={styles.sheet}>
            {sheet === "sort" ? (
              <>
                <Text style={styles.sheetTitle}>Sort by</Text>
                {SORTS.map((s) => (
                  <Pressable key={s.value} style={styles.row} onPress={() => { patch({ sort: s.value }); setSheet(null); }} accessibilityRole="radio" accessibilityState={{ selected: query.sort === s.value }}>
                    <Text style={{ fontSize: 14, color: query.sort === s.value ? colors.violet : colors.ink, fontWeight: query.sort === s.value ? "700" : "400" }}>{s.label}</Text>
                    {query.sort === s.value && <Feather name="check" size={16} color={colors.violet} />}
                  </Pressable>
                ))}
              </>
            ) : (
              <>
                <View style={styles.sheetHead}>
                  <View><Text style={styles.sheetTitle}>Filter products</Text><Text style={{ fontSize: 11, color: colors.muted }}>{active ? `${active} selected` : "Refine your results"}</Text></View>
                  <Pressable onPress={() => patch(clearFilters(query))} accessibilityRole="button"><Text style={{ color: colors.violet, fontWeight: "700", fontSize: 13 }}>Clear All</Text></Pressable>
                </View>
                <ScrollView style={{ maxHeight: 440 }} contentContainerStyle={{ gap: 16, paddingBottom: 8 }}>
                  <Group title="Category">
                    {facets.categoryChoices.map((c) => <Option key={c} label={c} count={facets.categoryCount(c)} selected={query.category === c} onPress={() => patch({ category: c, subcategories: [], specs: {}, specRanges: {}, source: query.source === "subcategory" ? "category" : query.source })} />)}
                    {facets.subcategoryChoices.map((s) => <Option key={s} indent label={s} count={facets.subcategoryCount(s)} selected={query.subcategories.includes(s)} onPress={() => patch({ subcategories: toggle(query.subcategories, s) })} />)}
                  </Group>
                  {facets.brandOptions.length > 0 && (
                    <Group title="Brand / Manufacturer">
                      {facets.brandOptions.map((b) => <Option key={b.brand} label={b.brand} count={b.count} selected={query.brands.includes(b.brand)} onPress={() => patch({ brands: toggle(query.brands, b.brand) })} />)}
                    </Group>
                  )}
                  <Group title={`Price range (${formatMoney(facets.priceBounds.min)} – ${formatMoney(facets.priceBounds.max)})`}>
                    <View style={{ flexDirection: "row", gap: 10 }}>
                      {(["minPrice", "maxPrice"] as const).map((key) => (
                        <View key={key} style={[styles.priceInput, { flex: 1 }]}>
                          <Text style={{ color: colors.muted }}>₹</Text>
                          <TextInput style={{ flex: 1, fontSize: 14, paddingVertical: 8 }} keyboardType="number-pad" placeholder={key === "minPrice" ? "Min" : "Max"} value={query[key] === null ? "" : String(query[key])} onChangeText={(v) => patch({ [key]: v === "" ? null : Number(v.replace(/\D/g, "")) })} />
                        </View>
                      ))}
                    </View>
                  </Group>
                  {facets.availabilityOptions.length > 0 && (
                    <Group title="Availability">
                      {facets.availabilityOptions.map((a) => <Option key={a.label} label={a.label} count={a.count} selected={query.availability.includes(a.label)} onPress={() => patch({ availability: toggle(query.availability, a.label) })} />)}
                    </Group>
                  )}
                </ScrollView>
                <Button label={`Show ${results.length} results`} onPress={() => setSheet(null)} style={{ marginTop: 8 }} />
              </>
            )}
          </Pressable>
        </Pressable>
      </Modal>
    </View>
  );
}

function Group({ title, children }: { title: string; children: React.ReactNode }) {
  return <View style={{ gap: 6 }}><Text style={{ fontSize: 12, fontWeight: "700", letterSpacing: 0.4, color: colors.plum, textTransform: "uppercase" }}>{title}</Text>{children}</View>;
}

function Option({ label, count, selected, onPress, indent }: { label: string; count: number; selected: boolean; onPress: () => void; indent?: boolean }) {
  return (
    <Pressable onPress={onPress} style={[styles.option, indent && { marginLeft: 16 }, selected && { backgroundColor: colors.violetBg, borderColor: "#cad3e7" }]} accessibilityRole="checkbox" accessibilityState={{ checked: selected }}>
      <Feather name={selected ? "check-square" : "square"} size={16} color={selected ? colors.violet : colors.muted} />
      <Text style={{ flex: 1, fontSize: 13, color: colors.ink }}>{label}</Text>
      <Text style={{ fontSize: 11, color: colors.muted }}>{count}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  h1: { fontSize: 32, fontWeight: "700", color: colors.ink, letterSpacing: -1 },
  control: { flexDirection: "row", alignItems: "center", gap: 8, backgroundColor: "#fff", borderRadius: radii.md, borderWidth: 1, borderColor: colors.border, paddingHorizontal: 14, height: 42 },
  controlText: { fontSize: 13, fontWeight: "600", color: colors.ink, flexShrink: 1 },
  count: { minWidth: 18, height: 18, borderRadius: 9, backgroundColor: colors.violet, alignItems: "center", justifyContent: "center", paddingHorizontal: 4 },
  countText: { color: "#fff", fontSize: 10, fontWeight: "700" },
  backdrop: { flex: 1, backgroundColor: "#0c072166", justifyContent: "flex-end" },
  sheet: { backgroundColor: "#fff", borderTopLeftRadius: 22, borderTopRightRadius: 22, padding: 18, paddingBottom: 28, gap: 6 },
  sheetHead: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginBottom: 8 },
  sheetTitle: { fontSize: 18, fontWeight: "700", color: colors.ink },
  row: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", paddingVertical: 13, borderBottomWidth: 1, borderBottomColor: "#eef0f6" },
  option: { flexDirection: "row", alignItems: "center", gap: 10, paddingHorizontal: 10, paddingVertical: 9, borderRadius: 8, borderWidth: 1, borderColor: "transparent" },
  priceInput: { flexDirection: "row", alignItems: "center", gap: 6, borderWidth: 1, borderColor: colors.border, borderRadius: radii.md, paddingHorizontal: 12 },
});
