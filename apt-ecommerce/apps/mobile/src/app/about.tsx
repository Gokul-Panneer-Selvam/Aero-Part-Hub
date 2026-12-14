import { Image, Linking, Pressable, ScrollView, StyleSheet, View } from "react-native";
import { Text } from "@/components/text";
import { Feather } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { SALES_EMAIL, STORE_TAGLINE } from "@aeroparthub/mock-data";
import { colors, radii, spacing } from "@aeroparthub/design-tokens";
import { useUiStore } from "@aeroparthub/store";
import { DEALS_CATEGORY } from "@aeroparthub/utils";
import { categoryParams } from "@/components/chrome";
import { logoImage } from "@/lib/images";

/**
 * "About" — everything the web footer shows (the mobile app has no footer), reached from the profile menu
 * in the home header: app links, Shop / Support / Company links, payments, sales contact, social, copyright.
 */
export default function About() {
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const showToast = useUiStore((s) => s.showToast);
  const go = (href: string) => router.push(href as never);

  const sections: { title: string; links: { label: string; onPress: () => void }[] }[] = [
    { title: "Shop", links: [
      { label: "All categories", onPress: () => go("/categories") },
      { label: "Deals", onPress: () => router.push(categoryParams(DEALS_CATEGORY)) },
      { label: "Popular products", onPress: () => router.push({ pathname: "/products", params: { source: "popular" } }) },
      { label: "Bulk orders", onPress: () => go("/quotes") },
    ] },
    { title: "Support", links: [
      { label: "Product guide", onPress: () => go("/assistant") },
      { label: "Track order", onPress: () => go("/orders") },
      { label: "Help & support", onPress: () => go("/help") },
      { label: "Shipping & returns", onPress: () => router.push({ pathname: "/policies", params: { tab: "Shipping" } }) },
    ] },
    { title: "Company", links: [
      { label: "About AeroPartHub", onPress: () => void Linking.openURL("https://aeroparthub.co/") },
      { label: "Privacy policy", onPress: () => router.push({ pathname: "/policies", params: { tab: "Privacy" } }) },
      { label: "Terms & conditions", onPress: () => router.push({ pathname: "/policies", params: { tab: "DGCA" } }) },
      { label: "Contact us", onPress: () => router.push({ pathname: "/help", params: { section: "contact" } }) },
    ] },
  ];

  return (
    <View style={{ flex: 1, backgroundColor: "#0f1b36" }}>
      <StatusBar style="light" />
      <View style={[styles.bar, { paddingTop: insets.top + 8 }]}>
        <Pressable onPress={() => router.back()} hitSlop={10} accessibilityRole="button" accessibilityLabel="Back"><Feather name="arrow-left" size={22} color="#fff" /></Pressable>
        <Text style={styles.barTitle}>About AeroPartHub</Text>
      </View>
      <ScrollView contentContainerStyle={{ padding: spacing.xl, gap: 26, paddingBottom: 60 }}>
        <View style={{ gap: 8 }}>
          <Image source={logoImage} style={{ width: 130, height: 70, tintColor: "#ffffff" }} resizeMode="contain" />
          <Text style={{ color: "#d0d9ef", fontSize: 14 }}>{STORE_TAGLINE}</Text>
        </View>

        <View style={{ gap: 10 }}>
          <Text style={styles.heading}>Get the AeroPartHub app</Text>
          <View style={{ flexDirection: "row", gap: 10 }}>
            {([["Google Play", "play", "https://example.com/aeroparthub-demo/google-play"], ["App Store", "smartphone", "https://example.com/aeroparthub-demo/app-store"]] as const).map(([label, icon, url]) => (
              <Pressable key={label} style={styles.badge} onPress={() => void Linking.openURL(url)} accessibilityRole="link" accessibilityLabel={`Open mock ${label} listing`}>
                <Feather name={icon} size={22} color="#fff" />
                <View><Text style={{ fontSize: 8, color: "#b5c0d9", letterSpacing: 0.5 }}>MOCK STORE LINK</Text><Text style={{ fontSize: 14, fontWeight: "700", color: "#fff" }}>{label}</Text></View>
              </Pressable>
            ))}
          </View>
        </View>

        {sections.map((section) => (
          <View key={section.title} style={{ gap: 4 }}>
            <Text style={styles.heading}>{section.title}</Text>
            {section.links.map((link) => (
              <Pressable key={link.label} onPress={link.onPress} style={styles.link} accessibilityRole="link">
                <Text style={styles.linkText}>{link.label}</Text><Feather name="chevron-right" size={15} color="#8493b8" />
              </Pressable>
            ))}
          </View>
        ))}

        <View style={{ gap: 8 }}>
          <Text style={styles.heading}>Secure payments</Text>
          <View style={styles.marks}><Text style={{ color: "#fff", fontWeight: "700", letterSpacing: 1 }}>VISA  ·  UPI  ·  RuPay</Text></View>
          <Text style={{ color: "#b5c0d9", fontSize: 12 }}>Protected checkout for every build.</Text>
        </View>

        <View style={styles.sales}>
          <View style={{ flex: 1, gap: 2 }}><Text style={{ color: "#fff", fontWeight: "700" }}>Sales team</Text><Text style={{ color: "#b5c0d9", fontSize: 12 }}>Bulk orders, product availability, and custom requests</Text></View>
          <Pressable onPress={() => void Linking.openURL(`mailto:${SALES_EMAIL}`)} style={styles.mail} accessibilityRole="link" accessibilityLabel={`Email ${SALES_EMAIL}`}><Feather name="mail" size={14} color="#fff" /><Text style={{ color: "#fff", fontSize: 12, fontWeight: "600" }}>{SALES_EMAIL}</Text></Pressable>
        </View>

        <View style={{ gap: 14 }}>
          <View style={{ flexDirection: "row", gap: 12 }}>
            {(["instagram", "youtube", "linkedin", "facebook"] as const).map((name) => (
              <Pressable key={name} style={styles.social} onPress={() => showToast(`${name[0].toUpperCase()}${name.slice(1)} link is not configured in this prototype.`)} accessibilityRole="button" accessibilityLabel={`${name} · demo link not configured`}>
                <Feather name={name} size={17} color="#fff" />
              </Pressable>
            ))}
          </View>
          <Text style={{ color: "#8493b8", fontSize: 12 }}>© 2026 AeroPartHub. All rights reserved.</Text>
        </View>
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  bar: { flexDirection: "row", alignItems: "center", gap: 14, paddingHorizontal: spacing.xl, paddingBottom: 12, borderBottomWidth: 1, borderBottomColor: "#ffffff1a" },
  barTitle: { color: "#fff", fontSize: 18, fontWeight: "700" },
  heading: { color: "#fff", fontSize: 16, fontWeight: "700", marginBottom: 4 },
  link: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", paddingVertical: 11, borderBottomWidth: 1, borderBottomColor: "#ffffff14" },
  linkText: { color: "#d0d9ef", fontSize: 14 },
  badge: { flex: 1, flexDirection: "row", alignItems: "center", gap: 10, backgroundColor: "#0b1f5c", borderWidth: 1, borderColor: "#ffffff30", borderRadius: radii.md, paddingHorizontal: 12, paddingVertical: 10 },
  marks: { alignSelf: "flex-start", backgroundColor: "#ffffff14", borderRadius: radii.md, paddingHorizontal: 14, paddingVertical: 10 },
  sales: { flexDirection: "row", gap: 12, alignItems: "center", flexWrap: "wrap", backgroundColor: "#ffffff0f", borderRadius: radii.lg, padding: 14, borderWidth: 1, borderColor: "#ffffff1f" },
  mail: { flexDirection: "row", alignItems: "center", gap: 6, backgroundColor: colors.violet, borderRadius: radii.md, paddingHorizontal: 12, paddingVertical: 9 },
  social: { width: 42, height: 42, borderRadius: 21, borderWidth: 1, borderColor: "#ffffff35", alignItems: "center", justifyContent: "center" },
});
