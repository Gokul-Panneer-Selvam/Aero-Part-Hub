import { useEffect, useState } from "react";
import { Image, StyleSheet, View } from "react-native";
import { LinearGradient } from "expo-linear-gradient";
import { useHero, useSaveHero } from "@aeroparthub/data";
import { colors, radii } from "@aeroparthub/design-tokens";
import { useUiStore } from "@aeroparthub/store";
import type { HeroCardTemplate, HeroContent } from "@aeroparthub/types";
import { AdminCard, AdminHeading, AdminInput, AdminScroll, Chips, Field } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Button, Empty } from "@/components/ui";
import { heroImage } from "@/lib/images";

const DESTINATIONS = ["All products", "Deals", "Drones", "Batteries", "Motors", "Chargers"];

export default function HeroContentPage() {
  const showToast = useUiStore((s) => s.showToast);
  const { data: config, isLoading } = useHero();
  const save = useSaveHero();
  const [card, setCard] = useState<HeroContent | null>(null);
  useEffect(() => { if (config && !card) setCard(config.cards[0]); }, [config, card]);

  if (isLoading || !config || !card) return <AdminScroll><Empty icon="loader" title="Loading hero…" /></AdminScroll>;
  const set = (patch: Partial<HeroContent>) => setCard({ ...card, ...patch });
  const publish = () => {
    if (!card.headline.trim() || !card.cta.trim()) return showToast("The hero needs a headline and a button label.");
    save.mutate({ ...config, cards: [card, ...config.cards.slice(1)] }, { onSuccess: () => showToast("Hero content published to the storefront.") });
  };

  return (
    <AdminScroll>
      <AdminHeading title="Hero content" subtitle="The campaign banner at the top of the storefront home page." />
      <AdminCard title="Preview">
        <View style={styles.preview}>
          <Image source={heroImage} style={styles.previewImage} resizeMode="cover" />
          <LinearGradient colors={["#0b1f5c", "#0c0721ed", "#2c135875", "#2c135800"]} locations={[0, 0.34, 0.62, 1]} start={{ x: 0, y: 0.5 }} end={{ x: 1, y: 0.5 }} style={StyleSheet.absoluteFill} />
          <View style={{ padding: 18, gap: 4 }}>
            <Text style={{ color: "#cdd9f6", fontSize: 9, letterSpacing: 1.5, textTransform: "uppercase" }}>{card.eyebrow}</Text>
            <Text style={{ color: "#fff", fontSize: 26, fontWeight: "700", lineHeight: 28 }}>{card.headline}</Text>
            <Text style={{ color: colors.heroAccent, fontSize: 26, fontWeight: "700", lineHeight: 28 }}>{card.accent}</Text>
            <Text style={{ color: "#dfe4f0", fontSize: 11, maxWidth: 230 }}>{card.description}</Text>
            <View style={styles.cta}><Text style={{ color: "#fff", fontWeight: "700", fontSize: 12 }}>{card.cta}</Text></View>
          </View>
        </View>
      </AdminCard>
      <AdminCard title="Edit hero">
        <Field label="Eyebrow"><AdminInput value={card.eyebrow} onChangeText={(v) => set({ eyebrow: v })} /></Field>
        <Field label="Headline"><AdminInput value={card.headline} onChangeText={(v) => set({ headline: v })} /></Field>
        <Field label="Accent line"><AdminInput value={card.accent} onChangeText={(v) => set({ accent: v })} /></Field>
        <Field label="Description"><AdminInput multiline value={card.description} onChangeText={(v) => set({ description: v })} /></Field>
        <Field label="Button label"><AdminInput value={card.cta} onChangeText={(v) => set({ cta: v })} /></Field>
        <Field label="Button destination"><Chips options={DESTINATIONS.map((d) => ({ value: d, label: d }))} value={card.destination} onChange={(v) => set({ destination: v })} /></Field>
        <Field label="Card layout"><Chips options={(["overlay", "split", "centered", "minimal"] as HeroCardTemplate[]).map((t) => ({ value: t, label: t[0].toUpperCase() + t.slice(1) }))} value={card.cardTemplate} onChange={(v) => set({ cardTemplate: v })} /></Field>
        <Button label="Publish hero" icon="check" onPress={publish} disabled={save.isPending} />
      </AdminCard>
    </AdminScroll>
  );
}

const styles = StyleSheet.create({
  preview: { borderRadius: radii.lg, overflow: "hidden", backgroundColor: colors.midnight, minHeight: 210, justifyContent: "center" },
  previewImage: { position: "absolute", top: 0, bottom: 0, right: -30, width: 360 },
  cta: { alignSelf: "flex-start", marginTop: 8, backgroundColor: colors.violet, borderRadius: radii.md, paddingHorizontal: 14, paddingVertical: 8 },
});
