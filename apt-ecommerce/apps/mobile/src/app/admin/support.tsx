import { useState } from "react";
import { Pressable, StyleSheet, View } from "react-native";
import { useRouter } from "expo-router";
import { useResolveTicket, useSupportTickets } from "@aeroparthub/data";
import { colors, radii } from "@aeroparthub/design-tokens";
import { useUiStore } from "@aeroparthub/store";
import { AdminCard, AdminHeading, AdminScroll, ListRow } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Button, Empty, Pill } from "@/components/ui";

export default function AdminSupport() {
  const router = useRouter();
  const showToast = useUiStore((s) => s.showToast);
  const { data: tickets = [], isLoading } = useSupportTickets();
  const resolve = useResolveTicket();
  const [activeId, setActiveId] = useState<string | null>(null);
  const active = tickets.find((t) => t.id === activeId) ?? tickets[0];
  const open = tickets.filter((t) => t.status !== "Resolved").length;

  return (
    <AdminScroll>
      <AdminHeading title="Support ticket queue" subtitle="Order-linked requests from customers. Newest first." />
      <AdminCard title="Open tickets" subtitle={`${tickets.length} tickets`} right={<Pill>{`${open} open`}</Pill>} flush>
        {isLoading ? <View style={{ padding: 14 }}><Empty icon="loader" title="Loading tickets…" /></View> : tickets.length === 0 ? <View style={{ padding: 14 }}><Empty icon="life-buoy" title="No support tickets" /></View> : tickets.map((t, i) => (
          <ListRow key={t.id} last={i === tickets.length - 1} onPress={() => setActiveId(t.id)}>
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
            <Text style={{ fontSize: 12, color: colors.muted, lineHeight: 18 }}>Customer asked for help with this order and requested a call from the support team.</Text>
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
