import { Image, Pressable, StyleSheet, View } from "react-native";
import { Text } from "@/components/text";
import { Feather } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { useMyOrders } from "@aeroparthub/data";
import { colors, radii } from "@aeroparthub/design-tokens";
import { formatPaise } from "@aeroparthub/types";
import { errorMessage } from "@aeroparthub/utils";
import { Crumbs, PageHeading, StoreScroll } from "@/components/chrome";
import { Button, Card, Empty, Pill } from "@/components/ui";
import { mediaSource } from "@/lib/images";

const STATUS_LABELS: Record<string, string> = {
  placed: "Ordered",
  processing: "Processing",
  packed: "Packed",
  shipped: "Shipped",
  delivered: "Delivered",
  cancelled: "Cancelled",
  replaced: "Replaced",
};
const statusLabel = (s: string) => STATUS_LABELS[s.toLowerCase()] ?? s.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());

export default function Orders() {
  const router = useRouter();
  const { data: orders = [], isLoading, error } = useMyOrders();

  return (
    <StoreScroll>
      <Crumbs trail={[{ label: "Orders & tracking" }]} />
      <PageHeading title="Orders & tracking" subtitle="Your recent orders. Select an order to see its details." />
      <Card style={{ padding: 0, overflow: "hidden" }}>
        <View style={styles.head}><Text style={styles.h2}>Your orders</Text><Text style={{ fontSize: 11, color: colors.muted }}>{orders.length} {orders.length === 1 ? "order" : "orders"} · Select any order for details</Text></View>
        {isLoading ? (
          <View style={{ padding: 14 }}><Empty icon="loader" title="Loading your orders…" /></View>
        ) : error ? (
          <View style={{ padding: 14 }}><Empty icon="lock" title="Sign in to view your orders" hint={errorMessage(error)} action={<Button label="Sign in" onPress={() => router.push("/login")} />} /></View>
        ) : orders.length === 0 ? (
          <View style={{ padding: 14 }}><Empty icon="package" title="No orders yet" hint="Your AeroPartHub orders will appear here after checkout." action={<Button label="Explore products" onPress={() => router.push({ pathname: "/products", params: { source: "browse" } })} />} /></View>
        ) : orders.map((order) => {
          const thumb = mediaSource(order.thumbnail);
          return (
            <Pressable key={order.id} style={styles.row} onPress={() => router.push(`/orders/${order.orderNumber}`)} accessibilityRole="button" accessibilityLabel={`View order ${order.orderNumber}`}>
              <View style={styles.thumb}>{thumb ? <Image source={thumb} style={{ width: "80%", height: "80%" }} resizeMode="contain" /> : <Feather name="package" size={20} color={colors.muted} />}</View>
              <View style={{ flex: 1, gap: 2 }}>
                <Text style={styles.kicker}>ORDER</Text>
                <Text style={{ fontWeight: "700", color: colors.ink }}>{order.orderNumber} <Text style={{ fontWeight: "400", color: colors.muted, fontSize: 12 }}>· {new Date(order.placedAt).toLocaleDateString("en-IN")}</Text></Text>
                <Text style={{ fontSize: 12, color: colors.ink }} numberOfLines={1}>{order.headline}</Text>
                <Text style={{ fontSize: 11, color: colors.muted }}>{order.itemCount} {order.itemCount === 1 ? "item" : "items"} · {formatPaise(order.totalPaise)}</Text>
              </View>
              <View style={{ alignItems: "flex-end", gap: 6 }}><Pill>{statusLabel(order.status)}</Pill><Feather name="arrow-right" size={16} color={colors.muted} /></View>
            </Pressable>
          );
        })}
      </Card>
    </StoreScroll>
  );
}

const styles = StyleSheet.create({
  head: { padding: 14, borderBottomWidth: 1, borderBottomColor: colors.border, gap: 2 },
  h2: { fontSize: 17, fontWeight: "700", color: colors.ink },
  kicker: { fontSize: 9, fontWeight: "700", letterSpacing: 1, color: colors.muted },
  row: { flexDirection: "row", gap: 12, alignItems: "center", padding: 14, borderBottomWidth: 1, borderBottomColor: "#eef0f6" },
  thumb: { width: 58, height: 58, borderRadius: radii.md, backgroundColor: "#e8edf9", alignItems: "center", justifyContent: "center" },
});
