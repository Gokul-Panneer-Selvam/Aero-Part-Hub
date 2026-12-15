import { useState } from "react";
import { View } from "react-native";
import { useAudit } from "@aeroparthub/data";
import { colors } from "@aeroparthub/design-tokens";
import { AdminCard, AdminHeading, AdminScroll, AdminSearch, ListRow } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Empty } from "@/components/ui";

export default function StaffActivity() {
  const { data: entries = [], isLoading } = useAudit();
  const [query, setQuery] = useState("");
  const q = query.trim().toLowerCase();
  const rows = q ? entries.filter((e) => [e.actor, e.action, e.detail].some((v) => v.toLowerCase().includes(q))) : entries;
  return (
    <AdminScroll>
      <AdminHeading title="Staff activity" subtitle="Every admin change is recorded here, newest first." />
      <AdminSearch value={query} onChangeText={setQuery} placeholder="Search actor, action, details…" />
      <AdminCard title="Audit log" subtitle={`${rows.length} entries`} flush>
        {isLoading ? <View style={{ padding: 14 }}><Empty icon="loader" title="Loading activity…" /></View> : rows.map((e, i) => (
          <ListRow key={e.id} last={i === rows.length - 1}>
            <Text style={{ fontWeight: "700", color: colors.ink, fontSize: 13 }}>{e.action}</Text>
            <Text style={{ fontSize: 12, color: colors.ink }}>{e.detail}</Text>
            <Text style={{ fontSize: 11, color: colors.muted }}>{e.actor} · {e.at}</Text>
          </ListRow>
        ))}
      </AdminCard>
    </AdminScroll>
  );
}
