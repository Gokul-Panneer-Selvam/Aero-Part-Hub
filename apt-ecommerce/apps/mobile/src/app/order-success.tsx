import { StyleSheet, View } from "react-native";
import { Text } from "@/components/text";
import { Feather } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { colors } from "@aeroparthub/design-tokens";
import { useAccountStore, useCheckoutStore } from "@aeroparthub/store";
import { formatMoney } from "@aeroparthub/utils";
import { StoreScroll } from "@/components/chrome";
import { Button, Card } from "@/components/ui";

export default function OrderSuccess() {
  const router = useRouter();
  const order = useCheckoutStore((s) => s.placedOrder);
  const profile = useAccountStore((s) => s.profile);
  const a = order?.shippingAddress;
  const row = (label: string, value: string) => <View style={styles.row}><Text style={{ fontSize: 13, color: colors.muted }}>{label}</Text><Text style={{ fontSize: 13, fontWeight: "700", color: colors.ink, flexShrink: 1, textAlign: "right" }}>{value}</Text></View>;

  return (
    <StoreScroll>
      <View style={{ alignItems: "center", gap: 10, paddingTop: 12 }}>
        <View style={styles.mark}><Feather name="check" size={28} color="#fff" /></View>
        <Text style={styles.eyebrow}>Order placed</Text>
        <Text style={styles.h1}>You&apos;re all set for takeoff.</Text>
        <Text style={{ fontSize: 13, color: colors.muted, textAlign: "center", lineHeight: 20 }}>Your payment was approved by the mock provider. We’ve sent your receipt and delivery updates to <Text style={{ fontWeight: "700", color: colors.ink }}>{order?.email ?? profile.email}</Text>.</Text>
      </View>
      <Card style={{ gap: 10 }}>
        {row("Order reference", order?.reference ?? "—")}
        {row("Payment", `${order?.method ?? "—"} · confirmed`)}
        {row("Delivery", a ? `${a.city}, ${a.state} ${a.postalCode}` : "Delivery in 3–5 business days")}
        {row("Total paid", order ? formatMoney(order.total) : "—")}
      </Card>
      <Button label="Track your order" icon="truck" onPress={() => router.replace(order ? `/orders/${order.reference}` : "/orders")} />
      <Button label="Back to the workshop" variant="ghost" onPress={() => router.replace("/")} />
    </StoreScroll>
  );
}

const styles = StyleSheet.create({
  mark: { width: 64, height: 64, borderRadius: 32, backgroundColor: colors.success, alignItems: "center", justifyContent: "center" },
  eyebrow: { fontSize: 10, fontWeight: "700", letterSpacing: 1.4, color: colors.violet, textTransform: "uppercase" },
  h1: { fontSize: 30, fontWeight: "700", color: colors.ink, letterSpacing: -0.8, textAlign: "center" },
  row: { flexDirection: "row", justifyContent: "space-between", gap: 12 },
});
