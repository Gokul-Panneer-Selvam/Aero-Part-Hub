import { useState } from "react";
import { View } from "react-native";
import { Feather } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { useOrders } from "@aeroparthub/data";
import { colors } from "@aeroparthub/design-tokens";
import { formatMoney, ORDER_STATUSES } from "@aeroparthub/utils";
import { AdminCard, AdminHeading, AdminScroll, ListRow, PillTabs } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Empty, Pill } from "@/components/ui";

export default function AdminOrders() {
  const router = useRouter();
  const { data: orders = [], isLoading } = useOrders();
  const [tab, setTab] = useState("All orders");
  const tabs = ["All orders", ...ORDER_STATUSES].map((s) => ({ id: s, label: s, count: s === "All orders" ? orders.length : orders.filter((o) => o.status === s).length }));
  const visible = tab === "All orders" ? orders : orders.filter((o) => o.status === tab);

  return (
    <AdminScroll>
      <AdminHeading title="Order queue" subtitle="Track orders by their current status and review payment attempts." />
      <PillTabs tabs={tabs} active={tab} onChange={setTab} />
      <AdminCard title={tab} subtitle={`${visible.length} orders · select an order to open details`} flush>
        {isLoading ? <View style={{ padding: 14 }}><Empty icon="loader" title="Loading orders…" /></View> : visible.length === 0 ? (
          <View style={{ padding: 14 }}><Empty icon="package" title={`No orders in ${tab.toLowerCase()}`} hint="Status changes will move orders into this tab." /></View>
        ) : visible.map((o, i) => (
          <ListRow key={o.id} last={i === visible.length - 1} onPress={() => router.push(`/admin/orders/${o.id}` as never)}>
            <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}><Text style={{ fontWeight: "700", color: colors.ink }}>{o.id}</Text><View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}><Pill>{o.status}</Pill><Feather name="chevron-right" size={15} color={colors.muted} /></View></View>
            <Text style={{ fontWeight: "600", color: colors.ink, fontSize: 13 }}>{o.customer}</Text>
            <Text style={{ fontSize: 11, color: colors.muted }}>{o.customer.includes("LLP") ? "Business Buyer · GST on file" : "Consumer order"} · Placed {o.date}</Text>
            <View style={{ flexDirection: "row", gap: 8, alignItems: "center", flexWrap: "wrap" }}><Pill>{o.payment.includes("Razorpay") ? "Paid" : "Payment pending"}</Pill><Text style={{ fontSize: 11, color: colors.muted }}>{o.payment}</Text></View>
            <Text style={{ fontSize: 11, color: colors.muted }}>Courier / AWB · {o.track}</Text>
            <Text style={{ fontWeight: "700", color: colors.ink }}>{formatMoney(o.total)}</Text>
          </ListRow>
        ))}
      </AdminCard>
    </AdminScroll>
  );
}
