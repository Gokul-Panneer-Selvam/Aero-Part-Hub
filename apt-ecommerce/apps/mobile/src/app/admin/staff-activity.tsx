import { View } from "react-native";
import { useAudit } from "@aeroparthub/data";
import { colors } from "@aeroparthub/design-tokens";
import { AdminCard, AdminHeading, AdminScroll, ListRow } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Empty } from "@/components/ui";

export default function StaffActivity() {
  const { data: entries = [], isLoading } = useAudit();
  return (
    <AdminScroll>
      <AdminHeading title="Staff activity" subtitle="Every admin change is recorded here, newest first." />
      <AdminCard title="Audit log" subtitle={`${entries.length} entries`} flush>
        {isLoading ? <View style={{ padding: 14 }}><Empty icon="loader" title="Loading activity…" /></View> : entries.map((e, i) => (
          <ListRow key={e.id} last={i === entries.length - 1}>
            <Text style={{ fontWeight: "700", color: colors.ink, fontSize: 13 }}>{e.action}</Text>
            <Text style={{ fontSize: 12, color: colors.ink }}>{e.detail}</Text>
            <Text style={{ fontSize: 11, color: colors.muted }}>{e.actor} · {e.at}</Text>
          </ListRow>
        ))}
      </AdminCard>
    </AdminScroll>
  );
}
