import { Image, Linking, StyleSheet, View } from "react-native";
import { Text } from "@/components/text";
import { Feather } from "@expo/vector-icons";
import { useLocalSearchParams, useRouter } from "expo-router";
import { useOrders, useRaiseSupportTicket, useStoreCatalog, useSupportTickets } from "@aeroparthub/data";
import { colors } from "@aeroparthub/design-tokens";
import { SUPPORT_EMAIL } from "@aeroparthub/mock-data";
import { useAccountStore, useCheckoutStore, useUiStore } from "@aeroparthub/store";
import { formatMoney, getOrderLines } from "@aeroparthub/utils";
import { Crumbs, PageHeading, StoreScroll } from "@/components/chrome";
import { Button, Card, Empty, Pill } from "@/components/ui";
import { productImage } from "@/lib/images";

export default function OrderDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const showToast = useUiStore((s) => s.showToast);
  const { products } = useStoreCatalog();
  const { data: orders = [], isLoading } = useOrders();
  const { data: tickets = [] } = useSupportTickets();
  const raise = useRaiseSupportTicket();
  const placed = useCheckoutStore((s) => s.placedOrder);
  const addresses = useAccountStore((s) => s.addresses);
  const order = orders.find((o) => o.id === id);

  if (isLoading) return <StoreScroll><Empty icon="loader" title="Loading your order…" /></StoreScroll>;
  if (!order) return <StoreScroll><Empty icon="package" title={`We couldn’t find order ${id}`} hint="It may belong to another account." action={<Button label="Back to your orders" onPress={() => router.replace("/orders")} />} /></StoreScroll>;

  const lines = getOrderLines(order, products);
  const qty = lines.reduce((s, l) => s + l.quantity, 0);
  const fallback = addresses.find((a) => a.isDefault) ?? addresses[0];
  const shipping = placed?.reference === order.id ? placed.shippingAddress : fallback;
  const ticket = tickets.find((t) => t.orderId === order.id);
  const status = order.status.toLowerCase();
  const progress = status.includes("delivered") ? 3 : status.includes("transit") ? 2 : status.includes("processing") ? 1 : 0;
  const steps = [
    { title: "Order confirmed", detail: order.date, done: true },
    { title: "Packed at AeroPartHub", detail: progress >= 1 ? "Prepared by the workshop team" : "Preparation begins shortly", done: progress >= 1 },
    { title: "Picked up by carrier", detail: order.track === "Label pending" ? "Tracking number pending" : order.track, done: progress >= 2 },
    { title: progress >= 3 ? "Delivered" : "In transit", detail: progress >= 3 ? "Delivered successfully" : "Estimated delivery · 3–6 business days", done: progress >= 3 },
  ];
  const paymentState = order.payment.toLowerCase().includes("razorpay") ? "Paid" : "Payment pending";

  return (
    <StoreScroll>
      <Crumbs trail={[{ label: "Orders & tracking", href: "/orders" }, { label: order.id }]} />
      <PageHeading title={`Order ${order.id}`} subtitle={`Placed ${order.date} · View items, payment, delivery, and support.`} />
      <Button label="All orders" icon="chevron-left" variant="ghost" onPress={() => router.replace("/orders")} style={{ alignSelf: "flex-start" }} />

      <Card style={{ gap: 12 }}>
        <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
          <View><Text style={styles.h2}>Items in this order</Text><Text style={styles.sub}>{lines.length} {lines.length === 1 ? "product" : "products"} · {qty} {qty === 1 ? "item" : "items"}</Text></View>
          <Pill>{order.status}</Pill>
        </View>
        {lines.map((l) => (
          <View key={l.key} style={{ flexDirection: "row", gap: 12, alignItems: "center" }}>
            <View style={styles.thumb}>{l.product ? <Image source={productImage(l.product)} style={{ width: "80%", height: "80%" }} resizeMode="contain" /> : <Feather name="package" size={24} color={colors.muted} />}</View>
            <View style={{ flex: 1, gap: 2 }}><Text style={{ fontWeight: "700", color: colors.ink, fontSize: 13 }} numberOfLines={2}>{l.name}</Text><Text style={styles.sub}>{l.product ? `${l.product.sku} · ${l.product.category}` : "AeroPartHub product"}</Text><Text style={styles.sub}>Quantity · {l.quantity}</Text></View>
            <Text style={{ fontWeight: "700", color: colors.ink }}>{l.product ? formatMoney(l.product.price * l.quantity) : lines.length === 1 ? formatMoney(order.total) : "—"}</Text>
          </View>
        ))}
        <View style={styles.total}><Text style={{ color: colors.muted }}>Order total</Text><Text style={{ fontSize: 18, fontWeight: "700", color: colors.ink }}>{formatMoney(order.total)}</Text></View>
      </Card>

      <Card style={{ gap: 12 }}>
        <View><Text style={styles.h2}>Track order</Text><Text style={styles.sub}>Current status · {order.status}</Text></View>
        <View style={styles.trackId}><Feather name="truck" size={16} color={colors.violet} /><View><Text style={{ fontWeight: "700", color: colors.ink, fontSize: 13 }}>{order.track === "Label pending" ? "Tracking will appear at dispatch" : order.track}</Text><Text style={styles.sub}>{order.track === "Label pending" ? "Carrier details are not available yet" : "Carrier reference"}</Text></View></View>
        {steps.map((s) => (
          <View key={s.title} style={{ flexDirection: "row", gap: 12 }}>
            <View style={[styles.dot, s.done && { backgroundColor: colors.success }]}><Feather name={s.done ? "check" : "truck"} size={10} color="#fff" /></View>
            <View><Text style={{ fontWeight: "700", color: s.done ? colors.ink : colors.muted }}>{s.title}</Text><Text style={styles.sub}>{s.detail}</Text></View>
          </View>
        ))}
      </Card>

      <Card style={{ gap: 8 }}>
        <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}><Text style={styles.h2}>Payment</Text><Pill>{paymentState}</Pill></View>
        <View><Text style={styles.sub}>Payment method</Text><Text style={styles.val}>{order.payment}</Text></View>
        <View><Text style={styles.sub}>Order reference</Text><Text style={styles.val}>{order.id}</Text></View>
        {shipping && <View style={{ marginTop: 6 }}><Text style={styles.sub}>Delivery address</Text><Text style={styles.val}>{shipping.recipient}</Text><Text style={styles.sub}>{shipping.line1}{shipping.line2 ? `, ${shipping.line2}` : ""}, {shipping.city}, {shipping.state} {shipping.postalCode}</Text></View>}
      </Card>

      <Card style={{ gap: 10 }}>
        <View><Text style={styles.h2}>Need support?</Text><Text style={styles.sub}>We’re here to help with this order.</Text></View>
        {ticket ? (
          <View style={{ gap: 4 }}><Text style={{ fontWeight: "700", color: colors.ink }}>Support request raised</Text><Text style={styles.sub}>Request {ticket.id} is linked to order {ticket.orderId}. The support team will call shortly.</Text><Text style={{ color: colors.violet, fontWeight: "700" }} onPress={() => void Linking.openURL(`mailto:${SUPPORT_EMAIL}`)}>{SUPPORT_EMAIL}</Text></View>
        ) : (
          <>
            <Button label="Contact order support" icon="arrow-right" onPress={() => raise.mutate(order.id, { onSuccess: (t) => showToast(`Ticket ${t.id} raised. Our team will call shortly.`) })} />
            <Text style={styles.sub}>Prefer email? <Text style={{ color: colors.violet, fontWeight: "700" }} onPress={() => void Linking.openURL(`mailto:${SUPPORT_EMAIL}`)}>{SUPPORT_EMAIL}</Text></Text>
          </>
        )}
      </Card>
    </StoreScroll>
  );
}

const styles = StyleSheet.create({
  h2: { fontSize: 17, fontWeight: "700", color: colors.ink },
  sub: { fontSize: 12, color: colors.muted },
  val: { fontSize: 13, fontWeight: "700", color: colors.ink },
  thumb: { width: 58, height: 58, borderRadius: 12, backgroundColor: "#e8edf9", alignItems: "center", justifyContent: "center" },
  total: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", borderTopWidth: 1, borderTopColor: colors.border, paddingTop: 12 },
  trackId: { flexDirection: "row", gap: 10, alignItems: "center", backgroundColor: colors.surfaceTint, borderRadius: 10, padding: 12 },
  dot: { width: 20, height: 20, borderRadius: 10, backgroundColor: colors.border, alignItems: "center", justifyContent: "center", marginTop: 1 },
});
