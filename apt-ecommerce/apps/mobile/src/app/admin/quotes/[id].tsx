import { StyleSheet, View } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { useQuotes, useRespondToQuote } from "@aeroparthub/data";
import { colors, radii } from "@aeroparthub/design-tokens";
import { useUiStore } from "@aeroparthub/store";
import { AdminCard, AdminHeading, AdminScroll } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Button, Empty, Pill } from "@/components/ui";

const Detail = ({ label, value }: { label: string; value: string }) => <View style={{ gap: 1 }}><Text style={{ fontSize: 11, color: colors.muted }}>{label}</Text><Text style={{ fontSize: 13, fontWeight: "700", color: colors.ink }}>{value}</Text></View>;

export default function AdminQuoteDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const showToast = useUiStore((s) => s.showToast);
  const { data: quotes = [], isLoading } = useQuotes();
  const respond = useRespondToQuote();
  const quote = quotes.find((q) => q.id === id);

  if (isLoading) return <AdminScroll><Empty icon="loader" title="Loading quote…" /></AdminScroll>;
  if (!quote) return <AdminScroll><Empty icon="file-text" title={`Quote ${id} not found`} action={<Button label="Back to requests" onPress={() => router.replace("/admin/quotes" as never)} />} /></AdminScroll>;

  return (
    <AdminScroll>
      <AdminHeading title="Bulk quote requests" subtitle="Review requests from business buyers and prepare a tailored quote." />
      <Button label="Back to requests" icon="chevron-left" variant="ghost" onPress={() => router.replace("/admin/quotes" as never)} style={{ alignSelf: "flex-start" }} />
      <AdminCard title={quote.company} subtitle={`CUSTOMER SUBMISSION · ${quote.id} · ${quote.date}`} right={<Pill>{quote.status}</Pill>}>
        <Detail label="Contact person" value={quote.contact} /><Detail label="Email" value={quote.email} /><Detail label="Phone" value={quote.phone} /><Detail label="GSTIN" value={quote.gstin || "Not provided"} />
        <Detail label="Requested product / build" value={quote.product} /><Detail label="Quantity" value={`${quote.quantity} units`} /><Detail label="Delivery timeline" value={quote.timeline} /><Detail label="Delivery location" value={quote.deliveryLocation || "Not provided"} />
        <View style={styles.notes}><Text style={{ fontSize: 11, color: colors.muted }}>Request details submitted by customer</Text><Text style={{ fontSize: 13, color: colors.ink, lineHeight: 19 }}>{quote.notes || "No notes."}</Text></View>
        {quote.status === "Needs review" && (
          <Button label="Prepare and send quote" icon="arrow-right" disabled={respond.isPending} onPress={() => respond.mutate(quote.id, { onSuccess: () => { showToast("Quote response recorded and moved to Fulfilled."); router.replace("/admin/quotes" as never); } })} />
        )}
      </AdminCard>
    </AdminScroll>
  );
}

const styles = StyleSheet.create({ notes: { backgroundColor: colors.surfaceTint, borderRadius: radii.md, padding: 12, gap: 4 } });
