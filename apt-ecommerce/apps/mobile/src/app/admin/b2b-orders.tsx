import { useState } from "react";
import { View } from "react-native";
import { useRouter } from "expo-router";
import { useCustomers, useOrders } from "@aeroparthub/data";
import { colors } from "@aeroparthub/design-tokens";
import { formatMoney, isB2bOrder } from "@aeroparthub/utils";
import { AdminCard, AdminHeading, AdminScroll, AdminSearch, ListRow } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Empty, Pill } from "@/components/ui";

export default function B2bOrders() {
  const router = useRouter();
  const { data: orders = [], isLoading } = useOrders();
  const { data: customers = [] } = useCustomers();
  const [query, setQuery] = useState("");
  const q = query.trim().toLowerCase();
  const b2b = orders
    .filter((o) => isB2bOrder(o, customers))
    .filter((o) => !q || [o.id, o.customer, o.item, o.shipment?.awb].some((v) => v?.toLowerCase().includes(q)));
  return (
    <AdminScroll>
      <AdminHeading title="B2B orders" subtitle="Orders placed by business buyers (GST invoices on file)." />
      <AdminSearch value={query} onChangeText={setQuery} placeholder="Search B2B order ID, company, item…" />
      <AdminCard title="Business orders" subtitle={`${b2b.length} orders · ${formatMoney(b2b.reduce((s, o) => s + o.total, 0))}`} flush>
        {isLoading ? <View style={{ padding: 14 }}><Empty icon="loader" title="Loading orders…" /></View> : b2b.length === 0 ? <View style={{ padding: 14 }}><Empty icon="briefcase" title="No business orders yet" /></View> : b2b.map((o, i) => (
          <ListRow key={o.id} last={i === b2b.length - 1} onPress={() => router.push(`/admin/orders/${o.id}` as never)}>
            <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}><Text style={{ fontWeight: "700", color: colors.ink }}>{o.id}</Text><Pill>{o.status}</Pill></View>
            <Text style={{ fontSize: 13, color: colors.ink }}>{o.customer}</Text>
            <Text style={{ fontSize: 11, color: colors.muted }} numberOfLines={2}>{o.item}</Text>
            <Text style={{ fontWeight: "700", color: colors.ink }}>{formatMoney(o.total)}</Text>
          </ListRow>
        ))}
      </AdminCard>
    </AdminScroll>
  );
}
