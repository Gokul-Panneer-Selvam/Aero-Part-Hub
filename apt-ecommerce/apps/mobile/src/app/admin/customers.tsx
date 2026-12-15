import { useState } from "react";
import { StyleSheet, View } from "react-native";
import { useCustomers } from "@aeroparthub/data";
import { colors } from "@aeroparthub/design-tokens";
import { formatMoney } from "@aeroparthub/utils";
import { AdminCard, AdminHeading, AdminScroll, AdminSearch, Chips, ListRow } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Empty, Pill } from "@/components/ui";

export default function AdminCustomers() {
  const { data: customers = [], isLoading } = useCustomers();
  const [query, setQuery] = useState("");
  const [type, setType] = useState<"All" | "Consumer" | "Business">("All");
  const q = query.trim().toLowerCase();
  const rows = customers.filter((c) => {
    if (type === "Business" && c.type !== "B2B") return false;
    if (type === "Consumer" && c.type === "B2B") return false;
    return !q || c.name.toLowerCase().includes(q) || c.email.toLowerCase().includes(q);
  });

  return (
    <AdminScroll>
      <AdminHeading title="Customers & B2B" subtitle="Consumer and business accounts with order history." />
      <AdminSearch value={query} onChangeText={setQuery} placeholder="Search customer name or email…" />
      <Chips options={[{ value: "All", label: "All" }, { value: "Consumer", label: "Consumer" }, { value: "Business", label: "Business" }]} value={type} onChange={(v) => setType(v as "All" | "Consumer" | "Business")} />
      <AdminCard title="Accounts" subtitle={`${rows.length} customers`} flush>
        {isLoading ? <View style={{ padding: 14 }}><Empty icon="loader" title="Loading customers…" /></View> : rows.map((c, i) => (
          <ListRow key={c.email} last={i === rows.length - 1}>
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
