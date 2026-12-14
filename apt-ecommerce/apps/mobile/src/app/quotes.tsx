import { useState } from "react";
import { Pressable, StyleSheet, View } from "react-native";
import { Text, TextInput } from "@/components/text";
import { Feather } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { useStoreCatalog, useSubmitQuote } from "@aeroparthub/data";
import { colors, radii } from "@aeroparthub/design-tokens";
import { useUiStore } from "@aeroparthub/store";
import { Crumbs, PageHeading, StoreScroll } from "@/components/chrome";
import { Button, Card } from "@/components/ui";

const TIMELINES = ["Within 2 weeks", "Within 1 month", "Within 3 months", "Flexible"];

export default function Quotes() {
  const router = useRouter();
  const showToast = useUiStore((s) => s.showToast);
  const { products } = useStoreCatalog();
  const submit = useSubmitQuote();
  const [form, setForm] = useState({ company: "", contact: "", phone: "", email: "", gstin: "", product: "", quantity: "", timeline: "", notes: "" });
  const [reference, setReference] = useState<string | null>(null);
  const set = (key: keyof typeof form) => (value: string) => setForm((f) => ({ ...f, [key]: value }));

  const send = () => {
    if (!form.company || !form.contact || !form.phone || !form.email || !Number(form.quantity) || !form.timeline) return showToast("Fill in the required fields to send your request.");
    submit.mutate({ ...form, quantity: Number(form.quantity), deliveryLocation: "" }, { onSuccess: (q) => { setReference(q.id); showToast("Your quote request is ready for the build desk."); } });
  };

  return (
    <StoreScroll>
      <Crumbs trail={[{ label: "Bulk & custom quote" }]} />
      <PageHeading title="Let's spec it together." subtitle="Tell our builders what you need. We’ll get back with a clear, no-pressure quote." />
      <Card style={{ gap: 12 }}>
        <Text style={{ fontSize: 17, fontWeight: "700", color: colors.ink }}>Request a bulk or custom-build quote</Text>
        <Text style={{ fontSize: 12, color: colors.muted }}>Usually replies within 1 business day</Text>
        {reference ? (
          <View style={{ alignItems: "center", gap: 10, paddingVertical: 12 }}>
            <View style={styles.tick}><Feather name="check" size={22} color="#fff" /></View>
            <Text style={{ fontSize: 20, fontWeight: "700", color: colors.ink, textAlign: "center" }}>Request received · {reference}</Text>
            <Text style={{ fontSize: 13, color: colors.muted, textAlign: "center" }}>We’ve sent an acknowledgement to your email. A AeroPartHub builder will follow up with compatibility notes and a clear quote.</Text>
            <Button label="Back to the workshop" onPress={() => router.replace("/")} />
          </View>
        ) : (
          <>
            {([["company", "Company name", "Company or organisation"], ["contact", "Contact person", "Full name"], ["phone", "Phone number", "+91"], ["email", "Email address", "you@example.com"], ["gstin", "GSTIN (optional)", "15 characters"], ["quantity", "Required quantity", "e.g. 24"]] as const).map(([key, label, ph]) => (
              <View key={key} style={{ gap: 4 }}>
                <Text style={styles.label}>{label}</Text>
                <TextInput style={styles.input} placeholder={ph} value={form[key]} onChangeText={set(key)} autoCapitalize={key === "email" ? "none" : "sentences"} keyboardType={key === "quantity" ? "number-pad" : key === "phone" ? "phone-pad" : key === "email" ? "email-address" : "default"} maxLength={key === "gstin" ? 15 : undefined} />
              </View>
            ))}
            <Text style={styles.label}>Product or build</Text>
            <View style={styles.chips}>{[...products.slice(0, 6).map((p) => p.name), "Custom drone build"].map((n) => <Chip key={n} label={n} active={form.product === n} onPress={() => set("product")(n)} />)}</View>
            <Text style={styles.label}>Delivery timeline</Text>
            <View style={styles.chips}>{TIMELINES.map((t) => <Chip key={t} label={t} active={form.timeline === t} onPress={() => set("timeline")(t)} />)}</View>
            <Text style={styles.label}>Project notes</Text>
            <TextInput style={[styles.input, { height: 96, paddingTop: 12, textAlignVertical: "top" }]} multiline placeholder="Use case, compatibility questions, preferred delivery location..." value={form.notes} onChangeText={set("notes")} />
            <Button label={submit.isPending ? "Sending…" : "Send quote request"} icon="arrow-right" onPress={send} disabled={submit.isPending} />
            <Text style={{ fontSize: 11, color: colors.muted }}>No commitment. Your request will be shared with our quote team.</Text>
          </>
        )}
      </Card>
      <Card style={{ gap: 12 }}>
        <Text style={{ fontSize: 17, fontWeight: "700", color: colors.ink }}>Buying for a team?</Text>
        {([["award", "Volume pricing", "Quantity-based tiers appear on eligible gear."], ["cpu", "Compatibility help", "We’ll check components against your build."], ["file-text", "GST-ready invoices", "Add a valid GSTIN at checkout."]] as const).map(([icon, t, s]) => (
          <View key={t} style={{ flexDirection: "row", gap: 12 }}><Feather name={icon} size={17} color={colors.violet} /><View style={{ flex: 1 }}><Text style={{ fontWeight: "700", color: colors.ink }}>{t}</Text><Text style={{ fontSize: 12, color: colors.muted }}>{s}</Text></View></View>
        ))}
      </Card>
    </StoreScroll>
  );
}

function Chip({ label, active, onPress }: { label: string; active: boolean; onPress: () => void }) {
  return <Pressable onPress={onPress} style={[styles.chip, active && styles.chipActive]} accessibilityRole="radio" accessibilityState={{ selected: active }}><Text style={{ fontSize: 12, fontWeight: "600", color: active ? "#fff" : colors.ink }}>{label}</Text></Pressable>;
}

const styles = StyleSheet.create({
  label: { fontSize: 12, fontWeight: "600", color: colors.plum },
  input: { borderWidth: 1, borderColor: colors.border, borderRadius: radii.md, paddingHorizontal: 12, height: 44, fontSize: 14, color: colors.ink, backgroundColor: "#fff" },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  chip: { paddingVertical: 8, paddingHorizontal: 12, borderRadius: radii.pill, borderWidth: 1, borderColor: colors.border, backgroundColor: "#fff" },
  chipActive: { backgroundColor: colors.violet, borderColor: colors.violet },
  tick: { width: 52, height: 52, borderRadius: 26, backgroundColor: colors.success, alignItems: "center", justifyContent: "center" },
});
