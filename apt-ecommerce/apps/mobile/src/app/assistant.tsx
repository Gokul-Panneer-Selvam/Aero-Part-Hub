import { useEffect, useRef, useState, type ComponentRef } from "react";
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, View } from "react-native";
import { Text, TextInput } from "@/components/text";
import { Feather } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { useStoreCatalog } from "@aeroparthub/data";
import { colors, radii, spacing } from "@aeroparthub/design-tokens";
import { useAssistantStore } from "@aeroparthub/store";
import { formatMoney, getAvailability } from "@aeroparthub/utils";

/** "Zep" product guide — same conversation store and mock responder as the web floating assistant. */
export default function Assistant() {
  const router = useRouter();
  const { products } = useStoreCatalog();
  const messages = useAssistantStore((s) => s.messages);
  const send = useAssistantStore((s) => s.send);
  const [draft, setDraft] = useState("");
  const list = useRef<ComponentRef<typeof ScrollView> | null>(null);
  useEffect(() => { setTimeout(() => list.current?.scrollToEnd({ animated: true }), 50); }, [messages]);

  return (
    <KeyboardAvoidingView style={{ flex: 1, backgroundColor: "#fff" }} behavior={Platform.OS === "ios" ? "padding" : undefined}>
      <StatusBar style="light" />
      <View style={styles.head}>
        <View style={styles.avatar}><Feather name="star" size={17} color="#fff" /></View>
        <View style={{ flex: 1 }}><Text style={{ color: "#fff", fontWeight: "700" }}>AeroPartHub product guide</Text><Text style={{ color: "#c6d5fa", fontSize: 11 }}>Usually replies right away</Text></View>
        <Pressable onPress={() => router.back()} hitSlop={10} accessibilityRole="button" accessibilityLabel="Close product guide"><Feather name="x" size={22} color="#fff" /></Pressable>
      </View>
      <ScrollView ref={list} contentContainerStyle={{ padding: spacing.lg, gap: 10 }}>
        {messages.map((m, i) => {
          const recommended = (m.productIds ?? []).map((id) => products.find((p) => p.id === id)).filter((p): p is NonNullable<typeof p> => !!p);
          return (
            <View key={i} style={[styles.bubble, m.role === "user" ? styles.user : styles.bot]}>
              <Text style={{ fontSize: 14, lineHeight: 20, color: m.role === "user" ? "#fff" : colors.ink }}>{m.text}</Text>
              {recommended.map((p) => (
                <Pressable key={p.id} style={styles.product} onPress={() => router.replace(`/product/${p.id}`)} accessibilityRole="button" accessibilityLabel={`Open ${p.name} product details`}>
                  <Feather name="package" size={15} color={colors.violet} />
                  <View style={{ flex: 1 }}><Text style={{ fontSize: 13, fontWeight: "700", color: colors.ink }} numberOfLines={2}>{p.name}</Text><Text style={{ fontSize: 11, color: colors.muted }}>{formatMoney(p.price)} · {getAvailability(p)}</Text></View>
                  <Feather name="arrow-up-right" size={14} color={colors.violet} />
                </Pressable>
              ))}
            </View>
          );
        })}
      </ScrollView>
      <View style={styles.form}>
        <TextInput style={styles.input} value={draft} onChangeText={setDraft} placeholder="Ask about a product or part..." onSubmitEditing={() => { send(draft, products); setDraft(""); }} returnKeyType="send" />
        <Pressable style={styles.sendBtn} onPress={() => { send(draft, products); setDraft(""); }} accessibilityRole="button" accessibilityLabel="Send message"><Feather name="send" size={16} color="#fff" /></Pressable>
      </View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  head: { flexDirection: "row", alignItems: "center", gap: 12, backgroundColor: colors.plum, paddingHorizontal: spacing.lg, paddingTop: 18, paddingBottom: 14 },
  avatar: { width: 38, height: 38, borderRadius: 19, backgroundColor: colors.violet, alignItems: "center", justifyContent: "center" },
  bubble: { maxWidth: "88%", borderRadius: 16, padding: 12, gap: 8 },
  bot: { alignSelf: "flex-start", backgroundColor: colors.violetBg },
  user: { alignSelf: "flex-end", backgroundColor: colors.violet },
  product: { flexDirection: "row", alignItems: "center", gap: 10, backgroundColor: "#fff", borderRadius: radii.md, borderWidth: 1, borderColor: colors.border, padding: 10 },
  form: { flexDirection: "row", gap: 8, padding: spacing.md, borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: "#fff" },
  input: { flex: 1, height: 44, borderRadius: radii.md, borderWidth: 1, borderColor: colors.border, paddingHorizontal: 14, fontSize: 14, color: colors.ink },
  sendBtn: { width: 44, height: 44, borderRadius: radii.md, backgroundColor: colors.violet, alignItems: "center", justifyContent: "center" },
});
