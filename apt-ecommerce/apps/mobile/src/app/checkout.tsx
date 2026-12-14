import { useMemo, useState } from "react";
import { Pressable, StyleSheet, View } from "react-native";
import { Text } from "@/components/text";
import { Feather } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { usePlaceOrder, useStoreCatalog } from "@aeroparthub/data";
import { colors, radii } from "@aeroparthub/design-tokens";
import { useAccountStore, useCartStore, useCheckoutStore, useUiStore } from "@aeroparthub/store";
import type { Address } from "@aeroparthub/types";
import { buildCartLines, computeCartTotals, formatMoney } from "@aeroparthub/utils";
import { Crumbs, PageHeading, StoreScroll } from "@/components/chrome";
import { Button, Card, Empty, Pill } from "@/components/ui";

const METHODS = [{ name: "UPI", icon: "smartphone" }, { name: "Credit / debit card", icon: "credit-card" }, { name: "Netbanking", icon: "briefcase" }] as const;
const line = (a: Address) => `${a.line1}${a.line2 ? `, ${a.line2}` : ""}`;

export default function Checkout() {
  const router = useRouter();
  const showToast = useUiStore((s) => s.showToast);
  const { products } = useStoreCatalog();
  const items = useCartStore((s) => s.items);
  const couponApplied = useCartStore((s) => s.couponApplied);
  const clearCart = useCartStore((s) => s.clear);
  const profile = useAccountStore((s) => s.profile);
  const addresses = useAccountStore((s) => s.addresses);
  const setPlacedOrder = useCheckoutStore((s) => s.setPlacedOrder);
  const placeOrder = usePlaceOrder();

  const lines = useMemo(() => buildCartLines(products, items), [products, items]);
  const totals = computeCartTotals(lines, couponApplied);
  const [step, setStep] = useState(0);
  const [addressId, setAddressId] = useState(addresses.find((a) => a.isDefault)?.id ?? addresses[0]?.id ?? 0);
  const [method, setMethod] = useState<string>("UPI");
  const [processing, setProcessing] = useState(false);
  const address = addresses.find((a) => a.id === addressId) ?? null;

  if (!lines.length && !processing) {
    return <StoreScroll><Empty icon="shopping-bag" title="Your cart is empty." action={<Button label="Back to shop" onPress={() => router.replace("/")} />} /></StoreScroll>;
  }

  const pay = () => {
    if (processing) return;
    if (!address) { setStep(0); return showToast("Choose a shipping address before placing your order."); }
    setProcessing(true);
    const label = `Razorpay Test · ${method}`;
    setTimeout(() => {
      placeOrder.mutate(
        { lines: lines.map((l) => ({ productId: l.product.id, quantity: l.quantity })), total: totals.total, paymentMethod: label, customerName: `${profile.firstName} ${profile.lastName}`, email: profile.email, shippingAddress: address, billingAddress: address },
        {
          onSuccess: (order) => {
            setPlacedOrder({ reference: order.id, total: totals.total, method: label, email: profile.email, shippingAddress: address, billingAddress: address });
            clearCart();
            router.replace("/order-success");
          },
          onSettled: () => setProcessing(false),
        },
      );
    }, 700);
  };

  return (
    <StoreScroll>
      <Crumbs trail={[{ label: "Secure checkout" }]} />
      <PageHeading title="Secure checkout" subtitle="Choose saved delivery details, then pay securely with our test provider." />

      <View style={styles.stepper}>
        {["Delivery", "Payment", "Review"].map((label, i) => (
          <View key={label} style={styles.step}>
            <View style={[styles.stepNum, i <= step && { backgroundColor: colors.violet }]}><Text style={{ color: i <= step ? "#fff" : colors.muted, fontWeight: "700", fontSize: 12 }}>{i + 1}</Text></View>
            <Text style={{ fontSize: 12, fontWeight: i === step ? "700" : "500", color: i === step ? colors.violet : colors.muted }}>{label}</Text>
          </View>
        ))}
      </View>

      <Card style={{ gap: 12 }}>
        <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
          <Text style={styles.h2}>{step === 0 ? "Delivery address" : step === 1 ? "Payment method" : "Review your order"}</Text>
          <Text style={{ fontSize: 11, color: colors.muted }}>Step {step + 1} of 3</Text>
        </View>

        {step === 0 && (
          <>
            <Text style={{ fontSize: 12, color: colors.muted }}>Select a saved address for delivery</Text>
            {addresses.map((a) => (
              <Pressable key={a.id} onPress={() => setAddressId(a.id)} style={[styles.option, addressId === a.id && styles.optionActive]} accessibilityRole="radio" accessibilityState={{ selected: addressId === a.id }}>
                <Feather name={addressId === a.id ? "check-circle" : "circle"} size={18} color={addressId === a.id ? colors.violet : colors.muted} />
                <View style={{ flex: 1, gap: 1 }}>
                  <Text style={{ fontWeight: "700", color: colors.ink }}>{a.type}{a.isDefault ? "  · Default" : ""}</Text>
                  <Text style={{ fontWeight: "600", color: colors.ink, fontSize: 13 }}>{a.recipient}</Text>
                  <Text style={styles.sub}>{line(a)}</Text><Text style={styles.sub}>{a.city}, {a.state} {a.postalCode}</Text><Text style={styles.sub}>{a.phone}</Text>
                </View>
              </Pressable>
            ))}
            <Text style={{ fontSize: 12, color: colors.muted }}>Billing details will match your selected delivery address. DTDC standard delivery · estimated 3–6 business days.</Text>
            <Button label="Continue to payment" icon="arrow-right" onPress={() => (address ? setStep(1) : showToast("Choose a shipping address to continue."))} />
          </>
        )}

        {step === 1 && (
          <>
            <View style={styles.notice}><Feather name="shield" size={16} color={colors.violet} /><Text style={{ flex: 1, fontSize: 12, color: colors.plum }}>Payments are simulated with the AeroPartHub mock provider. No real charge will be made.</Text></View>
            <View style={styles.provider}><View style={styles.providerIcon}><Feather name="credit-card" size={19} color={colors.violet} /></View><View style={{ flex: 1 }}><Text style={{ fontWeight: "700", color: colors.ink }}>Razorpay Test Checkout</Text><Text style={styles.sub}>Secure mock payment · test mode</Text></View><Pill>Test mode</Pill></View>
            {METHODS.map((m) => (
              <Pressable key={m.name} onPress={() => setMethod(m.name)} style={[styles.option, method === m.name && styles.optionActive]} accessibilityRole="radio" accessibilityState={{ selected: method === m.name }}>
                <Feather name={m.icon} size={18} color={colors.violet} />
                <View style={{ flex: 1 }}><Text style={{ fontWeight: "700", color: colors.ink }}>{m.name}</Text><Text style={styles.sub}>Available through the mock provider</Text></View>
                {method === m.name && <Feather name="check" size={16} color={colors.violet} />}
              </Pressable>
            ))}
            <View style={{ flexDirection: "row", gap: 10 }}><Button label="Back" variant="ghost" onPress={() => setStep(0)} /><Button label="Review order" icon="arrow-right" onPress={() => setStep(2)} style={{ flex: 1 }} /></View>
          </>
        )}

        {step === 2 && (
          <>
            {address && <View style={styles.reviewBox}><Text style={styles.kicker}>Shipping to</Text><Text style={{ fontWeight: "700", color: colors.ink }}>{address.recipient}</Text><Text style={styles.sub}>{line(address)}</Text><Text style={styles.sub}>{address.city}, {address.state} {address.postalCode}</Text></View>}
            <View style={styles.reviewBox}><Text style={styles.kicker}>Payment</Text><Text style={{ fontSize: 13, color: colors.ink }}>Paying with <Text style={{ fontWeight: "700" }}>{method}</Text> via Razorpay Test Checkout</Text></View>
            <Text style={styles.sub}>DTDC standard delivery · estimated 3–6 business days · tracking link sent by email.</Text>
            {lines.map(({ product, quantity }) => <View key={product.id} style={styles.summaryRow}><Text style={{ flex: 1, fontSize: 13, color: colors.ink }} numberOfLines={1}>{quantity} × {product.name}</Text><Text style={{ fontWeight: "700", color: colors.ink }}>{formatMoney(product.price * quantity)}</Text></View>)}
            <View style={{ flexDirection: "row", gap: 10 }}>
              <Button label="Change payment" variant="ghost" onPress={() => setStep(1)} />
              <Button label={processing ? "Processing payment…" : `Pay & place order · ${formatMoney(totals.total)}`} icon="lock" onPress={pay} disabled={processing} style={{ flex: 1 }} />
            </View>
          </>
        )}
      </Card>

      <Card style={{ gap: 8 }}>
        <Text style={styles.h2}>Order summary</Text>
        {lines.map(({ product, quantity }) => <View key={product.id} style={styles.summaryRow}><Text style={{ flex: 1, fontSize: 12, color: colors.muted }} numberOfLines={1}>{quantity} × {product.name}</Text><Text style={{ fontWeight: "700", color: colors.ink, fontSize: 12 }}>{formatMoney(product.price * quantity)}</Text></View>)}
        <View style={styles.summaryRow}><Text style={styles.sub}>Shipping · DTDC</Text><Text style={styles.val}>{totals.shipping ? formatMoney(totals.shipping) : "Free"}</Text></View>
        <View style={styles.summaryRow}><Text style={styles.sub}>GST</Text><Text style={styles.val}>{formatMoney(totals.tax)}</Text></View>
        <View style={styles.summaryRow}><Text style={styles.sub}>Discount</Text><Text style={styles.val}>{totals.discount ? `−${formatMoney(totals.discount)}` : "—"}</Text></View>
        <View style={styles.summaryRow}><Text style={{ fontWeight: "700", color: colors.ink }}>Total</Text><Text style={{ fontWeight: "700", fontSize: 18, color: colors.ink }}>{formatMoney(totals.total)}</Text></View>
        <Text style={{ fontSize: 11, color: colors.muted }}>🔒 Encrypted and PCI-aligned payment</Text>
      </Card>
    </StoreScroll>
  );
}

const styles = StyleSheet.create({
  stepper: { flexDirection: "row", justifyContent: "space-between", backgroundColor: "#fff", borderRadius: radii.lg, borderWidth: 1, borderColor: colors.border, padding: 14 },
  step: { flexDirection: "row", alignItems: "center", gap: 8 },
  stepNum: { width: 24, height: 24, borderRadius: 12, backgroundColor: colors.violetBg, alignItems: "center", justifyContent: "center" },
  h2: { fontSize: 17, fontWeight: "700", color: colors.ink },
  option: { flexDirection: "row", alignItems: "center", gap: 12, borderWidth: 1, borderColor: colors.border, borderRadius: radii.md, padding: 12, backgroundColor: "#fff" },
  optionActive: { borderColor: colors.violet, backgroundColor: colors.violetBg },
  sub: { fontSize: 12, color: colors.muted },
  val: { fontSize: 13, fontWeight: "600", color: colors.ink },
  notice: { flexDirection: "row", gap: 10, alignItems: "center", backgroundColor: colors.violetBg, borderRadius: radii.md, padding: 12 },
  provider: { flexDirection: "row", gap: 12, alignItems: "center", borderWidth: 1, borderColor: colors.border, borderRadius: radii.md, padding: 12 },
  providerIcon: { width: 40, height: 40, borderRadius: 12, backgroundColor: colors.violetBg, alignItems: "center", justifyContent: "center" },
  reviewBox: { backgroundColor: colors.surfaceTint, borderRadius: radii.md, borderWidth: 1, borderColor: colors.border, padding: 12, gap: 2 },
  kicker: { fontSize: 10, fontWeight: "700", letterSpacing: 1, color: colors.violet, textTransform: "uppercase" },
  summaryRow: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 10 },
});
