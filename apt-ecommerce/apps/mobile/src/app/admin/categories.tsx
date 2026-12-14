import { Linking, View } from "react-native";
import { useStoreCatalog } from "@aeroparthub/data";
import { colors } from "@aeroparthub/design-tokens";
import { AdminCard, AdminHeading, AdminScroll, MiniButton } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Empty, Pill } from "@/components/ui";

const STORE_URL = process.env.EXPO_PUBLIC_STORE_URL ?? "http://localhost:3000";

export default function AdminCategories() {
  const { categorySections, isLoading } = useStoreCatalog();
  return (
    <AdminScroll>
      <AdminHeading title="Categories & sub-categories" subtitle={`${categorySections.length} categories shown in the storefront navigation.`} />
      {isLoading ? <Empty icon="loader" title="Loading categories…" /> : categorySections.map((section) => {
        const subs = section.items.filter((i) => i.subcategory);
        return (
          <AdminCard key={section.name} title={section.name} subtitle={section.description}>
            <Text style={{ fontSize: 12, color: colors.muted }}>{section.products.length} products · {subs.length} sub-categories</Text>
            <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 6 }}>
              {subs.slice(0, 8).map((s) => <Pill key={s.key}>{s.label}</Pill>)}
              {subs.length > 8 && <Text style={{ fontSize: 11, color: colors.muted, alignSelf: "center" }}>+{subs.length - 8} more</Text>}
            </View>
            <View style={{ flexDirection: "row" }}><MiniButton label="View in store" icon="external-link" onPress={() => void Linking.openURL(`${STORE_URL}/products?source=category&category=${encodeURIComponent(section.name === "Brushless Motors" ? "Motors" : section.name)}`)} /></View>
          </AdminCard>
        );
      })}
    </AdminScroll>
  );
}
