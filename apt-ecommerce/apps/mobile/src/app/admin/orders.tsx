import { useState } from "react";
import { View } from "react-native";
import { Feather } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { useCustomers, useOrders } from "@aeroparthub/data";
import { colors } from "@aeroparthub/design-tokens";
import { formatMoney, isB2bOrder, ORDER_STATUSES } from "@aeroparthub/utils";
import { AdminCard, AdminHeading, AdminScroll, AdminSearch, Chips, ListRow, PillTabs } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Empty, Pill } from "@/components/ui";

export default function AdminOrders() {
  const router = useRouter();
  const { data: orders = [], isLoading } = useOrders();
  const { data: customers = [] } = useCustomers();
  const [tab, setTab] = useState("All orders");
  const [query, setQuery] = useState("");
  const [buyerType, setBuyerType] = useState<"All" | "Consumer" | "Business">("All");

  const tabs = ["All orders", ...ORDER_STATUSES].map((s) => ({ id: s, label: s, count: s === "All orders" ? orders.length : orders.filter((o) => o.status === s).length }));
  const q = query.trim().toLowerCase();
  const visible = orders.filter((o) => {
    const b2b = isB2bOrder(o, customers);
    if (tab !== "All orders" && o.status !== tab) return false;
    if (buyerType === "Business" && !b2b) return false;
    if (buyerType === "Consumer" && b2b) return false;
    if (!q) return true;
    return [o.id, o.customer, o.item, o.track, o.shipment?.awb, o.shipment?.courierCompany].some((v) => v?.toLowerCase().includes(q));
  });

  return (
    <AdminScroll>
      <AdminHeading title="Order queue" subtitle="Track orders by status, buyer type and manual courier bookings." />
      <AdminSearch value={query} onChangeText={setQuery} placeholder="Search order ID, customer, AWB…" />
      <Chips options={[{ value: "All", label: "All buyers" }, { value: "Consumer", label: "Consumer" }, { value: "Business", label: "Business" }]} value={buyerType} onChange={(v) => setBuyerType(v as "All" | "Consumer" | "Business")} />
      <PillTabs tabs={tabs} active={tab} onChange={setTab} />
      <AdminCard title={tab} subtitle={`${visible.length} orders · select an order to open details`} flush>
        {isLoading ? <View style={{ padding: 14 }}><Empty icon="loader" title="Loading orders…" /></View> : visible.length === 0 ? (
          <View style={{ padding: 14 }}><Empty icon="package" title={`No orders in ${tab.toLowerCase()}`} hint="Status changes or filters will update this list." /></View>
        ) : visible.map((o, i) => {
          const b2b = isB2bOrder(o, customers);
          return (
            <ListRow key={o.id} last={i === visible.length - 1} onPress={() => router.push(`/admin/orders/${o.id}` as never)}>
              <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}><Text style={{ fontWeight: "700", color: colors.ink }}>{o.id}</Text><View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}><Pill>{o.status}</Pill><Feather name="chevron-right" size={15} color={colors.muted} /></View></View>
              <Text style={{ fontWeight: "600", color: colors.ink, fontSize: 13 }}>{o.customer}</Text>
              <Text style={{ fontSize: 11, color: colors.muted }}>{b2b ? "Business Buyer · GST on file" : "Consumer order"} · Placed {o.date}</Text>
              <View style={{ flexDirection: "row", gap: 8, alignItems: "center", flexWrap: "wrap" }}><Pill>{o.payment.includes("Razorpay") ? "Paid" : "Payment pending"}</Pill><Text style={{ fontSize: 11, color: colors.muted }}>{o.payment}</Text></View>
              <Text style={{ fontSize: 11, color: colors.muted }}>Courier / AWB · {o.shipment ? `${o.shipment.courierCompany} · ${o.shipment.awb}` : o.track}</Text>
              <Text style={{ fontWeight: "700", color: colors.ink }}>{formatMoney(o.total)}</Text>
            </ListRow>
          );
        })}
      </AdminCard>
    </AdminScroll>
  );
}
