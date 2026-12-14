import { useProducts } from "@aeroparthub/data";
import { colors } from "@aeroparthub/design-tokens";
import { brandSummary } from "@aeroparthub/utils";
import { AdminCard, AdminHeading, AdminScroll, ListRow } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Empty } from "@/components/ui";

export default function AdminBrands() {
  const { data: products = [], isLoading } = useProducts();
  const brands = brandSummary(products);
  return (
    <AdminScroll>
      <AdminHeading title="Brands" subtitle={`${brands.length} brands across the catalogue.`} />
      <AdminCard title="Brands" flush>
        {isLoading ? <Empty icon="loader" title="Loading brands…" /> : brands.map((b, i) => (
          <ListRow key={b.brand} last={i === brands.length - 1}>
            <Text style={{ fontWeight: "700", color: colors.ink }}>{b.brand}</Text>
            <Text style={{ fontSize: 12, color: colors.muted }}>{b.products} products · {b.stock} units in stock · ★ {b.rating}</Text>
            <Text style={{ fontSize: 11, color: colors.muted }}>{b.categories.join(", ")}</Text>
          </ListRow>
        ))}
      </AdminCard>
    </AdminScroll>
  );
}
