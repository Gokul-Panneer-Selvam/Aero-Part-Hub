import { StyleSheet, View } from "react-native";
import { useCustomers } from "@aeroparthub/data";
import { colors } from "@aeroparthub/design-tokens";
import { formatMoney } from "@aeroparthub/utils";
import { AdminCard, AdminHeading, AdminScroll, ListRow } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Empty, Pill } from "@/components/ui";

export default function AdminCustomers() {
  const { data: customers = [], isLoading } = useCustomers();
  return (
    <AdminScroll>
      <AdminHeading title="Customers & B2B" subtitle="Consumer and business accounts with order history." />
      <AdminCard title="Accounts" subtitle={`${customers.length} customers`} flush>
        {isLoading ? <View style={{ padding: 14 }}><Empty icon="loader" title="Loading customers…" /></View> : customers.map((c, i) => (
          <ListRow key={c.email} last={i === customers.length - 1}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
              <View style={styles.avatar}><Text style={{ color: "#fff", fontWeight: "700", fontSize: 12 }}>{c.initials}</Text></View>
              <View style={{ flex: 1 }}><Text style={{ fontWeight: "700", color: colors.ink }}>{c.name}</Text><Text style={{ fontSize: 11, color: colors.muted }}>{c.email}</Text></View>
              <Pill>{c.type === "B2B" ? "Business" : "Consumer"}</Pill>
            </View>
            <Text style={{ fontSize: 12, color: colors.muted }}>{c.orders} orders · {formatMoney(c.value)} lifetime value</Text>
          </ListRow>
        ))}
      </AdminCard>
    </AdminScroll>
  );
}

const styles = StyleSheet.create({ avatar: { width: 40, height: 40, borderRadius: 20, backgroundColor: colors.violet, alignItems: "center", justifyContent: "center" } });
