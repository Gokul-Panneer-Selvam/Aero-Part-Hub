import { View } from "react-native";
import { useAbandonedCarts, useRemindCart } from "@aeroparthub/data";
import { colors } from "@aeroparthub/design-tokens";
import { useUiStore } from "@aeroparthub/store";
import { formatMoney } from "@aeroparthub/utils";
import { AdminCard, AdminHeading, AdminScroll, ListRow, MiniButton } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Empty, Pill } from "@/components/ui";

export default function AbandonedCarts() {
  const showToast = useUiStore((s) => s.showToast);
  const { data: carts = [], isLoading } = useAbandonedCarts();
  const remind = useRemindCart();
  return (
    <AdminScroll>
      <AdminHeading title="Abandoned carts" subtitle={`${carts.length} carts worth ${formatMoney(carts.reduce((s, c) => s + c.value, 0))} were left behind.`} />
      <AdminCard title="Carts" flush>
        {isLoading ? <View style={{ padding: 14 }}><Empty icon="loader" title="Loading carts…" /></View> : carts.map((c, i) => (
          <ListRow key={c.id} last={i === carts.length - 1}>
            <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}><Text style={{ fontWeight: "700", color: colors.ink }}>{c.customer}</Text><Text style={{ fontWeight: "700", color: colors.ink }}>{formatMoney(c.value)}</Text></View>
            <Text style={{ fontSize: 11, color: colors.muted }}>{c.email} · {c.lastActive}</Text>
            <Text style={{ fontSize: 12, color: colors.ink }}>{c.items}</Text>
            <View style={{ flexDirection: "row" }}>{c.reminded ? <Pill>Reminded</Pill> : <MiniButton label="Send reminder" icon="send" onPress={() => remind.mutate(c.id, { onSuccess: () => showToast(`Reminder sent to ${c.email}.`) })} />}</View>
          </ListRow>
        ))}
      </AdminCard>
    </AdminScroll>
  );
}
