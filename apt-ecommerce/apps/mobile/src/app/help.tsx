import { Linking, StyleSheet, View } from "react-native";
import { Text } from "@/components/text";
import { Feather } from "@expo/vector-icons";
import { useLocalSearchParams, useRouter } from "expo-router";
import { SALES_EMAIL, SUPPORT_EMAIL } from "@aeroparthub/mock-data";
import { colors } from "@aeroparthub/design-tokens";
import { Crumbs, PageHeading, StoreScroll } from "@/components/chrome";
import { Button, Card } from "@/components/ui";

/** Help & support (default) and Contact AeroPartHub (`?section=contact`). */
export default function Help() {
  const router = useRouter();
  const { section } = useLocalSearchParams<{ section?: string }>();
  const contact = section === "contact";
  const email = contact ? SALES_EMAIL : SUPPORT_EMAIL;
  return (
    <StoreScroll>
      <Crumbs trail={[{ label: contact ? "Contact AeroPartHub" : "Help & support" }]} />
      <PageHeading title={contact ? "Contact AeroPartHub" : "Contact AeroPartHub support"} subtitle={contact ? "For sales enquiries, product availability, or business orders, contact our sales team." : "Need a person? Reach the support team directly, or raise order-specific help from your order details."} />
      <Card style={{ gap: 12 }}>
        <View style={styles.icon}><Feather name={contact ? "mail" : "life-buoy"} size={22} color={colors.violet} /></View>
        <Text style={styles.eyebrow}>{contact ? "Sales team" : "AeroPartHub support"}</Text>
        <Text style={styles.h2}>{contact ? "We’re ready to help." : "We’re here to help."}</Text>
        <Text style={{ fontSize: 13, color: colors.muted, lineHeight: 20 }}>
          {contact ? "Share what you’re looking for and our sales team will get back to you. For an order issue, use Help & support so we can connect your request to the right order." : "For order questions, open Orders & tracking and choose Contact order support. Our team will create a ticket and call you shortly."}
        </Text>
        <Text style={{ color: colors.violet, fontWeight: "700" }} onPress={() => void Linking.openURL(`mailto:${email}`)} accessibilityRole="link">{email}</Text>
        <Button label={contact ? "Request a business quote" : "Go to your orders"} icon="arrow-right" onPress={() => router.push(contact ? "/quotes" : "/orders")} />
      </Card>
    </StoreScroll>
  );
}

const styles = StyleSheet.create({
  icon: { width: 48, height: 48, borderRadius: 14, backgroundColor: colors.violetBg, alignItems: "center", justifyContent: "center" },
  eyebrow: { fontSize: 10, fontWeight: "700", letterSpacing: 1.4, color: colors.violet, textTransform: "uppercase" },
  h2: { fontSize: 22, fontWeight: "700", color: colors.ink },
});
