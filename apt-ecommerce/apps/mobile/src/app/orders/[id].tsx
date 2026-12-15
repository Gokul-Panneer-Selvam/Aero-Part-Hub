import { useState } from "react";
import { Image, Linking, Modal, StyleSheet, View } from "react-native";
import { Text, TextInput } from "@/components/text";
import { Feather } from "@expo/vector-icons";
import { useLocalSearchParams, useRouter } from "expo-router";
import { useApi, useCancelOrder, useMyOrder, useRaiseOrderTicket, useStoreConfig } from "@aeroparthub/data";
import { colors, radii } from "@aeroparthub/design-tokens";
import { formatPaise } from "@aeroparthub/types";
import { useUiStore } from "@aeroparthub/store";
import { errorMessage } from "@aeroparthub/utils";
import { Crumbs, PageHeading, StoreScroll } from "@/components/chrome";
import { Button, Card, Empty, Pill } from "@/components/ui";
import { mediaSource } from "@/lib/images";

const STATUS_LABELS: Record<string, string> = {
  placed: "Ordered",
  processing: "Processing",
  packed: "Packed",
  shipped: "Shipped",
  delivered: "Delivered",
  cancelled: "Cancelled",
  replaced: "Replaced",
};
const statusLabel = (s: string) => STATUS_LABELS[s.toLowerCase()] ?? s.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
const dateLabel = (v: unknown) => (typeof v === "string" ? new Date(/^\d{4}-\d{2}-\d{2}$/.test(v) ? `${v}T00:00:00` : v).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }) : "");
const whenLabel = (v: unknown) => (typeof v === "string" ? new Date(v).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" }) : "");
type Addr = { recipient?: string; phone?: string; line1?: string; line2?: string; city?: string; state?: string; postalCode?: string };

export default function OrderDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const api = useApi();
  const showToast = useUiStore((s) => s.showToast);
  const { data: config } = useStoreConfig();
  const { data: order, isLoading, error } = useMyOrder(id);
  const cancel = useCancelOrder();
  const raiseTicket = useRaiseOrderTicket();

  const [ticketRef, setTicketRef] = useState<string | null>(null);
  const [cancelOpen, setCancelOpen] = useState(false);
  const [cancelReason, setCancelReason] = useState("");

  if (isLoading) return <StoreScroll><Empty icon="loader" title="Loading your order…" /></StoreScroll>;
  if (!order) return <StoreScroll><Empty icon="package" title={`We couldn’t find order ${id}`} hint={error ? errorMessage(error) : "It may belong to another account."} action={<Button label="Back to your orders" onPress={() => router.replace("/orders")} />} /></StoreScroll>;

  const shipment = order.shipments[0];
  const payment = order.payment;
  const supportEmail = config?.supportEmail ?? "";
  const shipAddr = (order.shippingAddress ?? {}) as Addr;
  const billAddr = (order.billingAddress ?? {}) as Addr;

  const confirmCancel = () => {
    if (!cancelReason.trim()) return showToast("Enter a cancellation reason.");
    cancel.mutate(
      { orderNumber: order.orderNumber, reason: cancelReason.trim() },
      { onSuccess: () => { setCancelOpen(false); showToast("Order cancelled."); }, onError: (e) => showToast(errorMessage(e)) },
    );
  };

  return (
    <StoreScroll>
      <Crumbs trail={[{ label: "Orders & tracking", href: "/orders" }, { label: order.orderNumber }]} />
      <PageHeading title={`Order ${order.orderNumber}`} subtitle={`Placed ${whenLabel(order.placedAt)} · View items, payment, delivery, and support.`} />
      <Button label="All orders" icon="chevron-left" variant="ghost" onPress={() => router.replace("/orders")} style={{ alignSelf: "flex-start" }} />

      <Card style={{ gap: 12 }}>
        <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
          <View><Text style={styles.h2}>Items in this order</Text><Text style={styles.sub}>{order.lines.length} {order.lines.length === 1 ? "product" : "products"} · {order.itemCount} {order.itemCount === 1 ? "item" : "items"}</Text></View>
          <Pill>{statusLabel(order.status)}</Pill>
        </View>
        {order.lines.map((line) => {
          const thumb = mediaSource(line.image);
          return (
            <View key={line.id} style={{ flexDirection: "row", gap: 12, alignItems: "center" }}>
              <View style={styles.thumb}>{thumb ? <Image source={thumb} style={{ width: "80%", height: "80%" }} resizeMode="contain" /> : <Feather name="package" size={24} color={colors.muted} />}</View>
              <View style={{ flex: 1, gap: 2 }}><Text style={{ fontWeight: "700", color: colors.ink, fontSize: 13 }} numberOfLines={2}>{line.name}</Text><Text style={styles.sub}>{line.sku}</Text><Text style={styles.sub}>Quantity · {line.quantity}</Text></View>
              <Text style={{ fontWeight: "700", color: colors.ink }}>{formatPaise(line.linePaise)}</Text>
            </View>
          );
        })}
        <View style={styles.metaRow}><Text style={styles.sub}>Shipping</Text><Text style={styles.sub}>{order.totals.shippingPaise ? formatPaise(order.totals.shippingPaise) : "Free"}</Text></View>
        <View style={styles.metaRow}><Text style={styles.sub}>GST (included)</Text><Text style={styles.sub}>{formatPaise(order.totals.taxPaise)}</Text></View>
        {order.totals.discountPaise > 0 && <View style={styles.metaRow}><Text style={styles.sub}>Discount</Text><Text style={styles.sub}>−{formatPaise(order.totals.discountPaise)}</Text></View>}
        <View style={styles.total}><Text style={{ color: colors.muted }}>Order total</Text><Text style={{ fontSize: 18, fontWeight: "700", color: colors.ink }}>{formatPaise(order.totalPaise)}</Text></View>
      </Card>

      <Card style={{ gap: 12 }}>
        <View><Text style={styles.h2}>Track order</Text><Text style={styles.sub}>Current status · {statusLabel(order.status)}</Text></View>
        <View style={styles.trackId}>
          <Feather name="truck" size={16} color={colors.violet} />
          <View style={{ flex: 1, gap: 2 }}>
            <Text style={{ fontWeight: "700", color: colors.ink, fontSize: 13 }}>{shipment?.awb ?? "Tracking will appear at dispatch"}</Text>
            <Text style={styles.sub}>
              {shipment?.carrier ? `${shipment.carrierName || shipment.carrier} · ${statusLabel(shipment.status)}` : "Carrier details are not available yet"}
            </Text>
            {typeof shipment?.expectedDeliveryDate === "string" && shipment.expectedDeliveryDate ? (
              <Text style={styles.sub}>Expected delivery · {dateLabel(shipment.expectedDeliveryDate)}</Text>
            ) : null}
            {shipment?.trackingUrl ? (
              <Text style={{ color: colors.violet, fontWeight: "700", fontSize: 12, marginTop: 2 }} onPress={() => void Linking.openURL(shipment.trackingUrl!)}>
                Track with carrier →
              </Text>
            ) : null}
          </View>
        </View>
        {order.timeline.map((ev, i) => (
          <View key={ev.id ?? i} style={{ flexDirection: "row", gap: 12 }}>
            <View style={[styles.dot, { backgroundColor: colors.success }]}><Feather name="check" size={10} color="#fff" /></View>
            <View style={{ flex: 1 }}>
              <Text style={{ fontWeight: "700", color: colors.ink }}>{statusLabel(ev.to ?? ev.status ?? "update")}</Text>
              <Text style={styles.sub}>{whenLabel(ev.at)}{ev.note ? ` · ${ev.note}` : ""}</Text>
            </View>
          </View>
        ))}
      </Card>

      <Card style={{ gap: 10 }}>
        <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}><Text style={styles.h2}>Payment</Text><Pill>{statusLabel(order.paymentStatus)}</Pill></View>
        <View><Text style={styles.sub}>Payment method</Text><Text style={styles.val}>{payment?.method ? payment.method.toUpperCase() : "Razorpay"}</Text></View>
        <View><Text style={styles.sub}>Order reference</Text><Text style={styles.val}>{order.orderNumber}</Text></View>
        {payment?.failureMessage ? <View><Text style={styles.sub}>Last attempt</Text><Text style={styles.val}>{payment.failureMessage}</Text></View> : null}
        {shipAddr.recipient ? (
          <View style={{ marginTop: 4 }}><Text style={styles.sub}>Delivery address</Text><Text style={styles.val}>{shipAddr.recipient}</Text><Text style={styles.sub}>{shipAddr.line1}{shipAddr.line2 ? `, ${shipAddr.line2}` : ""}, {shipAddr.city}, {shipAddr.state} {shipAddr.postalCode}</Text></View>
        ) : null}
        {billAddr.recipient ? (
          <View style={{ marginTop: 4 }}><Text style={styles.sub}>Billing address</Text><Text style={styles.val}>{billAddr.recipient}</Text><Text style={styles.sub}>{billAddr.line1}{billAddr.line2 ? `, ${billAddr.line2}` : ""}, {billAddr.city}, {billAddr.state} {billAddr.postalCode}</Text></View>
        ) : null}
        {order.invoice && (
          <Button label="Download invoice" icon="download" variant="ghost" onPress={() => api.account.downloadInvoice(order.orderNumber).catch((e) => showToast(errorMessage(e)))} />
        )}
        {order.canCancel && (
          <Button label="Cancel order" icon="x-circle" variant="ghost" onPress={() => setCancelOpen(true)} />
        )}
      </Card>

      <Card style={{ gap: 10 }}>
        <View><Text style={styles.h2}>Need support?</Text><Text style={styles.sub}>We’re here to help with this order.</Text></View>
        {ticketRef ? (
          <View style={{ gap: 4 }}>
            <Text style={{ fontWeight: "700", color: colors.ink }}>Support request raised</Text>
            <Text style={styles.sub}>Request {ticketRef} is linked to order {order.orderNumber}.</Text>
          </View>
        ) : (
          <Button
            label={raiseTicket.isPending ? "Sending…" : "Contact order support"}
            icon="arrow-right"
            disabled={raiseTicket.isPending}
            onPress={() => raiseTicket.mutate({ orderNumber: order.orderNumber, message: `I need help with order ${order.orderNumber}.` }, { onSuccess: (t) => setTicketRef(t.reference), onError: (e) => showToast(errorMessage(e)) })}
          />
        )}
        {supportEmail ? <Text style={styles.sub}>Prefer email? <Text style={{ color: colors.violet, fontWeight: "700" }} onPress={() => void Linking.openURL(`mailto:${supportEmail}`)}>{supportEmail}</Text></Text> : null}
      </Card>

      <Modal visible={cancelOpen} transparent animationType="slide" onRequestClose={() => setCancelOpen(false)}>
        <View style={styles.modalBackdrop}>
          <Card style={{ gap: 12 }}>
            <Text style={styles.h2}>Cancel order {order.orderNumber}</Text>
            <Text style={styles.sub}>Why do you want to cancel this order?</Text>
            <TextInput style={styles.input} placeholder="Reason for cancellation" value={cancelReason} onChangeText={setCancelReason} />
            <View style={{ flexDirection: "row", gap: 10 }}>
              <Button label="Keep order" variant="ghost" onPress={() => setCancelOpen(false)} style={{ flex: 1 }} />
              <Button label={cancel.isPending ? "Cancelling…" : "Confirm cancel"} onPress={confirmCancel} disabled={cancel.isPending} style={{ flex: 1 }} />
            </View>
          </Card>
        </View>
      </Modal>
    </StoreScroll>
  );
}

const styles = StyleSheet.create({
  h2: { fontSize: 17, fontWeight: "700", color: colors.ink },
  sub: { fontSize: 12, color: colors.muted },
  val: { fontSize: 13, fontWeight: "700", color: colors.ink },
  thumb: { width: 58, height: 58, borderRadius: 12, backgroundColor: "#e8edf9", alignItems: "center", justifyContent: "center" },
  metaRow: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  total: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", borderTopWidth: 1, borderTopColor: colors.border, paddingTop: 12 },
  trackId: { flexDirection: "row", gap: 10, alignItems: "center", backgroundColor: colors.surfaceTint, borderRadius: 10, padding: 12 },
  dot: { width: 20, height: 20, borderRadius: 10, backgroundColor: colors.border, alignItems: "center", justifyContent: "center", marginTop: 1 },
  modalBackdrop: { flex: 1, backgroundColor: "#0c072177", justifyContent: "center", padding: 20 },
  input: { borderWidth: 1, borderColor: colors.border, borderRadius: radii.md, paddingHorizontal: 12, height: 44, fontSize: 14, color: colors.ink, backgroundColor: "#fff" },
});
