import { useState } from "react";
import { Pressable, StyleSheet, View } from "react-native";
import { useRouter } from "expo-router";
import { useResolveTicket, useSupportTickets } from "@aeroparthub/data";
import { colors, radii } from "@aeroparthub/design-tokens";
import { useUiStore } from "@aeroparthub/store";
import { AdminCard, AdminHeading, AdminScroll, AdminSearch, ListRow, PillTabs } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Button, Empty, Pill } from "@/components/ui";

export default function AdminSupport() {
  const router = useRouter();
  const showToast = useUiStore((s) => s.showToast);
  const { data: tickets = [], isLoading } = useSupportTickets();
  const resolve = useResolveTicket();
  const [tab, setTab] = useState("New tickets");
  const [query, setQuery] = useState("");
  const [activeId, setActiveId] = useState<string | null>(null);
  const inTab = (t: string) => tickets.filter((x) => (t === "New tickets" ? x.status !== "Resolved" : x.status === "Resolved"));
  const q = query.trim().toLowerCase();
  const visible = inTab(tab).filter((x) => !q || [x.id, x.customer, x.issue, x.orderId].some((v) => v.toLowerCase().includes(q)));
  const active = tickets.find((t) => t.id === activeId) ?? visible[0];

  return (
    <AdminScroll>
      <AdminHeading title="Tickets" subtitle="Order-linked requests from customers. Newest first." />
      <AdminSearch value={query} onChangeText={setQuery} placeholder="Search ticket ID, customer, order, issue…" />
      <PillTabs tabs={["New tickets", "Resolved tickets"].map((t) => ({ id: t, label: t, count: inTab(t).length }))} active={tab} onChange={setTab} />
      <AdminCard title={tab} subtitle={`${visible.length} tickets`} flush>
        {isLoading ? <View style={{ padding: 14 }}><Empty icon="loader" title="Loading tickets…" /></View> : visible.length === 0 ? <View style={{ padding: 14 }}><Empty icon="life-buoy" title="No tickets in this view" /></View> : visible.map((t, i) => (
          <ListRow key={t.id} last={i === visible.length - 1} onPress={() => setActiveId(t.id)}>
            <View style={[styles.ticket, active?.id === t.id && styles.ticketActive]}>
              <View style={{ flex: 1 }}><Text style={{ fontWeight: "700", color: colors.ink, fontSize: 13 }}>{t.id} · {t.customer}</Text><Text style={{ fontSize: 11, color: colors.muted }}>{t.issue} · {t.time}</Text></View>
              <Pill>{t.status}</Pill>
            </View>
          </ListRow>
        ))}
      </AdminCard>

      {active && (
        <AdminCard title={`Ticket ${active.id}`} subtitle={`Order-linked support · ${active.orderId}`} right={<Pill>{active.status}</Pill>}>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
            <View style={styles.avatar}><Text style={{ color: "#fff", fontWeight: "700", fontSize: 12 }}>{active.customer.split(" ").map((p) => p[0]).slice(0, 2).join("")}</Text></View>
            <View style={{ flex: 1 }}><Text style={{ fontWeight: "700", color: colors.ink }}>{active.customer}</Text><Text style={{ fontSize: 11, color: colors.muted }}>{active.email} · Order {active.orderId}</Text></View>
            <Pressable style={styles.mini} onPress={() => router.push(`/admin/orders/${active.orderId}` as never)} accessibilityRole="link"><Text style={{ fontSize: 12, fontWeight: "600", color: colors.ink }}>View order</Text></Pressable>
          </View>
          <View style={styles.summary}>
            <Text style={{ fontSize: 10, fontWeight: "700", letterSpacing: 1.3, color: colors.violet }}>CUSTOMER REQUEST</Text>
            <Text style={{ fontWeight: "700", color: colors.ink }}>{active.issue}</Text>
            <Text style={{ fontSize: 12, color: colors.muted, lineHeight: 18 }}>Customer asked for help with order {active.orderId} ({active.time}).</Text>
          </View>
          <Button label="Reply to customer" icon="message-square" onPress={() => showToast(`Reply composer opened for ${active.id}.`)} />
          {active.status !== "Resolved" && <Button label="Resolve ticket" icon="check" variant="ghost" onPress={() => resolve.mutate(active.id, { onSuccess: () => showToast(`${active.id} resolved.`) })} />}
        </AdminCard>
      )}
    </AdminScroll>
  );
}

const styles = StyleSheet.create({
  ticket: { flexDirection: "row", alignItems: "center", gap: 10 },
  ticketActive: { opacity: 1 },
  avatar: { width: 40, height: 40, borderRadius: 20, backgroundColor: colors.violet, alignItems: "center", justifyContent: "center" },
  mini: { paddingVertical: 7, paddingHorizontal: 12, borderRadius: radii.md, borderWidth: 1, borderColor: colors.border },
  summary: { backgroundColor: colors.surfaceTint, borderRadius: radii.md, padding: 12, gap: 4 },
});
