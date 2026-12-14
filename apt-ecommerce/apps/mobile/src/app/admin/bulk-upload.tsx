import { useState } from "react";
import { View } from "react-native";
import { useImportProducts, useProducts } from "@aeroparthub/data";
import { colors } from "@aeroparthub/design-tokens";
import { useUiStore } from "@aeroparthub/store";
import { BULK_CSV_SAMPLE, parseProductCsv } from "@aeroparthub/utils";
import { AdminCard, AdminHeading, AdminInput, AdminScroll } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Button } from "@/components/ui";

export default function BulkUpload() {
  const showToast = useUiStore((s) => s.showToast);
  const { data: products = [] } = useProducts();
  const importer = useImportProducts();
  const [text, setText] = useState("");
  const [result, setResult] = useState<ReturnType<typeof parseProductCsv> | null>(null);

  return (
    <AdminScroll>
      <AdminHeading title="Bulk upload" subtitle="Paste a product CSV. Rows are validated before anything is imported." />
      <AdminCard title="Product CSV">
        <AdminInput multiline style={{ height: 160, fontSize: 11 }} value={text} onChangeText={(t) => { setText(t); setResult(null); }} placeholder="name,sku,category,basePrice,gstRate,stock,description,specs" autoCapitalize="none" />
        <Text style={{ fontSize: 11, color: colors.muted, lineHeight: 16 }}>Columns: name, sku, category, basePrice, gstRate, stock, description, specs (separate specs with |).</Text>
        <View style={{ flexDirection: "row", gap: 10 }}>
          <Button label="Load sample" icon="upload" variant="ghost" onPress={() => { setText(BULK_CSV_SAMPLE); setResult(null); }} style={{ flex: 1 }} />
          <Button label="Validate rows" onPress={() => setResult(parseProductCsv(text, products.map((p) => p.sku)))} style={{ flex: 1 }} />
        </View>
        {result && (
          <View style={{ gap: 6 }}>
            <Text style={{ fontWeight: "700", color: colors.ink }}>{result.rows.length} valid row(s), {result.errors.length} error(s).</Text>
            {result.errors.map((e) => <Text key={e} style={{ fontSize: 12, color: colors.dangerText }}>• {e}</Text>)}
            {result.rows.length > 0 && result.errors.length === 0 && (
              <Button label={`Import ${result.rows.length} products`} icon="check" onPress={() => importer.mutate(result.rows, { onSuccess: (n) => { showToast(`${n} products imported.`); setText(""); setResult(null); } })} disabled={importer.isPending} />
            )}
          </View>
        )}
      </AdminCard>
    </AdminScroll>
  );
}
