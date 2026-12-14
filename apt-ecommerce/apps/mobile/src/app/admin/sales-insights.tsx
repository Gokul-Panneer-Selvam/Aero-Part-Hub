import { View } from "react-native";
import { useOrders, useProducts } from "@aeroparthub/data";
import { colors } from "@aeroparthub/design-tokens";
import { formatMoney, salesInsights } from "@aeroparthub/utils";
import { AdminCard, AdminHeading, AdminScroll, BarRow, KpiCard, ListRow } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Empty } from "@/components/ui";

export default function SalesInsights() {
  const { data: orders = [], isLoading } = useOrders();
  const { data: products = [] } = useProducts();
  const s = salesInsights(orders, products);
  const maxCat = Math.max(1, ...s.byCategory.map((c) => c.value));
  return (
    <AdminScroll>
      <AdminHeading title="Sales insights" subtitle="Revenue, order mix and best sellers from recorded orders." />
      {isLoading ? <Empty icon="loader" title="Loading insights…" /> : (
        <>
          <View style={{ gap: 12 }}>
            <KpiCard label="Revenue" value={formatMoney(s.revenue)} hint="Excluding cancelled orders" icon="credit-card" />
            <KpiCard label="Orders" value={String(s.orders)} hint="Excluding cancelled orders" icon="shopping-bag" />
            <KpiCard label="Average order value" value={formatMoney(s.averageOrder)} hint="Revenue ÷ orders" icon="trending-up" />
          </View>
          <AdminCard title="Order status">{s.byStatus.map((r) => <BarRow key={r.label} label={r.label} value={String(r.value)} percent={orders.length ? (r.value / orders.length) * 100 : 0} />)}</AdminCard>
          <AdminCard title="Revenue by category">{s.byCategory.length ? s.byCategory.map((r) => <BarRow key={r.label} label={r.label} value={formatMoney(r.value)} percent={(r.value / maxCat) * 100} />) : <Text style={{ color: colors.muted }}>No sales yet.</Text>}</AdminCard>
          <AdminCard title="Top products" subtitle="By revenue" flush>
            {s.topProducts.map((p, i) => <ListRow key={p.name} last={i === s.topProducts.length - 1}><Text style={{ fontWeight: "700", color: colors.ink, fontSize: 13 }}>{p.name}</Text><Text style={{ fontSize: 12, color: colors.muted }}>{p.units} units · {formatMoney(p.revenue)}</Text></ListRow>)}
          </AdminCard>
        </>
      )}
    </AdminScroll>
  );
}
