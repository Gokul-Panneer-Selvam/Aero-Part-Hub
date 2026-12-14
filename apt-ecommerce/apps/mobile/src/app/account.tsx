import { useState } from "react";
import { Pressable, StyleSheet, View } from "react-native";
import { Text, TextInput } from "@/components/text";
import { Feather } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { colors, radii } from "@aeroparthub/design-tokens";
import { useAccountStore, useUiStore } from "@aeroparthub/store";
import { Crumbs, PageHeading, StoreScroll } from "@/components/chrome";
import { Button, Card } from "@/components/ui";

export default function Account() {
  const router = useRouter();
  const showToast = useUiStore((s) => s.showToast);
  const { profile, addresses, notificationChannel, updateProfile, setNotificationChannel, removeAddress, setDefaultAddress } = useAccountStore();
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(profile);
  const [pwOpen, setPwOpen] = useState(false);
  const [pw, setPw] = useState({ next: "", confirm: "" });
  const initials = `${profile.firstName.charAt(0)}${profile.lastName.charAt(0)}`.toUpperCase();

  const save = () => { updateProfile(draft); setEditing(false); showToast("Your profile details have been saved."); };
  const savePw = () => {
    if (pw.next.length < 8) return showToast("Choose a password with at least 8 characters.");
    if (pw.next !== pw.confirm) return showToast("The new password entries do not match.");
    setPw({ next: "", confirm: "" }); setPwOpen(false); showToast("Password updated in this preview.");
  };

  return (
    <StoreScroll>
      <Crumbs trail={[{ label: "My Account" }, { label: "My Profile" }]} />
      <PageHeading eyebrow="Your AeroPartHub account" title="My Profile" subtitle="Manage your account details and preferences." />

      <Card style={{ gap: 14 }}>
        <View style={styles.titleRow}><Feather name="user" size={20} color={colors.violet} /><View style={{ flex: 1 }}><Text style={styles.h2}>Personal Information</Text><Text style={styles.sub}>Update your personal details</Text></View>
          {!editing && <Button label="Edit" variant="ghost" onPress={() => { setDraft(profile); setEditing(true); }} style={{ paddingVertical: 8 }} />}</View>
        <View style={{ flexDirection: "row", gap: 14, alignItems: "center" }}>
          <View style={styles.avatar}><Text style={{ color: "#fff", fontSize: 22, fontWeight: "700" }}>{initials}</Text></View>
          {!editing && <View style={{ flex: 1, gap: 2 }}><Text style={{ fontSize: 18, fontWeight: "700", color: colors.ink }}>{profile.firstName} {profile.lastName}</Text><Text style={styles.sub}>✉ {profile.email}</Text><Text style={styles.sub}>☎ {profile.mobile}</Text></View>}
        </View>
        {editing && (
          <View style={{ gap: 10 }}>
            {([["firstName", "First name"], ["lastName", "Last name"], ["email", "Email address"], ["mobile", "Mobile number"], ["alternateContact", "Alternate contact (optional)"]] as const).map(([key, label]) => (
              <View key={key} style={{ gap: 4 }}><Text style={styles.sub}>{label}</Text><TextInput style={styles.input} value={draft[key]} onChangeText={(v) => setDraft({ ...draft, [key]: v })} autoCapitalize="none" /></View>
            ))}
            <View style={{ flexDirection: "row", gap: 10 }}><Button label="Save Changes" onPress={save} style={{ flex: 1 }} /><Button label="Cancel" variant="ghost" onPress={() => setEditing(false)} /></View>
          </View>
        )}
        <Text style={styles.sub}>📅 Member since Jan 2024 · 📍 India</Text>
      </Card>

      <Card style={{ gap: 12 }}>
        <View style={styles.titleRow}><Feather name="map-pin" size={20} color={colors.violet} /><View style={{ flex: 1 }}><Text style={styles.h2}>Saved Addresses</Text><Text style={styles.sub}>Manage your delivery addresses</Text></View></View>
        {addresses.map((a) => (
          <View key={a.id} style={styles.address}>
            <View style={{ flexDirection: "row", justifyContent: "space-between" }}><Text style={{ fontWeight: "700", color: colors.ink }}>{a.type}</Text>{a.isDefault && <Text style={styles.default}>Default</Text>}</View>
            <Text style={{ fontWeight: "700", color: colors.ink }}>{a.recipient}</Text>
            <Text style={styles.sub}>{a.phone}</Text>
            <Text style={{ fontSize: 13, color: colors.ink }}>{a.line1}{a.line2 ? `, ${a.line2}` : ""}, {a.city}, {a.state} {a.postalCode}</Text>
            <View style={{ flexDirection: "row", gap: 16, marginTop: 4 }}>
              {!a.isDefault && <Pressable onPress={() => setDefaultAddress(a.id)} accessibilityRole="button"><Text style={styles.link}>Set as Default</Text></Pressable>}
              <Pressable onPress={() => { removeAddress(a.id); showToast("Saved address removed."); }} accessibilityRole="button"><Text style={[styles.link, { color: colors.dangerText }]}>Delete</Text></Pressable>
            </View>
          </View>
        ))}
      </Card>

      <Card style={{ gap: 10 }}>
        <View style={styles.titleRow}><Feather name="bell" size={20} color={colors.violet} /><View style={{ flex: 1 }}><Text style={styles.h2}>Notification Preferences</Text><Text style={styles.sub}>Choose one preferred channel for account and order updates.</Text></View></View>
        {([["whatsapp", "WhatsApp Updates", `Order and account updates to ${profile.mobile}`], ["email", "Email Updates", `Order and account updates to ${profile.email}`]] as const).map(([key, label, detail]) => (
          <Pressable key={key} onPress={() => setNotificationChannel(key)} style={[styles.pref, notificationChannel === key && { borderColor: colors.violet, backgroundColor: colors.violetBg }]} accessibilityRole="radio" accessibilityState={{ selected: notificationChannel === key }}>
            <Feather name={notificationChannel === key ? "check-circle" : "circle"} size={18} color={notificationChannel === key ? colors.violet : colors.muted} />
            <View style={{ flex: 1 }}><Text style={{ fontWeight: "700", color: colors.ink }}>{label}</Text><Text style={styles.sub}>{detail}</Text></View>
          </Pressable>
        ))}
      </Card>

      <Card style={{ gap: 10 }}>
        <View style={styles.titleRow}><Feather name="shield" size={20} color={colors.violet} /><View style={{ flex: 1 }}><Text style={styles.h2}>Account Security</Text><Text style={styles.sub}>Keep your account safe and secure</Text></View></View>
        {!pwOpen ? <Button label="Change Password" icon="lock" variant="ghost" onPress={() => setPwOpen(true)} /> : (
          <View style={{ gap: 10 }}>
            <TextInput style={styles.input} secureTextEntry placeholder="New password (8+ characters)" value={pw.next} onChangeText={(v) => setPw({ ...pw, next: v })} />
            <TextInput style={styles.input} secureTextEntry placeholder="Confirm new password" value={pw.confirm} onChangeText={(v) => setPw({ ...pw, confirm: v })} />
            <View style={{ flexDirection: "row", gap: 10 }}><Button label="Save Password" onPress={savePw} style={{ flex: 1 }} /><Button label="Cancel" variant="ghost" onPress={() => setPwOpen(false)} /></View>
          </View>
        )}
      </Card>

      <View style={{ gap: 10 }}>
        <Button label="My Orders" icon="package" variant="ghost" onPress={() => router.push("/orders")} />
        <Button label="Log Out" icon="log-out" variant="ghost" onPress={() => { router.push("/login"); showToast("You’ve signed out of this preview."); }} />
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
  default: { fontSize: 10, fontWeight: "700", color: colors.violet, backgroundColor: colors.violetBg, paddingHorizontal: 8, paddingVertical: 2, borderRadius: 10, overflow: "hidden" },
  link: { fontSize: 12, fontWeight: "700", color: colors.violet },
  pref: { flexDirection: "row", gap: 12, alignItems: "center", borderWidth: 1, borderColor: colors.border, borderRadius: radii.md, padding: 12 },
});
