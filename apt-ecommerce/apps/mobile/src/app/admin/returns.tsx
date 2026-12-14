import { View } from "react-native";
import { useReplacements, useUpdateReplacementStatus } from "@aeroparthub/data";
import { colors } from "@aeroparthub/design-tokens";
import { useUiStore } from "@aeroparthub/store";
import { AdminCard, AdminHeading, AdminScroll, ListRow } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Button, Empty, Pill } from "@/components/ui";

export default function AdminReturns() {
  const showToast = useUiStore((s) => s.showToast);
  const { data: requests = [], isLoading } = useReplacements();
  const update = useUpdateReplacementStatus();

  return (
    <AdminScroll>
      <AdminHeading title="Returns & replacements" subtitle="Review replacement requests raised from customer orders." />
      <AdminCard title="Replacement requests" subtitle={`${requests.length} requests`} flush>
        {isLoading ? <View style={{ padding: 14 }}><Empty icon="loader" title="Loading requests…" /></View> : requests.length === 0 ? (
          <View style={{ padding: 14 }}><Empty icon="rotate-ccw" title="No replacement requests yet" hint="Requests raised from a customer’s order page appear here." /></View>
        ) : requests.map((r, i) => (
          <ListRow key={r.id} last={i === requests.length - 1}>
            <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}><Text style={{ fontWeight: "700", color: colors.ink }}>{r.id}</Text><Pill>{r.status}</Pill></View>
            <Text style={{ fontSize: 11, color: colors.muted }}>{r.replacementOrderId} · {r.submittedAt} · order {r.orderId}</Text>
            <Text style={{ fontSize: 13, color: colors.ink }}>{r.customer} · {r.reason}</Text>
            <Text style={{ fontSize: 12, color: colors.muted }}>{r.description}</Text>
            <View style={{ flexDirection: "row", gap: 8, marginTop: 4 }}>
              <Button label="Approve" onPress={() => update.mutate({ id: r.id, status: "Replacement approved" }, { onSuccess: () => showToast(`${r.id} approved.`) })} style={{ flex: 1, paddingVertical: 9 }} />
              <Button label="Need info" variant="ghost" onPress={() => update.mutate({ id: r.id, status: "Information needed" }, { onSuccess: () => showToast(`More information requested for ${r.id}.`) })} style={{ flex: 1, paddingVertical: 9 }} />
            </View>
          </ListRow>
        ))}
      </AdminCard>
    </AdminScroll>
  );
}
