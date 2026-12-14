import { View } from "react-native";
import { useProducts } from "@aeroparthub/data";
import { colors } from "@aeroparthub/design-tokens";
import { demandReport } from "@aeroparthub/utils";
import { AdminCard, AdminHeading, AdminScroll, ListRow } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Empty, Pill } from "@/components/ui";

export default function AdminDemand() {
  const { data: products = [], isLoading } = useProducts();
  const rows = demandReport(products).slice(0, 30);
  return (
    <AdminScroll>
      <AdminHeading title="Demand" subtitle="Estimated sales velocity, days of cover and reorder suggestions (modelled from popularity until live sales data exists)." />
      <AdminCard title="Reorder planning" subtitle="Lowest days of cover first" flush>
        {isLoading ? <View style={{ padding: 14 }}><Empty icon="loader" title="Loading demand…" /></View> : rows.map((r, i) => (
          <ListRow key={r.product.id} last={i === rows.length - 1}>
            <Text style={{ fontWeight: "700", color: colors.ink, fontSize: 13 }} numberOfLines={2}>{r.product.name}</Text>
            <Text style={{ fontSize: 12, color: colors.muted }}>{r.product.stock} on hand · {r.velocity}/day · {r.daysOfCover} days of cover</Text>
            {r.reorder > 0 ? <Pill>{`Order ${r.reorder}`}</Pill> : null}
          </ListRow>
        ))}
      </AdminCard>
    </AdminScroll>
  );
}
