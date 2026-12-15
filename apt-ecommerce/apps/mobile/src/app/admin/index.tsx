import { useState } from "react";
import { Pressable, View } from "react-native";
import { Feather } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { useCustomers, useOrders, useProducts, useQuotes } from "@aeroparthub/data";
import { colors } from "@aeroparthub/design-tokens";
import { useAdminStore } from "@aeroparthub/store";
import { ORDER_STATUSES, canOpen, formatMoney, stockState } from "@aeroparthub/utils";
import { AdminCard, AdminHeading, AdminScroll, BarRow, Chips, KpiCard, ListRow } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Empty, Pill } from "@/components/ui";

export default function AdminOverview() {
  const router = useRouter();
  const session = useAdminStore((s) => s.session);
  const role = session?.role ?? "Support";
  const { data: products = [], isLoading } = useProducts();
  const { data: orders = [] } = useOrders();
  const { data: customers = [] } = useCustomers();
  const { data: quotes = [] } = useQuotes();
  const [window, setWindow] = useState<"7 days" | "30 days" | "Quarter">("30 days");

  const nonCancelled = orders.filter((o) => o.status !== "Cancelled");
  const revenue = nonCancelled.reduce((sum, o) => sum + o.total, 0);
  const pending = orders.filter((o) => o.status === "Ordered" || o.status === "Processing" || o.status === "Packed").length;
  const low = products.filter((p) => stockState(p.stock, p.threshold) !== "Available");
  const newQuotes = quotes.filter((q) => q.status === "Needs review").length;
  const statuses = ORDER_STATUSES.map((s) => ({ s, n: orders.filter((o) => o.status === s).length }));
  const top = [...products].sort((a, b) => b.reviews - a.reviews).slice(0, 4);

  const alert = (icon: keyof typeof Feather.glyphMap, label: string, href: string, allowed: boolean) => allowed && (
    <Pressable key={label} onPress={() => router.push(href as never)} style={{ flexDirection: "row", alignItems: "center", gap: 10, paddingVertical: 10 }} accessibilityRole="link">
      <Feather name={icon} size={14} color={colors.violet} /><Text style={{ flex: 1, fontSize: 13, color: colors.ink }}>{label}</Text><Feather name="chevron-right" size={13} color={colors.muted} />
    </Pressable>
  );

  return (
    <AdminScroll>
      <AdminHeading title={`Welcome, ${session?.name.split(" ")[0] ?? "team"}.`} subtitle="Here’s what’s happening across the AeroPartHub workshop." />
      <Chips options={[{ value: "7 days", label: "7 days" }, { value: "30 days", label: "30 days" }, { value: "Quarter", label: "Quarter" }]} value={window} onChange={(v) => setWindow(v as "7 days" | "30 days" | "Quarter")} />
      {isLoading ? <Empty icon="loader" title="Loading overview…" /> : (
        <>
          <View style={{ gap: 12 }}>
            <KpiCard label={`Order revenue (${window})`} value={formatMoney(revenue)} hint={`${nonCancelled.length} non-cancelled orders`} icon="credit-card" />
            <KpiCard label="Orders" value={String(orders.length)} hint={`${pending} awaiting dispatch`} icon="shopping-bag" />
            <KpiCard label="Customers" value={String(customers.length)} hint={`${customers.filter((c) => c.type === "B2B").length} business accounts`} icon="users" />
            <KpiCard label="Low / out of stock" value={String(low.length).padStart(2, "0")} hint="Below threshold" icon="alert-circle" />
            <KpiCard label="Quote requests" value={String(newQuotes).padStart(2, "0")} hint="Need review" icon="file-text" />
          </View>

          {canOpen(role, "orders") && (
            <AdminCard title="Order status" right={<Pressable onPress={() => router.push("/admin/orders" as never)}><Text style={{ fontSize: 12, fontWeight: "700", color: colors.violet }}>View queue →</Text></Pressable>}>
              {statuses.map(({ s, n }) => <BarRow key={s} label={s} value={String(n)} percent={orders.length ? (n / orders.length) * 100 : 0} />)}
            </AdminCard>
          )}
          <AdminCard title="Most reviewed products" subtitle="Customer reviews">
            {top.map((p, i) => <BarRow key={p.id} label={p.brand} value={String(p.reviews)} percent={92 - i * 16} />)}
          </AdminCard>
          <AdminCard title="Needs attention">
            {alert("alert-circle", `${low.length} products below threshold`, "/admin/inventory", canOpen(role, "inventory"))}
            {alert("package", `${pending} orders await dispatch`, "/admin/orders", canOpen(role, "orders"))}
            {alert("file-text", `${newQuotes} bulk quotes need review`, "/admin/quotes", canOpen(role, "quotes"))}
          </AdminCard>

          {canOpen(role, "orders") && (
            <AdminCard title="Latest orders" flush right={<Pressable onPress={() => router.push("/admin/orders" as never)}><Text style={{ fontSize: 12, fontWeight: "700", color: colors.violet }}>All orders →</Text></Pressable>}>
              {orders.slice(0, 5).map((o, i, arr) => (
                <ListRow key={o.id} last={i === arr.length - 1} onPress={() => router.push(`/admin/orders/${o.id}` as never)}>
                  <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}><Text style={{ fontWeight: "700", color: colors.ink }}>{o.id}</Text><Pill>{o.status}</Pill></View>
                  <Text style={{ fontSize: 12, color: colors.muted }}>{o.customer} · {o.date}</Text>
                  <Text style={{ fontSize: 12, color: colors.muted }}>{o.payment}</Text>
                  <Text style={{ fontWeight: "700", color: colors.ink }}>{formatMoney(o.total)}</Text>
                </ListRow>
              ))}
            </AdminCard>
          )}
        </>
      )}
    </AdminScroll>
  );
}
