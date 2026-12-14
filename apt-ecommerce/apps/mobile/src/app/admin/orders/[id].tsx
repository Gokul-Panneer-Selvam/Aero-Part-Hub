import { StyleSheet, View } from "react-native";
import { Feather } from "@expo/vector-icons";
import { useLocalSearchParams, useRouter } from "expo-router";
import { useOrders, useUpdateOrderStatus } from "@aeroparthub/data";
import { colors, radii } from "@aeroparthub/design-tokens";
import { useUiStore } from "@aeroparthub/store";
import { formatMoney, nextOrderStatus, ORDER_STATUSES } from "@aeroparthub/utils";
import { AdminCard, AdminHeading, AdminScroll } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Button, Empty, Pill } from "@/components/ui";

const Detail = ({ label, value }: { label: string; value: string }) => <View style={{ gap: 1 }}><Text style={{ fontSize: 11, color: colors.muted }}>{label}</Text><Text style={{ fontSize: 13, fontWeight: "700", color: colors.ink }}>{value}</Text></View>;

export default function AdminOrderDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const showToast = useUiStore((s) => s.showToast);
  const { data: orders = [], isLoading } = useOrders();
  const update = useUpdateOrderStatus();
  const order = orders.find((o) => o.id === id);

  if (isLoading) return <AdminScroll><Empty icon="loader" title="Loading order…" /></AdminScroll>;
  if (!order) return <AdminScroll><Empty icon="package" title={`Order ${id} not found`} action={<Button label="Back to order queue" onPress={() => router.replace("/admin/orders" as never)} />} /></AdminScroll>;

  const next = nextOrderStatus(order.status);
  const attempts = order.paymentAttempts ?? [];
  const setStatus = (status: string) => update.mutate({ orderId: order.id, status }, { onSuccess: () => showToast(`${order.id} moved to ${status}.`) });

  return (
    <AdminScroll>
      <AdminHeading title="Order queue" subtitle="Order, customer, fulfilment and payment records." />
      <Button label="Back to order queue" icon="chevron-left" variant="ghost" onPress={() => router.replace("/admin/orders" as never)} style={{ alignSelf: "flex-start" }} />
      <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
        <View><Text style={styles.eyebrow}>ORDER DETAIL</Text><Text style={styles.h2}>{order.id}</Text><Text style={{ fontSize: 11, color: colors.muted }}>Placed {order.date}</Text></View>
        <Pill>{order.status}</Pill>
      </View>

      <AdminCard title="Order overview" subtitle="Current fulfilment state and amount" right={<Feather name="package" size={16} color={colors.violet} />}>
        <Detail label="Order ID" value={order.id} /><Detail label="Order date" value={order.date} /><Detail label="Current status" value={order.status} /><Detail label="Actual order amount" value={formatMoney(order.total)} />
        <View style={styles.notes}><Text style={{ fontSize: 11, color: colors.muted }}>Items</Text><Text style={{ fontSize: 13, color: colors.ink, lineHeight: 19 }}>{order.item}</Text></View>
      </AdminCard>

      <AdminCard title="Customer details" subtitle="Account holder for this order" right={<Feather name="users" size={16} color={colors.violet} />}>
        <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
          <View style={styles.avatar}><Text style={{ color: "#fff", fontWeight: "700" }}>{order.customer.split(" ").map((p) => p[0]).join("").slice(0, 2)}</Text></View>
          <View><Text style={{ fontWeight: "700", color: colors.ink }}>{order.customer}</Text><Text style={{ fontSize: 11, color: colors.muted }}>{order.customer.includes("LLP") ? "Business buyer" : "Consumer account"}</Text></View>
        </View>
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

      <AdminCard title="Shipping details" subtitle="Current delivery information" right={<Feather name="truck" size={16} color={colors.violet} />}>
        <Detail label="Shipping method" value="DTDC Standard" /><Detail label="Courier / tracking" value={order.track} /><Detail label="Payment method" value={order.payment} />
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
  notes: { backgroundColor: colors.surfaceTint, borderRadius: radii.md, padding: 12, gap: 4 },
  avatar: { width: 40, height: 40, borderRadius: 20, backgroundColor: colors.violet, alignItems: "center", justifyContent: "center" },
  attempt: { flexDirection: "row", alignItems: "center", gap: 12, borderWidth: 1, borderColor: colors.border, borderRadius: radii.md, padding: 12 },
  mark: { width: 32, height: 32, borderRadius: 16, alignItems: "center", justifyContent: "center" },
});
