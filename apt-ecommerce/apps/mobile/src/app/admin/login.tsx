import { useState } from "react";
import { Image, KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, View } from "react-native";
import { Feather } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useAdminSignIn } from "@aeroparthub/data";
import { colors, radii, spacing } from "@aeroparthub/design-tokens";
import { useAdminStore } from "@aeroparthub/store";
import { ADMIN_ROLES, adminLoginSchema, type AdminRole } from "@aeroparthub/types";
import { Text, TextInput } from "@/components/text";
import { Button, Card } from "@/components/ui";
import { logoImage } from "@/lib/images";

/** Same card as the web admin sign-in: logo, eyebrow, title, fields, role select, demo notice. */
export default function AdminLogin() {
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const signIn = useAdminStore((s) => s.signIn);
  const mutation = useAdminSignIn();
  const [email, setEmail] = useState("admin@aeroparthub.co");
  const [password, setPassword] = useState("admin123");
  const [role, setRole] = useState<AdminRole>("Owner/Admin");
  const [error, setError] = useState("");

  const submit = () => {
    const parsed = adminLoginSchema.safeParse({ email, password });
    if (!parsed.success) return setError("Enter a valid staff email and a password of at least 6 characters.");
    setError("");
    mutation.mutate({ ...parsed.data, role }, { onSuccess: signIn, onError: (e) => setError(e.message) });
  };

  return (
    <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : undefined} style={{ flex: 1, backgroundColor: colors.mist }}>
      <StatusBar style="dark" />
      <ScrollView contentContainerStyle={{ padding: spacing.lg, paddingTop: insets.top + spacing.xl, paddingBottom: 40, gap: spacing.lg }} keyboardShouldPersistTaps="handled">
        <Card style={{ gap: spacing.md, padding: spacing.xl }}>
          <Image source={logoImage} style={{ width: 96, height: 54 }} resizeMode="contain" />
          <Text style={styles.eyebrow}>Staff console</Text>
          <Text style={styles.h1}>Sign in to AeroPartHub Admin</Text>
          <Text style={{ fontSize: 13, color: colors.muted }}>Manage products, stock, orders, quotes and support.</Text>
          <View style={{ gap: 4 }}><Text style={styles.label}>Staff email</Text><TextInput style={styles.input} value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" /></View>
          <View style={{ gap: 4 }}><Text style={styles.label}>Password</Text><TextInput style={styles.input} value={password} onChangeText={setPassword} secureTextEntry /></View>
          <View style={{ gap: 6 }}>
            <Text style={styles.label}>Workspace role</Text>
            <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>
              {ADMIN_ROLES.map((r) => (
                <Pressable key={r} onPress={() => setRole(r)} style={[styles.chip, role === r && styles.chipActive]} accessibilityRole="radio" accessibilityState={{ selected: role === r }}>
                  <Text style={{ fontSize: 12, fontWeight: "600", color: role === r ? "#fff" : colors.ink }}>{r}</Text>
                </Pressable>
              ))}
            </View>
          </View>
          {error ? <Text style={{ color: colors.dangerText, fontSize: 12 }} accessibilityRole="alert">{error}</Text> : null}
          <Button label={mutation.isPending ? "Signing in…" : "Sign in"} onPress={submit} disabled={mutation.isPending} />
          <View style={styles.notice}><Feather name="shield" size={14} color={colors.violet} /><Text style={{ flex: 1, fontSize: 12, color: colors.plum, lineHeight: 18 }}>Demo mode: use any @aeroparthub.co email with password <Text style={{ fontWeight: "700" }}>admin123</Text>. The role you pick decides which pages you see.</Text></View>
        </Card>
        <Button label="Back to the store" variant="ghost" onPress={() => router.replace("/")} />
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  eyebrow: { fontSize: 10, fontWeight: "700", letterSpacing: 1.4, color: colors.violet, textTransform: "uppercase" },
  h1: { fontSize: 26, fontWeight: "700", color: colors.ink, letterSpacing: -0.6, lineHeight: 30 },
  label: { fontSize: 12, fontWeight: "600", color: colors.plum },
  input: { backgroundColor: "#fff", borderWidth: 1, borderColor: colors.border, borderRadius: radii.md, paddingHorizontal: 14, height: 46, fontSize: 14, color: colors.ink },
  chip: { paddingVertical: 8, paddingHorizontal: 12, borderRadius: radii.pill, borderWidth: 1, borderColor: colors.border, backgroundColor: "#fff" },
  chipActive: { backgroundColor: colors.violet, borderColor: colors.violet },
  notice: { flexDirection: "row", gap: 10, alignItems: "center", backgroundColor: colors.violetBg, borderRadius: radii.md, padding: 12 },
});
