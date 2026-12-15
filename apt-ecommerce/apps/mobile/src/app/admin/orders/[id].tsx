import { useEffect, useState } from "react";
import { Linking, StyleSheet, View } from "react-native";
import { Feather } from "@expo/vector-icons";
import { useLocalSearchParams, useRouter } from "expo-router";
import {
  useBookManualShipment, useCustomers, useOrders, useProducts, useResendShipmentNotification, useUpdateOrderStatus,
} from "@aeroparthub/data";
import { colors, radii } from "@aeroparthub/design-tokens";
import { useUiStore } from "@aeroparthub/store";
import type { ManualCourierOption } from "@aeroparthub/types";
import {
  COURIER_OPTIONS, ORDER_STATUSES, formatMoney, formatShipmentDateLabel, formatShipmentNotificationText, getOrderLines, isB2bOrder, nextOrderStatus,
} from "@aeroparthub/utils";
import { AdminCard, AdminHeading, AdminInput, AdminScroll, Chips, Detail, Field } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Button, Empty, Pill } from "@/components/ui";

const todayIso = () => new Date().toISOString().slice(0, 10);
const plusDaysIso = (days: number) => new Date(Date.now() + days * 86_400_000).toISOString().slice(0, 10);

export default function AdminOrderDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const showToast = useUiStore((s) => s.showToast);
  const { data: orders = [], isLoading } = useOrders();
  const { data: products = [] } = useProducts();
  const { data: customers = [] } = useCustomers();
  const update = useUpdateOrderStatus();
  const bookShipment = useBookManualShipment();
  const resendNotification = useResendShipmentNotification();

  const order = orders.find((o) => o.id === id);

  const [courier, setCourier] = useState<ManualCourierOption>("DTDC");
  const [customCourier, setCustomCourier] = useState("");
  const [awb, setAwb] = useState("");
  const [trackingUrl, setTrackingUrl] = useState("");
  const [dispatchDate, setDispatchDate] = useState(todayIso());
  const [expectedDate, setExpectedDate] = useState(plusDaysIso(4));
  const [remarks, setRemarks] = useState("");
  const [editingShipment, setEditingShipment] = useState(false);

  useEffect(() => {
    if (!order?.shipment) return;
    const matched = COURIER_OPTIONS.find((c) => c === order.shipment?.courierCompany);
    setCourier(matched ?? "Other Courier");
    setCustomCourier(matched ? "" : order.shipment.courierCompany);
    setAwb(order.shipment.awb);
    setTrackingUrl(order.shipment.trackingUrl ?? "");
    setDispatchDate(order.shipment.dispatchDate ?? todayIso());
    setExpectedDate(order.shipment.expectedDeliveryDate ?? plusDaysIso(4));
    setRemarks(order.shipment.remarks ?? "");
  }, [order?.id, order?.shipment]);

  if (isLoading) return <AdminScroll><Empty icon="loader" title="Loading order…" /></AdminScroll>;
  if (!order) return <AdminScroll><Empty icon="package" title={`Order ${id} not found`} action={<Button label="Back to order queue" onPress={() => router.replace("/admin/orders" as never)} />} /></AdminScroll>;

  const b2b = isB2bOrder(order, customers);
  const lines = getOrderLines(order, products);
  const next = nextOrderStatus(order.status);
  const attempts = order.paymentAttempts ?? [];
  const resolvedCourier = courier === "Other Courier" ? customCourier.trim() : courier;
  const emailPreview = formatShipmentNotificationText({
    customerName: order.customer,
    orderNumber: order.id,
    courierName: resolvedCourier || "[Courier Name]",
    awb: awb.trim() || "[AWB Number]",
    trackingUrl: trackingUrl.trim() || undefined,
    expectedDeliveryDate: expectedDate ? formatShipmentDateLabel(expectedDate) : "[Expected Delivery Date]",
  });

  const setStatus = (status: string) => {
    if (status === "Shipped" && !order.shipment) {
      setEditingShipment(true);
      return showToast("Save manual courier booking details to move this order to Shipped.");
    }
    update.mutate({ orderId: order.id, status }, { onSuccess: () => showToast(`${order.id} moved to ${status}.`) });
  };

  const saveBooking = () => {
    if (courier === "Other Courier" && !customCourier.trim()) return showToast("Enter the courier company name.");
    if (!awb.trim()) return showToast("Enter an AWB / tracking number.");
    if (!dispatchDate || !expectedDate) return showToast("Enter dispatch and expected delivery dates.");
    bookShipment.mutate(
      {
        orderId: order.id,
        input: {
          courierCompany: courier,
          customCourierName: courier === "Other Courier" ? customCourier.trim() : undefined,
          awb: awb.trim(),
          trackingUrl: trackingUrl.trim() || undefined,
          dispatchDate,
          expectedDeliveryDate: expectedDate,
          remarks: remarks.trim() || undefined,
        },
      },
      {
        onSuccess: () => {
          setEditingShipment(false);
          showToast(`${order.id} marked Shipped & shipment email sent.`);
        },
      },
    );
  };

  const showForm = !order.shipment || editingShipment;

  return (
    <AdminScroll>
      <AdminHeading title="Order queue" subtitle="Order, customer, manual courier booking and payment records." />
      <Button label="Back to order queue" icon="chevron-left" variant="ghost" onPress={() => router.replace("/admin/orders" as never)} style={{ alignSelf: "flex-start" }} />
      <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
        <View><Text style={styles.eyebrow}>ORDER DETAIL</Text><Text style={styles.h2}>{order.id}</Text><Text style={{ fontSize: 11, color: colors.muted }}>Placed {order.date}</Text></View>
        <Pill>{order.status}</Pill>
      </View>

      <AdminCard title="Order overview" subtitle="Current fulfilment state and amount" right={<Feather name="package" size={16} color={colors.violet} />}>
        <Detail label="Order ID" value={order.id} />
        <Detail label="Order date" value={order.date} />
        <Detail label="Current status" value={order.status} />
        <Detail label="Actual order amount" value={formatMoney(order.total)} />
        <View style={styles.notes}>
          <Text style={{ fontSize: 11, color: colors.muted }}>Order items ({lines.length})</Text>
          {lines.map((l) => (
            <View key={l.key} style={{ flexDirection: "row", justifyContent: "space-between", gap: 8 }}>
              <Text style={{ fontSize: 13, color: colors.ink, flex: 1 }}>{l.quantity} × {l.name}</Text>
              {l.product ? <Text style={{ fontSize: 12, fontWeight: "700", color: colors.ink }}>{formatMoney(l.product.price * l.quantity)}</Text> : null}
            </View>
          ))}
        </View>
      </AdminCard>

      <AdminCard title="Customer details" subtitle="Account holder for this order" right={<Feather name="users" size={16} color={colors.violet} />}>
        <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
          <View style={styles.avatar}><Text style={{ color: "#fff", fontWeight: "700" }}>{order.customer.split(" ").map((p) => p[0]).join("").slice(0, 2)}</Text></View>
          <View style={{ flex: 1 }}>
            <Text style={{ fontWeight: "700", color: colors.ink }}>{order.customer}</Text>
            <Text style={{ fontSize: 11, color: colors.muted }}>{b2b ? "Business buyer · B2B" : "Consumer account"}{order.customerEmail ? ` · ${order.customerEmail}` : ""}</Text>
          </View>
        </View>
      </AdminCard>

      <AdminCard title="Manual courier booking" subtitle="Book manually outside website; saving marks order Shipped and sends email." right={<Feather name="truck" size={16} color={colors.violet} />}>
        {order.shipment && !editingShipment ? (
          <View style={{ gap: 10 }}>
            <Detail label="Courier company" value={order.shipment.courierCompany} />
            <Detail label="AWB / tracking number" value={order.shipment.awb} />
            {order.shipment.trackingUrl ? (
              <Field label="Tracking link">
                <Text style={{ color: colors.violet, fontWeight: "700", fontSize: 13 }} onPress={() => void Linking.openURL(order.shipment!.trackingUrl!)}>
                  {order.shipment.trackingUrl}
                </Text>
              </Field>
            ) : null}
            <View style={{ flexDirection: "row", gap: 16 }}>
              <Detail label="Dispatch date" value={formatShipmentDateLabel(order.shipment.dispatchDate ?? "")} />
              <Detail label="Expected delivery" value={formatShipmentDateLabel(order.shipment.expectedDeliveryDate ?? "")} />
            </View>
            {order.shipment.remarks ? <Detail label="Shipping remarks" value={order.shipment.remarks} /> : null}
            {order.shipment.notifiedAt ? <Detail label="Last email sent" value={order.shipment.notifiedAt} /> : null}
            <View style={styles.notes}>
              <Text style={{ fontSize: 10, fontWeight: "700", color: colors.violet }}>EMAIL NOTIFICATION CONTENT</Text>
              <Text style={{ fontSize: 12, color: colors.ink, lineHeight: 18 }}>
                {order.shipment.notificationEmailPreview || formatShipmentNotificationText({
                  customerName: order.customer,
                  orderNumber: order.id,
                  courierName: order.shipment.courierCompany,
                  awb: order.shipment.awb,
                  trackingUrl: order.shipment.trackingUrl,
                  expectedDeliveryDate: formatShipmentDateLabel(order.shipment.expectedDeliveryDate ?? ""),
                })}
              </Text>
            </View>
            <View style={{ flexDirection: "row", gap: 10 }}>
              <Button
                label={resendNotification.isPending ? "Sending…" : "Resend notification"}
                icon="mail"
                disabled={resendNotification.isPending}
                onPress={() => resendNotification.mutate({ orderId: order.id, shipmentId: order.shipment?.id }, { onSuccess: () => showToast(`Shipment notification resent for ${order.id}.`) })}
                style={{ flex: 1 }}
              />
              <Button label="Edit" variant="ghost" onPress={() => setEditingShipment(true)} />
            </View>
          </View>
        ) : showForm ? (
          <View style={{ gap: 10 }}>
            <Field label="Courier company">
              <Chips options={COURIER_OPTIONS.map((c) => ({ value: c, label: c }))} value={courier} onChange={(v) => setCourier(v as ManualCourierOption)} />
            </Field>
            {courier === "Other Courier" && (
              <Field label="Other courier name">
                <AdminInput value={customCourier} onChangeText={setCustomCourier} placeholder="Enter courier partner name" />
              </Field>
            )}
            <Field label="AWB / Tracking number">
              <AdminInput value={awb} onChangeText={setAwb} placeholder="e.g. DTDC98765432" autoCapitalize="characters" />
            </Field>
            <Field label="Tracking link (optional)">
              <AdminInput value={trackingUrl} onChangeText={setTrackingUrl} placeholder="https://..." autoCapitalize="none" />
            </Field>
            <View style={{ flexDirection: "row", gap: 10 }}>
              <View style={{ flex: 1 }}><Field label="Dispatch date"><AdminInput value={dispatchDate} onChangeText={setDispatchDate} placeholder="YYYY-MM-DD" /></Field></View>
              <View style={{ flex: 1 }}><Field label="Expected delivery"><AdminInput value={expectedDate} onChangeText={setExpectedDate} placeholder="YYYY-MM-DD" /></Field></View>
            </View>
            <Field label="Shipping remarks (optional)">
              <AdminInput multiline value={remarks} onChangeText={setRemarks} placeholder="Parcel notes or handling instructions…" />
            </Field>
            <View style={styles.notes}>
              <Text style={{ fontSize: 10, fontWeight: "700", color: colors.violet }}>EMAIL NOTIFICATION PREVIEW</Text>
              <Text style={{ fontSize: 12, color: colors.ink, lineHeight: 18 }}>{emailPreview}</Text>
            </View>
            <View style={{ flexDirection: "row", gap: 10 }}>
              <Button label={bookShipment.isPending ? "Saving…" : "Save shipment & mark Shipped"} icon="send" onPress={saveBooking} disabled={bookShipment.isPending} style={{ flex: 1 }} />
              {order.shipment && <Button label="Cancel" variant="ghost" onPress={() => setEditingShipment(false)} />}
            </View>
          </View>
        ) : null}
      </AdminCard>

      <AdminCard title="Payment attempt history" subtitle="Every recorded attempt for this order" right={<Feather name="credit-card" size={16} color={colors.violet} />}>
        {attempts.length ? attempts.map((a, i) => (
          <View key={`${a.reference}-${i}`} style={styles.attempt}>
            <View style={[styles.mark, { backgroundColor: a.status.toLowerCase() === "paid" ? colors.successBg : colors.dangerBg }]}><Feather name={a.status.toLowerCase() === "paid" ? "check" : "x"} size={14} color={a.status.toLowerCase() === "paid" ? colors.successText : colors.dangerText} /></View>
            <View style={{ flex: 1 }}><Text style={{ fontWeight: "700", color: colors.ink, fontSize: 13 }}>{a.method}</Text><Text style={{ fontSize: 11, color: colors.muted }}>{a.at} · {a.reference}</Text></View>
            <View style={{ alignItems: "flex-end", gap: 4 }}><Pill>{a.status}</Pill><Text style={{ fontWeight: "700", color: colors.ink, fontSize: 12 }}>{formatMoney(a.amount)}</Text></View>
          </View>
        )) : <Empty icon="credit-card" title="No payment attempts recorded" hint="Attempts for this order will appear here." />}
      </AdminCard>

      <AdminCard title="Update order status" subtitle="Orders appear under the matching status tab after an update.">
        {next ? <Button label={`Move to ${next}`} icon="arrow-right" onPress={() => setStatus(next)} disabled={update.isPending} /> : null}
        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>
          {ORDER_STATUSES.map((s) => <Button key={s} label={s} variant={s === order.status ? "primary" : "ghost"} onPress={() => s !== order.status && setStatus(s)} style={{ paddingVertical: 9 }} />)}
        </View>
      </AdminCard>
    </AdminScroll>
  );
}

const styles = StyleSheet.create({
  eyebrow: { fontSize: 10, fontWeight: "700", letterSpacing: 1.4, color: colors.violet },
  h2: { fontSize: 24, fontWeight: "700", color: colors.ink, letterSpacing: -0.5 },
  notes: { backgroundColor: colors.surfaceTint, borderRadius: radii.md, padding: 12, gap: 6 },
  avatar: { width: 40, height: 40, borderRadius: 20, backgroundColor: colors.violet, alignItems: "center", justifyContent: "center" },
  attempt: { flexDirection: "row", alignItems: "center", gap: 12, borderWidth: 1, borderColor: colors.border, borderRadius: radii.md, padding: 12 },
  mark: { width: 32, height: 32, borderRadius: 16, alignItems: "center", justifyContent: "center" },
});
