import { useEffect, useRef, useState, type ComponentRef } from "react";
import { Image, KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, View } from "react-native";
import { Text, TextInput } from "@/components/text";
import { Feather } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { useAssistantChat } from "@aeroparthub/data";
import { colors, radii, spacing } from "@aeroparthub/design-tokens";
import { formatPaise } from "@aeroparthub/types";
import { mediaSource } from "@/lib/images";

/** Live streaming product guide backed by Bedrock + pgvector SSE with hydrated product cards. */
export default function Assistant() {
  const router = useRouter();
  const { chat, isLoading, send, handoff } = useAssistantChat();
  const [draft, setDraft] = useState("");
  const list = useRef<ComponentRef<typeof ScrollView> | null>(null);
  const lines = chat?.lines ?? [];
  useEffect(() => { setTimeout(() => list.current?.scrollToEnd({ animated: true }), 50); }, [lines]);

  const submit = () => {
    const q = draft.trim();
    if (!q || send.isPending) return;
    setDraft("");
    send.mutate(q);
  };

  return (
    <KeyboardAvoidingView style={{ flex: 1, backgroundColor: "#fff" }} behavior={Platform.OS === "ios" ? "padding" : undefined}>
      <StatusBar style="light" />
      <View style={styles.head}>
        <View style={styles.avatar}><Feather name="star" size={17} color="#fff" /></View>
        <View style={{ flex: 1 }}><Text style={{ color: "#fff", fontWeight: "700" }}>AeroPartHub product guide</Text><Text style={{ color: "#c6d5fa", fontSize: 11 }}>AI build guide · streams answers & part cards</Text></View>
        <Pressable onPress={() => handoff.mutate()} disabled={handoff.isPending || chat?.status === "handed_off"} hitSlop={8} style={{ paddingHorizontal: 8 }} accessibilityRole="button" accessibilityLabel="Talk to support team">
          <Text style={{ color: "#c6d5fa", fontSize: 11, fontWeight: "700" }}>{chat?.status === "handed_off" ? "Sent to team" : "Ask human"}</Text>
        </Pressable>
        <Pressable onPress={() => router.back()} hitSlop={10} accessibilityRole="button" accessibilityLabel="Close product guide"><Feather name="x" size={22} color="#fff" /></Pressable>
      </View>
      <ScrollView ref={list} contentContainerStyle={{ padding: spacing.lg, gap: 10 }}>
        {isLoading && <Text style={{ color: colors.muted, fontSize: 13 }}>Connecting to product guide…</Text>}
        {lines.map((m) => (
          <View key={m.id} style={[styles.bubble, m.role === "user" ? styles.user : m.role === "system" ? styles.sys : styles.bot]}>
            <Text style={{ fontSize: 14, lineHeight: 20, color: m.role === "user" ? "#fff" : colors.ink }}>
              {m.streaming && !m.text ? "Searching specifications and matching parts…" : m.text}
            </Text>
            {(m.products ?? []).map((p) => {
              const thumb = mediaSource(p.primaryImage?.url);
              return (
                <Pressable key={p.id} style={styles.product} onPress={() => router.replace(`/product/${p.slug || p.id}`)} accessibilityRole="button" accessibilityLabel={`Open ${p.name} product details`}>
                  <View style={styles.productThumb}>
                    {thumb ? <Image source={thumb} style={{ width: "86%", height: "86%" }} resizeMode="contain" /> : <Feather name="package" size={16} color={colors.violet} />}
                  </View>
                  <View style={{ flex: 1 }}>
                    <Text style={{ fontSize: 13, fontWeight: "700", color: colors.ink }} numberOfLines={2}>{p.name}</Text>
                    <Text style={{ fontSize: 11, color: colors.muted }}>{formatPaise(p.price.sellingPaise)} · {p.availability.state.replace(/_/g, " ")}</Text>
                  </View>
                  <Feather name="arrow-up-right" size={14} color={colors.violet} />
                </Pressable>
              );
            })}
          </View>
        ))}
      </ScrollView>
      <View style={styles.form}>
        <TextInput style={styles.input} value={draft} onChangeText={setDraft} placeholder="Ask about a drone build, motor, or battery..." onSubmitEditing={submit} returnKeyType="send" />
        <Pressable style={[styles.sendBtn, send.isPending && { opacity: 0.6 }]} onPress={submit} disabled={send.isPending} accessibilityRole="button" accessibilityLabel="Send message"><Feather name="send" size={16} color="#fff" /></Pressable>
      </View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  head: { flexDirection: "row", alignItems: "center", gap: 12, backgroundColor: colors.plum, paddingHorizontal: spacing.lg, paddingTop: 18, paddingBottom: 14 },
  avatar: { width: 38, height: 38, borderRadius: 19, backgroundColor: colors.violet, alignItems: "center", justifyContent: "center" },
  bubble: { maxWidth: "88%", borderRadius: 16, padding: 12, gap: 8 },
  bot: { alignSelf: "flex-start", backgroundColor: colors.violetBg },
  sys: { alignSelf: "center", backgroundColor: colors.surfaceTint, borderWidth: 1, borderColor: colors.border },
  user: { alignSelf: "flex-end", backgroundColor: colors.violet },
  product: { flexDirection: "row", alignItems: "center", gap: 10, backgroundColor: "#fff", borderRadius: radii.md, borderWidth: 1, borderColor: colors.border, padding: 8 },
  productThumb: { width: 42, height: 42, borderRadius: 8, backgroundColor: "#eef2fc", alignItems: "center", justifyContent: "center" },
  form: { flexDirection: "row", gap: 8, padding: spacing.md, borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: "#fff" },
  input: { flex: 1, height: 44, borderRadius: radii.md, borderWidth: 1, borderColor: colors.border, paddingHorizontal: 14, fontSize: 14, color: colors.ink },
  sendBtn: { width: 44, height: 44, borderRadius: radii.md, backgroundColor: colors.violet, alignItems: "center", justifyContent: "center" },
});
