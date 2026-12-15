import { useState } from "react";
import { Pressable, StyleSheet, View } from "react-native";
import { Text, TextInput } from "@/components/text";
import { Feather } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { useQueryClient } from "@tanstack/react-query";
import type { AddressInput } from "@aeroparthub/api-client";
import { useAddressMutations, useAddresses, useApi, useChangePassword, useCustomerSession, useProfile, useUpdateProfile } from "@aeroparthub/data";
import { colors, radii } from "@aeroparthub/design-tokens";
import { useUiStore } from "@aeroparthub/store";
import { errorMessage } from "@aeroparthub/utils";
import { Crumbs, PageHeading, StoreScroll } from "@/components/chrome";
import { Button, Card, Empty } from "@/components/ui";

const blankAddress: AddressInput = { recipient: "", phone: "", line1: "", line2: "", city: "", state: "", postalCode: "", type: "home", isDefault: false };

export default function Account() {
  const router = useRouter();
  const api = useApi();
  const qc = useQueryClient();
  const showToast = useUiStore((s) => s.showToast);
  const { data: session } = useCustomerSession();
  const { data: profile, isLoading } = useProfile(!!session);
  const { data: addresses = [] } = useAddresses(!!profile);
  const { add, update, remove } = useAddressMutations();
  const updateProfile = useUpdateProfile();
  const changePassword = useChangePassword();

  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState({ fullName: "", phone: "", alternatePhone: "" });
  const [editingAddrId, setEditingAddrId] = useState<string | "new" | null>(null);
  const [addrDraft, setAddrDraft] = useState<AddressInput>(blankAddress);
  const [pwOpen, setPwOpen] = useState(false);
  const [pw, setPw] = useState({ current: "", next: "", confirm: "" });

  if (session === null || (!isLoading && !profile)) {
    return (
      <StoreScroll>
        <Crumbs trail={[{ label: "My Account" }]} />
        <Empty icon="user" title="Sign in to see your account." hint="Manage your email profile, delivery addresses, and orders." action={<Button label="Sign in or create account" onPress={() => router.push("/login")} />} />
      </StoreScroll>
    );
  }
  if (isLoading || !profile) {
    return <StoreScroll><Empty icon="loader" title="Loading your account…" /></StoreScroll>;
  }

  const initials = profile.fullName.split(/\s+/).map((w) => w.charAt(0)).slice(0, 2).join("").toUpperCase() || "A";
  const memberSince = new Date(profile.memberSince).toLocaleDateString("en-IN", { month: "short", year: "numeric" });

  const startEditProfile = () => {
    setDraft({ fullName: profile.fullName, phone: profile.phone ?? "", alternatePhone: profile.alternatePhone ?? "" });
    setEditing(true);
  };
  const saveProfile = () => {
    updateProfile.mutate(
      { fullName: draft.fullName.trim(), phone: draft.phone.trim() || null, alternatePhone: draft.alternatePhone.trim() || null },
      { onSuccess: () => { setEditing(false); showToast("Your profile details have been saved."); }, onError: (e) => showToast(errorMessage(e)) },
    );
  };

  const startAddress = (a?: (typeof addresses)[number]) => {
    setAddrDraft(
      a
        ? { recipient: a.recipient, phone: a.phone, line1: a.line1, line2: a.line2 ?? "", city: a.city, state: a.state, postalCode: a.postalCode, type: a.type as AddressInput["type"], isDefault: a.isDefault }
        : { ...blankAddress, isDefault: addresses.length === 0 },
    );
    setEditingAddrId(a?.id ?? "new");
  };
  const saveAddress = () => {
    if (!addrDraft.recipient.trim() || !addrDraft.line1.trim() || !addrDraft.city.trim() || !addrDraft.postalCode.trim()) {
      return showToast("Complete recipient, street address, city, and postal code.");
    }
    const body = { ...addrDraft, line2: addrDraft.line2 || undefined };
    const onDone = (msg: string) => () => { setEditingAddrId(null); showToast(msg); };
    if (editingAddrId === "new") add.mutate(body, { onSuccess: onDone("Address added to your account."), onError: (e) => showToast(errorMessage(e)) });
    else if (editingAddrId) update.mutate({ id: editingAddrId, patch: body }, { onSuccess: onDone("Address updated."), onError: (e) => showToast(errorMessage(e)) });
  };

  const savePw = () => {
    if (pw.next.length < 8) return showToast("Choose a password with at least 8 characters.");
    if (pw.next !== pw.confirm) return showToast("The new password entries do not match.");
    changePassword.mutate(
      { current: profile.hasPassword ? pw.current : null, next: pw.next },
      { onSuccess: () => { setPw({ current: "", next: "", confirm: "" }); setPwOpen(false); showToast("Password updated."); }, onError: (e) => showToast(errorMessage(e)) },
    );
  };

  const logout = async () => {
    await api.auth.logout();
    qc.clear();
    router.replace("/");
    showToast("You have signed out.");
  };

  return (
    <StoreScroll>
      <Crumbs trail={[{ label: "My Account" }, { label: "My Profile" }]} />
      <PageHeading eyebrow="Your AeroPartHub account" title="My Profile" subtitle="Manage your email account details and delivery addresses." />

      <Card style={{ gap: 14 }}>
        <View style={styles.titleRow}>
          <Feather name="user" size={20} color={colors.violet} />
          <View style={{ flex: 1 }}><Text style={styles.h2}>Personal Information</Text><Text style={styles.sub}>Signed in via email</Text></View>
          {!editing && <Button label="Edit" variant="ghost" onPress={startEditProfile} style={{ paddingVertical: 8 }} />}
        </View>
        <View style={{ flexDirection: "row", gap: 14, alignItems: "center" }}>
          <View style={styles.avatar}><Text style={{ color: "#fff", fontSize: 22, fontWeight: "700" }}>{initials}</Text></View>
          {!editing && (
            <View style={{ flex: 1, gap: 2 }}>
              <Text style={{ fontSize: 18, fontWeight: "700", color: colors.ink }}>{profile.fullName}</Text>
              <Text style={styles.sub}>✉ {profile.email}</Text>
              {profile.phone ? <Text style={styles.sub}>☎ {profile.phone}</Text> : null}
            </View>
          )}
        </View>
        {editing && (
          <View style={{ gap: 10 }}>
            <View style={{ gap: 4 }}><Text style={styles.sub}>Full name</Text><TextInput style={styles.input} value={draft.fullName} onChangeText={(v) => setDraft({ ...draft, fullName: v })} /></View>
            <View style={{ gap: 4 }}><Text style={styles.sub}>Delivery phone (optional)</Text><TextInput style={styles.input} value={draft.phone} onChangeText={(v) => setDraft({ ...draft, phone: v })} keyboardType="phone-pad" /></View>
            <View style={{ gap: 4 }}><Text style={styles.sub}>Alternate contact (optional)</Text><TextInput style={styles.input} value={draft.alternatePhone} onChangeText={(v) => setDraft({ ...draft, alternatePhone: v })} /></View>
            <View style={{ flexDirection: "row", gap: 10 }}><Button label="Save Changes" onPress={saveProfile} style={{ flex: 1 }} /><Button label="Cancel" variant="ghost" onPress={() => setEditing(false)} /></View>
          </View>
        )}
        <Text style={styles.sub}>📅 Member since {memberSince} · 📍 India</Text>
      </Card>

      <Card style={{ gap: 12 }}>
        <View style={styles.titleRow}>
          <Feather name="map-pin" size={20} color={colors.violet} />
          <View style={{ flex: 1 }}><Text style={styles.h2}>Saved Addresses</Text><Text style={styles.sub}>Manage your delivery addresses</Text></View>
          <Button label="Add" variant="ghost" onPress={() => startAddress()} style={{ paddingVertical: 8 }} />
        </View>
        {editingAddrId !== null && (
          <View style={[styles.address, { gap: 8 }]}>
            <Text style={{ fontWeight: "700", color: colors.ink }}>{editingAddrId === "new" ? "New delivery address" : "Edit address"}</Text>
            {([["recipient", "Recipient name"], ["phone", "Phone number"], ["line1", "Address line 1"], ["line2", "Address line 2 (optional)"], ["city", "City"], ["state", "State"], ["postalCode", "Postal code"]] as const).map(([k, label]) => (
              <TextInput key={k} style={styles.input} placeholder={label} value={String(addrDraft[k] ?? "")} onChangeText={(v) => setAddrDraft({ ...addrDraft, [k]: v })} />
            ))}
            <View style={{ flexDirection: "row", gap: 6, flexWrap: "wrap" }}>
              {(["home", "office", "warehouse", "other"] as const).map((t) => (
                <Pressable key={t} onPress={() => setAddrDraft({ ...addrDraft, type: t })} style={[styles.typeChip, addrDraft.type === t && { borderColor: colors.violet, backgroundColor: colors.violetBg }]}>
                  <Text style={{ fontSize: 11, fontWeight: "700", color: addrDraft.type === t ? colors.violet : colors.ink, textTransform: "capitalize" }}>{t}</Text>
                </Pressable>
              ))}
            </View>
            <View style={{ flexDirection: "row", gap: 10 }}><Button label="Save Address" onPress={saveAddress} style={{ flex: 1 }} /><Button label="Cancel" variant="ghost" onPress={() => setEditingAddrId(null)} /></View>
          </View>
        )}
        {addresses.map((a) => (
          <View key={a.id} style={styles.address}>
            <View style={{ flexDirection: "row", justifyContent: "space-between" }}><Text style={{ fontWeight: "700", color: colors.ink, textTransform: "capitalize" }}>{a.type}</Text>{a.isDefault && <Text style={styles.default}>Default</Text>}</View>
            <Text style={{ fontWeight: "700", color: colors.ink }}>{a.recipient}</Text>
            <Text style={styles.sub}>{a.phone}</Text>
            <Text style={{ fontSize: 13, color: colors.ink }}>{a.line1}{a.line2 ? `, ${a.line2}` : ""}, {a.city}, {a.state} {a.postalCode}</Text>
            <View style={{ flexDirection: "row", gap: 16, marginTop: 4 }}>
              <Pressable onPress={() => startAddress(a)} accessibilityRole="button"><Text style={styles.link}>Edit</Text></Pressable>
              {!a.isDefault && <Pressable onPress={() => update.mutate({ id: a.id, patch: { isDefault: true } }, { onSuccess: () => showToast("Default address updated.") })} accessibilityRole="button"><Text style={styles.link}>Set as Default</Text></Pressable>}
              <Pressable onPress={() => remove.mutate(a.id, { onSuccess: () => showToast("Saved address removed.") })} accessibilityRole="button"><Text style={[styles.link, { color: colors.dangerText }]}>Delete</Text></Pressable>
            </View>
          </View>
        ))}
      </Card>

      <Card style={{ gap: 10 }}>
        <View style={styles.titleRow}><Feather name="shield" size={20} color={colors.violet} /><View style={{ flex: 1 }}><Text style={styles.h2}>Account Security</Text><Text style={styles.sub}>Keep your account safe and secure</Text></View></View>
        {!pwOpen ? <Button label="Change Password" icon="lock" variant="ghost" onPress={() => setPwOpen(true)} /> : (
          <View style={{ gap: 10 }}>
            {profile.hasPassword && <TextInput style={styles.input} secureTextEntry placeholder="Current password" value={pw.current} onChangeText={(v) => setPw({ ...pw, current: v })} />}
            <TextInput style={styles.input} secureTextEntry placeholder="New password (8+ characters)" value={pw.next} onChangeText={(v) => setPw({ ...pw, next: v })} />
            <TextInput style={styles.input} secureTextEntry placeholder="Confirm new password" value={pw.confirm} onChangeText={(v) => setPw({ ...pw, confirm: v })} />
            <View style={{ flexDirection: "row", gap: 10 }}><Button label="Save Password" onPress={savePw} style={{ flex: 1 }} /><Button label="Cancel" variant="ghost" onPress={() => setPwOpen(false)} /></View>
          </View>
        )}
      </Card>

      <View style={{ gap: 10 }}>
        <Button label="My Orders" icon="package" variant="ghost" onPress={() => router.push("/orders")} />
        <Button label="Log Out" icon="log-out" variant="ghost" onPress={logout} />
      </View>
    </StoreScroll>
  );
}

const styles = StyleSheet.create({
  titleRow: { flexDirection: "row", gap: 12, alignItems: "center" },
  h2: { fontSize: 17, fontWeight: "700", color: colors.ink },
  sub: { fontSize: 12, color: colors.muted },
  avatar: { width: 64, height: 64, borderRadius: 32, backgroundColor: colors.violet, alignItems: "center", justifyContent: "center" },
  input: { borderWidth: 1, borderColor: colors.border, borderRadius: radii.md, paddingHorizontal: 12, height: 44, fontSize: 14, color: colors.ink, backgroundColor: "#fff" },
  address: { borderWidth: 1, borderColor: colors.border, borderRadius: radii.md, padding: 12, gap: 2, backgroundColor: colors.surfaceTint },
  typeChip: { paddingHorizontal: 10, paddingVertical: 5, borderRadius: radii.pill, borderWidth: 1, borderColor: colors.border, backgroundColor: "#fff" },
  default: { fontSize: 10, fontWeight: "700", color: colors.violet, backgroundColor: colors.violetBg, paddingHorizontal: 8, paddingVertical: 2, borderRadius: 10, overflow: "hidden" },
  link: { fontSize: 12, fontWeight: "700", color: colors.violet },
});
