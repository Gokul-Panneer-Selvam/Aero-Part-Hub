import { Pressable, StyleSheet, View } from "react-native";
import { Text } from "@/components/text";
import { Feather } from "@expo/vector-icons";
import { usePathname, useRouter } from "expo-router";
import { colors } from "@aeroparthub/design-tokens";

/** The round "product guide" launcher from the web app, bottom-right on store screens. */
export function FloatingAssistant() {
  const router = useRouter();
  const pathname = usePathname();
  if (pathname.startsWith("/admin") || pathname === "/login" || pathname === "/assistant") return null;
  const greeting = pathname.startsWith("/products");
  return (
    <View style={styles.wrap} pointerEvents="box-none">
      {greeting && <View style={styles.greeting}><Text style={{ fontSize: 12, color: colors.ink }}>Hi! How can I help you today?</Text></View>}
      <Pressable style={styles.launch} onPress={() => router.push("/assistant")} accessibilityRole="button" accessibilityLabel="Open product guide">
        <Feather name="star" size={22} color="#fff" />
        <View style={styles.dot} />
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { position: "absolute", right: 16, bottom: 20, alignItems: "flex-end", gap: 8 },
  greeting: { backgroundColor: "#fff", borderRadius: 12, borderWidth: 1, borderColor: colors.border, paddingHorizontal: 12, paddingVertical: 8 },
  launch: { width: 56, height: 56, borderRadius: 28, backgroundColor: colors.violet, alignItems: "center", justifyContent: "center", shadowColor: "#0b63f6", shadowOpacity: 0.35, shadowRadius: 12, shadowOffset: { width: 0, height: 6 }, elevation: 8, borderWidth: 3, borderColor: "#ffffff" },
  dot: { position: "absolute", top: 2, right: 2, width: 12, height: 12, borderRadius: 6, backgroundColor: "#3ecf8e", borderWidth: 2, borderColor: "#fff" },
});
