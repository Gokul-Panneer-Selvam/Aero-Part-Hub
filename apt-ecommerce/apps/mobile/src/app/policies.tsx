import { useState } from "react";
import { Pressable, StyleSheet, View } from "react-native";
import { Text } from "@/components/text";
import { useLocalSearchParams, useRouter } from "expo-router";
import { POLICIES } from "@aeroparthub/mock-data";
import { colors, radii } from "@aeroparthub/design-tokens";
import { Crumbs, PageHeading, StoreScroll } from "@/components/chrome";
import { Button, Card } from "@/components/ui";

export default function Policies() {
  const router = useRouter();
  const { tab } = useLocalSearchParams<{ tab?: string }>();
  const [active, setActive] = useState(tab && tab in POLICIES ? tab : "DGCA");
  const policy = POLICIES[active];
  return (
    <StoreScroll>
      <Crumbs trail={[{ label: "Policies & compliance" }]} />
      <PageHeading title="Policies & compliance" subtitle="Clear guidance for responsible flying, privacy, delivery, and replacements." />
      <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>
        {Object.keys(POLICIES).map((key) => (
          <Pressable key={key} onPress={() => setActive(key)} style={[styles.tab, key === active && styles.tabActive]} accessibilityRole="tab" accessibilityState={{ selected: key === active }}>
            <Text style={{ fontSize: 12, fontWeight: "700", color: key === active ? "#fff" : colors.ink }}>{key === "DGCA" ? "Drone / DGCA" : key}</Text>
          </Pressable>
        ))}
      </View>
      <Card style={{ gap: 10 }}>
        <Text style={styles.eyebrow}>AeroPartHub guide</Text>
        <Text style={styles.h1}>{policy.title}</Text>
        <Text style={{ fontSize: 14, color: colors.muted, lineHeight: 21 }}>{policy.summary}</Text>
        {policy.details.map((d, i) => (
          <View key={d} style={{ flexDirection: "row", gap: 12, paddingVertical: 6 }}>
            <Text style={{ fontWeight: "700", color: colors.violet }}>{String(i + 1).padStart(2, "0")}</Text>
            <Text style={{ flex: 1, fontSize: 13, color: colors.ink, lineHeight: 19 }}>{d}</Text>
          </View>
        ))}
        <Text style={{ fontSize: 11, color: colors.muted }}>Last updated · 30 October 2026 · Reviewed by AeroPartHub support</Text>
      </Card>
      <Card style={{ gap: 10 }}>
        <Text style={{ fontSize: 17, fontWeight: "700", color: colors.ink }}>Need help understanding a policy?</Text>
        <Text style={{ fontSize: 13, color: colors.muted }}>Our support team can clarify the store process. For legal or regulatory requirements, always consult the latest official guidance.</Text>
        <Button label="Ask the product guide" icon="arrow-right" onPress={() => router.push("/assistant")} />
      </Card>
    </StoreScroll>
  );
}

const styles = StyleSheet.create({
  tab: { paddingVertical: 9, paddingHorizontal: 14, borderRadius: radii.pill, borderWidth: 1, borderColor: colors.border, backgroundColor: "#fff" },
  tabActive: { backgroundColor: colors.violet, borderColor: colors.violet },
  eyebrow: { fontSize: 10, fontWeight: "700", letterSpacing: 1.4, color: colors.violet, textTransform: "uppercase" },
  h1: { fontSize: 26, fontWeight: "700", color: colors.ink, letterSpacing: -0.6 },
});
