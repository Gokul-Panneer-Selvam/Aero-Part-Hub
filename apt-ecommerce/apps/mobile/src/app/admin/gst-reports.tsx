import { Share, View } from "react-native";
import { useOrders } from "@aeroparthub/data";
import { colors } from "@aeroparthub/design-tokens";
import { formatMoneyWithPaise, gstReport } from "@aeroparthub/utils";
import { AdminCard, AdminHeading, AdminScroll, KpiCard, ListRow } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Button, Empty } from "@/components/ui";

export default function GstReports() {
  const { data: orders = [], isLoading } = useOrders();
  const g = gstReport(orders);
  const exportCsv = () => {
    const rows = [["Order", "Customer", "Date", "Taxable", "CGST", "SGST", "IGST (alt.)", "Total"], ...g.rows.map((r) => [r.id, r.customer, r.date, r.taxable, r.cgst, r.sgst, r.igst, r.total].map(String))];
    void Share.share({ title: "aeroparthub-gst-report.csv", message: rows.map((r) => r.join(",")).join("\n") });
  };
  return (
    <AdminScroll>
      <AdminHeading title="GST reports" subtitle={`Order totals are GST-inclusive at ${g.rate}%. CGST + SGST apply to intra-state supply; IGST is the inter-state alternative.`} action={<Button label="Export CSV" icon="download" variant="ghost" onPress={exportCsv} />} />
      {isLoading ? <Empty icon="loader" title="Loading report…" /> : (
        <>
          <View style={{ gap: 12 }}>
            <KpiCard label="Taxable value" value={formatMoneyWithPaise(g.totals.taxable)} hint="Before GST" icon="file-text" />
            <KpiCard label="CGST + SGST" value={formatMoneyWithPaise(g.totals.gst)} hint={`CGST ${formatMoneyWithPaise(g.totals.cgst)} · SGST ${formatMoneyWithPaise(g.totals.sgst)}`} icon="percent" />
            <KpiCard label="Invoice total" value={formatMoneyWithPaise(g.totals.total)} hint={`${g.rows.length} orders`} icon="credit-card" />
          </View>
          <AdminCard title="Order-wise GST" flush>
            {g.rows.map((r, i) => (
              <ListRow key={r.id} last={i === g.rows.length - 1}>
                <View style={{ flexDirection: "row", justifyContent: "space-between" }}><Text style={{ fontWeight: "700", color: colors.ink }}>{r.id}</Text><Text style={{ fontWeight: "700", color: colors.ink }}>{formatMoneyWithPaise(r.total)}</Text></View>
                <Text style={{ fontSize: 11, color: colors.muted }}>{r.customer} · {r.date}</Text>
                <Text style={{ fontSize: 12, color: colors.ink }}>Taxable {formatMoneyWithPaise(r.taxable)} · CGST {formatMoneyWithPaise(r.cgst)} · SGST {formatMoneyWithPaise(r.sgst)}</Text>
                <Text style={{ fontSize: 11, color: colors.muted }}>IGST alternative {formatMoneyWithPaise(r.igst)}</Text>
              </ListRow>
            ))}
          </AdminCard>
        </>
      )}
    </AdminScroll>
  );
}
