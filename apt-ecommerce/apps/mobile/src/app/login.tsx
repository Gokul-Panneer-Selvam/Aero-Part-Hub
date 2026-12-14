import { useState } from "react";
import { Image, KeyboardAvoidingView, Platform, StyleSheet, View } from "react-native";
import { Text, TextInput } from "@/components/text";
import { useRouter } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { colors, radii, spacing } from "@aeroparthub/design-tokens";
import { loginInputSchema } from "@aeroparthub/types";
import { useUiStore } from "@aeroparthub/store";
import { Button, text } from "@/components/ui";
import { logoImage } from "@/lib/images";

/** Mock sign-in: validates with the shared Zod schema, then returns to the app. Real auth plugs in later. */
export default function Login() {
  const router = useRouter();
  const showToast = useUiStore((s) => s.showToast);
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  const submit = () => {
    const result = loginInputSchema.safeParse({ identifier, password });
    if (!result.success) return setError("Enter your email or mobile number and a password of at least 6 characters.");
    setError("");
    showToast("Signed in to this preview.");
    router.back();
  };

  return (
    <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : undefined} style={{ flex: 1, padding: spacing.xl, gap: spacing.lg, justifyContent: "center" }}>
      <StatusBar style="dark" />
      <Image source={logoImage} style={{ width: 120, height: 60, alignSelf: "center" }} resizeMode="contain" />
      <Text style={[text.h1, { textAlign: "center" }]}>Good to have you back.</Text>
      <Text style={[text.muted, { textAlign: "center" }]}>Sign in to keep your cart, orders, and favourite builds together.</Text>
      <TextInput style={styles.input} placeholder="Email or mobile number" autoCapitalize="none" value={identifier} onChangeText={setIdentifier} />
      <TextInput style={styles.input} placeholder="Password" secureTextEntry value={password} onChangeText={setPassword} />
      {error ? <Text style={{ color: colors.dangerText, fontSize: 12 }}>{error}</Text> : null}
      <Button label="Sign in" onPress={submit} />
      <Button label="Admin login" icon="shield" variant="ghost" onPress={() => router.replace("/admin/login")} />
      <Text style={[text.muted, { textAlign: "center" }]}>Demo mode — any email or mobile number and a password of 6+ characters works.</Text>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  input: { backgroundColor: "#fff", borderWidth: 1, borderColor: colors.border, borderRadius: radii.md, paddingHorizontal: 14, height: 46, fontSize: 14 },
});
