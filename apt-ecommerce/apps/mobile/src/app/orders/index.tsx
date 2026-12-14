import { Image, Pressable, StyleSheet, View } from "react-native";
import { Text } from "@/components/text";
import { Feather } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { useOrders, useStoreCatalog } from "@aeroparthub/data";
import { colors, radii } from "@aeroparthub/design-tokens";
import { formatMoney, getOrderLines } from "@aeroparthub/utils";
import { Crumbs, PageHeading, StoreScroll } from "@/components/chrome";
import { Button, Card, Empty, Pill } from "@/components/ui";
import { productImage } from "@/lib/images";

export default function Orders() {
  const router = useRouter();
  const { data: orders = [], isLoading } = useOrders();
  const { products } = useStoreCatalog();

  return (
    <StoreScroll>
      <Crumbs trail={[{ label: "Orders & tracking" }]} />
      <PageHeading title="Orders & tracking" subtitle="Your recent orders. Select an order to see its details." />
      <Card style={{ padding: 0, overflow: "hidden" }}>
        <View style={styles.head}><Text style={styles.h2}>Your orders</Text><Text style={{ fontSize: 11, color: colors.muted }}>{orders.length} {orders.length === 1 ? "order" : "orders"} · Select any order for details</Text></View>
        {isLoading ? <View style={{ padding: 14 }}><Empty icon="loader" title="Loading your orders…" /></View> : orders.length === 0 ? (
          <View style={{ padding: 14 }}><Empty icon="package" title="No orders yet" hint="Your AeroPartHub orders will appear here after checkout." action={<Button label="Explore products" onPress={() => router.push({ pathname: "/products", params: { source: "browse" } })} />} /></View>
        ) : orders.map((order) => {
          const lines = getOrderLines(order, products);
          const product = lines[0]?.product;
          const qty = lines.reduce((s, l) => s + l.quantity, 0);
          return (
            <Pressable key={order.id} style={styles.row} onPress={() => router.push(`/orders/${order.id}`)} accessibilityRole="button" accessibilityLabel={`View order ${order.id}`}>
              <View style={styles.thumb}>{product ? <Image source={productImage(product)} style={{ width: "80%", height: "80%" }} resizeMode="contain" /> : <Feather name="package" size={20} color={colors.muted} />}</View>
              <View style={{ flex: 1, gap: 2 }}>
                <Text style={styles.kicker}>ORDER</Text>
                <Text style={{ fontWeight: "700", color: colors.ink }}>{order.id} <Text style={{ fontWeight: "400", color: colors.muted, fontSize: 12 }}>· {order.date}</Text></Text>
                <Text style={{ fontSize: 12, color: colors.ink }} numberOfLines={1}>{lines.length > 1 ? `${lines.length} products` : lines[0]?.name ?? order.item}</Text>
                <Text style={{ fontSize: 11, color: colors.muted }}>{qty} {qty === 1 ? "item" : "items"} · {formatMoney(order.total)}</Text>
              </View>
              <View style={{ alignItems: "flex-end", gap: 6 }}><Pill>{order.status}</Pill><Feather name="arrow-right" size={16} color={colors.muted} /></View>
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
