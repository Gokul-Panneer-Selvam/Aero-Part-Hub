import { useState } from "react";
import { Image, KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, View } from "react-native";
import { Text, TextInput } from "@/components/text";
import { useRouter } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { useQueryClient } from "@tanstack/react-query";
import { useApi } from "@aeroparthub/data";
import { colors, radii, spacing } from "@aeroparthub/design-tokens";
import { useUiStore } from "@aeroparthub/store";
import { errorMessage } from "@aeroparthub/utils";
import { Button, text } from "@/components/ui";
import { logoImage } from "@/lib/images";

type Mode = "signin" | "signup" | "otp" | "forgot";

/** Customer email-only sign-in, OTP verification signup, passwordless email login, and password reset. */
export default function Login() {
  const router = useRouter();
  const api = useApi();
  const qc = useQueryClient();
  const showToast = useUiStore((s) => s.showToast);

  const [mode, setMode] = useState<Mode>("signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [challengeId, setChallengeId] = useState("");
  const [otp, setOtp] = useState("");
  const [regToken, setRegToken] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [resetSent, setResetSent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const finishAuth = async (msg: string) => {
    await qc.invalidateQueries();
    showToast(msg);
    if (router.canGoBack()) router.back();
    else router.replace("/");
  };

  const resetFlow = (nextMode: Mode) => {
    setMode(nextMode);
    setChallengeId("");
    setOtp("");
    setRegToken("");
    setResetToken("");
    setResetSent(false);
    setError("");
  };

  const submitSignIn = async () => {
    if (!email.trim() || password.length < 6) return setError("Enter your email address and password.");
    setBusy(true); setError("");
    try {
      await api.auth.login(email.trim(), password, true);
      await finishAuth("Welcome back to AeroPartHub.");
    } catch (e) { setError(errorMessage(e)); } finally { setBusy(false); }
  };

  const sendOtp = async (kind: "signup" | "otp") => {
    if (!email.trim().includes("@")) return setError("Enter a valid email address.");
    setBusy(true); setError("");
    try {
      const ch = kind === "signup"
        ? await api.auth.startRegistration(email.trim())
        : await api.auth.startLoginOtp(email.trim(), true);
      setChallengeId(ch.challengeId);
      showToast(`Verification code sent to ${ch.maskedRecipient}.`);
    } catch (e) { setError(errorMessage(e)); } finally { setBusy(false); }
  };

  const verifyCode = async () => {
    if (!challengeId || otp.trim().length < 4) return setError("Enter the verification code from your email.");
    setBusy(true); setError("");
    try {
      const res = await api.auth.verifyOtp(challengeId, otp.trim());
      if (res.kind === "signedIn") {
        await finishAuth("Signed in to AeroPartHub.");
      } else {
        setRegToken(res.registrationToken);
      }
    } catch (e) { setError(errorMessage(e)); } finally { setBusy(false); }
  };

  const finishSignup = async () => {
    if (!fullName.trim() || password.length < 8) return setError("Enter your full name and a password of 8+ characters.");
    setBusy(true); setError("");
    try {
      await api.auth.completeRegistration({ registrationToken: regToken, fullName: fullName.trim(), password, remember: true });
      await finishAuth("Account created and signed in.");
    } catch (e) { setError(errorMessage(e)); } finally { setBusy(false); }
  };

  const sendForgot = async () => {
    if (!email.trim().includes("@")) return setError("Enter your account email address.");
    setBusy(true); setError("");
    try {
      await api.auth.forgotPassword(email.trim());
      setResetSent(true);
      showToast("Reset instructions sent to your email.");
    } catch (e) { setError(errorMessage(e)); } finally { setBusy(false); }
  };

  const submitReset = async () => {
    if (!resetToken.trim() || password.length < 8) return setError("Enter your reset token and an 8+ character password.");
    setBusy(true); setError("");
    try {
      await api.auth.resetPassword(resetToken.trim(), password);
      showToast("Password updated. Sign in with your new password.");
      resetFlow("signin");
    } catch (e) { setError(errorMessage(e)); } finally { setBusy(false); }
  };

  return (
    <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : undefined} style={{ flex: 1 }}>
      <StatusBar style="dark" />
      <ScrollView contentContainerStyle={styles.wrap} keyboardShouldPersistTaps="handled">
        <Image source={logoImage} style={{ width: 120, height: 60, alignSelf: "center" }} resizeMode="contain" />
        <Text style={[text.h1, { textAlign: "center" }]}>
          {mode === "signup" ? "Create your account" : mode === "forgot" ? "Reset password" : "Good to have you back."}
        </Text>
        <Text style={[text.muted, { textAlign: "center" }]}>
          {mode === "signup" ? "Register using your email address and verify with a one-time code." : mode === "otp" ? "We'll send a one-time sign-in code to your email." : mode === "forgot" ? "Recover access with a reset code sent to your email." : "Sign in with your email to access your orders, saved addresses, and cart."}
        </Text>

        <View style={styles.tabs}>
          {([["signin", "Sign in"], ["signup", "Create account"], ["otp", "Email OTP"]] as const).map(([m, label]) => (
            <Pressable key={m} onPress={() => resetFlow(m)} style={[styles.tab, mode === m && styles.tabActive]}>
              <Text style={[styles.tabText, mode === m && { color: "#fff" }]}>{label}</Text>
            </Pressable>
          ))}
        </View>

        <TextInput style={styles.input} placeholder="Email address" keyboardType="email-address" autoCapitalize="none" value={email} onChangeText={setEmail} editable={!challengeId && !regToken && !resetSent} />

        {mode === "signin" && (
          <>
            <TextInput style={styles.input} placeholder="Password" secureTextEntry value={password} onChangeText={setPassword} />
            {error ? <Text style={styles.err}>{error}</Text> : null}
            <Button label={busy ? "Signing in…" : "Sign in"} onPress={submitSignIn} disabled={busy} />
            <Pressable onPress={() => resetFlow("forgot")} style={{ alignSelf: "center", padding: 4 }}>
              <Text style={styles.link}>Forgot password?</Text>
            </Pressable>
          </>
        )}

        {(mode === "signup" || mode === "otp") && !regToken && (
          <>
            {!challengeId ? (
              <>
                {error ? <Text style={styles.err}>{error}</Text> : null}
                <Button label={busy ? "Sending code…" : "Send email verification code"} onPress={() => sendOtp(mode)} disabled={busy} />
              </>
            ) : (
              <>
                <TextInput style={styles.input} placeholder="6-digit email code" keyboardType="number-pad" value={otp} onChangeText={setOtp} />
                {error ? <Text style={styles.err}>{error}</Text> : null}
                <Button label={busy ? "Verifying…" : "Verify email code"} onPress={verifyCode} disabled={busy} />
                <Pressable onPress={() => sendOtp(mode)} style={{ alignSelf: "center", padding: 4 }}>
                  <Text style={styles.link}>Resend code</Text>
                </Pressable>
              </>
            )}
          </>
        )}

        {mode === "signup" && !!regToken && (
          <>
            <TextInput style={styles.input} placeholder="Full name" value={fullName} onChangeText={setFullName} />
            <TextInput style={styles.input} placeholder="Create password (8+ characters)" secureTextEntry value={password} onChangeText={setPassword} />
            {error ? <Text style={styles.err}>{error}</Text> : null}
            <Button label={busy ? "Creating account…" : "Complete signup"} onPress={finishSignup} disabled={busy} />
          </>
        )}

        {mode === "forgot" && (
          <>
            {!resetSent ? (
              <>
                {error ? <Text style={styles.err}>{error}</Text> : null}
                <Button label={busy ? "Sending…" : "Send reset instructions"} onPress={sendForgot} disabled={busy} />
              </>
            ) : (
              <>
                <TextInput style={styles.input} placeholder="Reset token from email" value={resetToken} onChangeText={setResetToken} autoCapitalize="none" />
                <TextInput style={styles.input} placeholder="New password (8+ characters)" secureTextEntry value={password} onChangeText={setPassword} />
                {error ? <Text style={styles.err}>{error}</Text> : null}
                <Button label={busy ? "Updating…" : "Update password"} onPress={submitReset} disabled={busy} />
              </>
            )}
            <Pressable onPress={() => resetFlow("signin")} style={{ alignSelf: "center", padding: 4 }}>
              <Text style={styles.link}>Back to password sign in</Text>
            </Pressable>
          </>
        )}

        <Button label="Admin console login" icon="shield" variant="ghost" onPress={() => router.replace("/admin/login")} />
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  wrap: { flexGrow: 1, padding: spacing.xl, gap: spacing.md, justifyContent: "center" },
  tabs: { flexDirection: "row", gap: 6, backgroundColor: colors.surfaceTint, padding: 4, borderRadius: radii.md, borderWidth: 1, borderColor: colors.border },
  tab: { flex: 1, paddingVertical: 8, borderRadius: radii.sm, alignItems: "center" },
  tabActive: { backgroundColor: colors.violet },
  tabText: { fontSize: 12, fontWeight: "700", color: colors.ink },
  input: { backgroundColor: "#fff", borderWidth: 1, borderColor: colors.border, borderRadius: radii.md, paddingHorizontal: 14, height: 46, fontSize: 14, color: colors.ink },
  err: { color: colors.dangerText, fontSize: 12 },
  link: { color: colors.violet, fontWeight: "700", fontSize: 12 },
});
