import { useState } from "react";
import { View } from "react-native";
import { useRouter } from "expo-router";
import { useProducts } from "@aeroparthub/data";
import { colors } from "@aeroparthub/design-tokens";
import { useUiStore } from "@aeroparthub/store";
import { stockState } from "@aeroparthub/utils";
import { AdminCard, AdminHeading, AdminScroll, ListRow, MiniButton } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Empty, Pill } from "@/components/ui";

export default function AdminAlerts() {
  const router = useRouter();
  const showToast = useUiStore((s) => s.showToast);
  const { data: products = [], isLoading } = useProducts();
  const [done, setDone] = useState<number[]>([]);
  const alerts = products.filter((p) => stockState(p.stock, p.threshold) !== "Available").sort((a, b) => a.stock - b.stock);
  return (
    <AdminScroll>
      <AdminHeading title="Alerts" subtitle={`${alerts.filter((a) => !done.includes(a.id)).length} products need attention.`} />
      <AdminCard title="Low and out-of-stock" flush>
        {isLoading ? <View style={{ padding: 14 }}><Empty icon="loader" title="Loading alerts…" /></View> : alerts.length === 0 ? <View style={{ padding: 14 }}><Empty icon="check-circle" title="All stock is healthy" /></View> : alerts.map((p, i) => (
          <ListRow key={p.id} last={i === alerts.length - 1}>
            <View style={{ opacity: done.includes(p.id) ? 0.5 : 1, gap: 6 }}>
              <View style={{ flexDirection: "row", justifyContent: "space-between", gap: 8 }}><View style={{ flex: 1 }}><Text style={{ fontWeight: "700", color: colors.ink, fontSize: 13 }} numberOfLines={2}>{p.name}</Text><Text style={{ fontSize: 11, color: colors.muted }}>{p.sku} · {p.stock} on hand · threshold {p.threshold}</Text></View><Pill>{stockState(p.stock, p.threshold)}</Pill></View>
              <View style={{ flexDirection: "row", gap: 8 }}>
                <MiniButton label="Record stock" onPress={() => router.push("/admin/incoming-stock" as never)} />
                <MiniButton label="Acknowledge" onPress={() => { setDone((d) => [...d, p.id]); showToast(`Alert for ${p.sku} acknowledged.`); }} />
              </View>
            </View>
          </ListRow>
        ))}
      </AdminCard>
    </AdminScroll>
  );
}
