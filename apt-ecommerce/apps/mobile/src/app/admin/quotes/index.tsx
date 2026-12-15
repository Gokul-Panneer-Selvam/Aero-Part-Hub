import { useState } from "react";
import { View } from "react-native";
import { Feather } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { useQuotes } from "@aeroparthub/data";
import { colors } from "@aeroparthub/design-tokens";
import { AdminCard, AdminHeading, AdminScroll, AdminSearch, ListRow, PillTabs } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Empty, Pill } from "@/components/ui";

export default function AdminQuotes() {
  const router = useRouter();
  const { data: quotes = [], isLoading } = useQuotes();
  const [tab, setTab] = useState("New requests");
  const [query, setQuery] = useState("");
  const isNew = (s: string) => s === "Needs review";
  const count = (t: string) => quotes.filter((q) => (t === "New requests" ? isNew(q.status) : !isNew(q.status))).length;
  const q = query.trim().toLowerCase();
  const visible = quotes
    .filter((item) => (tab === "New requests" ? isNew(item.status) : !isNew(item.status)))
    .filter((item) => !q || [item.id, item.company, item.contact, item.product].some((v) => v.toLowerCase().includes(q)));

  return (
    <AdminScroll>
      <AdminHeading title="Bulk quote requests" subtitle="Review requests from business buyers and prepare a tailored quote." />
      <AdminSearch value={query} onChangeText={setQuery} placeholder="Search quote ID, company, contact, product…" />
      <PillTabs tabs={["New requests", "Fulfilled"].map((t) => ({ id: t, label: t, count: count(t) }))} active={tab} onChange={setTab} />
      <AdminCard title={tab} subtitle={`${visible.length} requests`} flush>
        {isLoading ? <View style={{ padding: 14 }}><Empty icon="loader" title="Loading quotes…" /></View> : visible.length === 0 ? <View style={{ padding: 14 }}><Empty icon="file-text" title="No requests here" /></View> : visible.map((item, i) => (
          <ListRow key={item.id} last={i === visible.length - 1} onPress={() => router.push(`/admin/quotes/${item.id}` as never)}>
            <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}><Text style={{ fontWeight: "700", color: colors.ink }}>{item.id}</Text><View style={{ flexDirection: "row", gap: 8, alignItems: "center" }}><Pill>{item.status}</Pill><Feather name="chevron-right" size={15} color={colors.muted} /></View></View>
            <Text style={{ fontWeight: "600", color: colors.ink, fontSize: 13 }}>{item.company}</Text>
            <Text style={{ fontSize: 11, color: colors.muted }}>{item.contact} · {item.email}</Text>
            <Text style={{ fontSize: 12, color: colors.ink }}>{item.product} × {item.quantity}</Text>
            <Text style={{ fontSize: 11, color: colors.muted }}>{item.timeline} · GSTIN {item.gstin || "—"} · {item.date}</Text>
          </ListRow>
        ))}
      </AdminCard>
    </AdminScroll>
  );
}
