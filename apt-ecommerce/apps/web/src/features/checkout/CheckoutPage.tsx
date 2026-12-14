"use client";

import { useRef, useState, type FormEvent } from "react";
import { ArrowRight, Check, LockKeyhole, MapPin, Plus, ShieldCheck, Wallet, X } from "lucide-react";
import { formatPaise } from "@aeroparthub/types";
import type { Address, AddressInput } from "@aeroparthub/api-client";
import { newIdempotencyKey } from "@aeroparthub/api-client";
import {
  useAddressMutations, useAddresses, useCart, useCheckoutPreview, useCustomerSession, usePlaceCustomerOrder, useStartPayment, useVerifyPayment,
} from "@aeroparthub/data";
import { useUiStore } from "@aeroparthub/store";
import { errorMessage, fieldErrors } from "@aeroparthub/utils";
import { Heading, LoadingBlock, PageButton } from "@/components/common/ui";
import { useNav } from "@/hooks/useNav";
import { collectPayment } from "@/lib/razorpay";
import { routes } from "@/lib/routes";

type AddressKind = "shipping" | "billing";
const formatLine = (a: Address) => `${a.line1}${a.line2 ? `, ${a.line2}` : ""}`;
const blankAddress: AddressInput = { recipient: "", phone: "", line1: "", line2: "", city: "", state: "", postalCode: "", type: "home" };

function NewAddressForm({ draft, setDraft, onSave, onClose, saving, errors }: {
  draft: AddressInput; setDraft: (a: AddressInput) => void; onSave: (event: FormEvent<HTMLFormElement>) => void; onClose: () => void; saving: boolean; errors: Record<string, string>;
}) {
  const field = (key: keyof AddressInput) => (event: { target: { value: string } }) => setDraft({ ...draft, [key]: event.target.value });
  const err = (key: string) => errors[key] && <small className="za-field-error">{errors[key]}</small>;
  return (
    <form className="za-checkout-new-address-form" onSubmit={onSave}>
      <div className="za-checkout-new-address-head"><strong>Add a new address</strong><button type="button" aria-label="Close new address form" onClick={onClose}><X size={14} /></button></div>
      <div className="za-checkout-new-address-grid">
        <label className="za-field"><span>Recipient</span><input required value={draft.recipient} onChange={field("recipient")} />{err("recipient")}</label>
        <label className="za-field"><span>Phone number</span><input required type="tel" value={draft.phone} onChange={field("phone")} />{err("phone")}</label>
        <label className="za-field full"><span>Address line 1</span><input required value={draft.line1} onChange={field("line1")} placeholder="Flat, building, street" />{err("line1")}</label>
        <label className="za-field full"><span>Address line 2 <small>(optional)</small></span><input value={draft.line2 ?? ""} onChange={field("line2")} placeholder="Area or landmark" /></label>
        <label className="za-field"><span>City</span><input required value={draft.city} onChange={field("city")} />{err("city")}</label>
        <label className="za-field"><span>State</span><input required value={draft.state} onChange={field("state")} />{err("state")}</label>
        <label className="za-field"><span>PIN code</span><input required inputMode="numeric" maxLength={6} value={draft.postalCode} onChange={(e) => setDraft({ ...draft, postalCode: e.target.value.replace(/\D/g, "").slice(0, 6) })} />{err("postalCode")}</label>
        <label className="za-field"><span>Address type</span>
          <select value={draft.type ?? "home"} onChange={(e) => setDraft({ ...draft, type: e.target.value as AddressInput["type"] })}><option value="home">Home</option><option value="office">Office</option><option value="warehouse">Warehouse</option><option value="other">Other</option></select>
        </label>
        <div className="za-checkout-new-address-actions"><PageButton primary>{saving ? "Saving…" : "Save address"}</PageButton><PageButton onClick={onClose}>Cancel</PageButton></div>
      </div>
    </form>
  );
}

export function CheckoutPage() {
  const nav = useNav();
  const showToast = useUiStore((s) => s.showToast);
  const { data: session, isLoading: sessionLoading } = useCustomerSession();
  const signedIn = !!session;
  const { data: cart, isLoading: cartLoading } = useCart();
  const { data: addresses = [], isLoading: addressesLoading } = useAddresses(signedIn);
  const { add: addAddress } = useAddressMutations();
  const placeOrder = usePlaceCustomerOrder();
  const startPayment = useStartPayment();
  const verifyPayment = useVerifyPayment();

  const [step, setStep] = useState(0);
  const [shippingChoice, setShippingChoice] = useState<string | null>(null);
  const [billingChoice, setBillingChoice] = useState<string | null>(null);
  const [sameBilling, setSameBilling] = useState(true);
  const [gstin, setGstin] = useState("");
  const [newFor, setNewFor] = useState<AddressKind | null>(null);
  const [draft, setDraft] = useState<AddressInput>(blankAddress);
  const [formErrors, setFormErrors] = useState<Record<string, string>>({});
  const [processing, setProcessing] = useState(false);
  const idempotencyKey = useRef(newIdempotencyKey());

  const defaultId = addresses.find((a) => a.isDefault)?.id ?? addresses[0]?.id;
  const shippingId = shippingChoice ?? defaultId;
  const billingId = sameBilling ? shippingId : billingChoice ?? defaultId;
  const shipping = addresses.find((a) => a.id === shippingId) ?? null;
  const billing = addresses.find((a) => a.id === billingId) ?? null;

  const preview = useCheckoutPreview({ shippingAddressId: shippingId, billingAddressId: sameBilling ? undefined : billingId, gstin: gstin || undefined, couponCode: cart?.coupon?.code });
  const quote = preview.data;
  const lines = cart?.items ?? [];

  const beginNew = (kind: AddressKind) => { setDraft(blankAddress); setFormErrors({}); setNewFor(kind); };
  const saveNew = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    addAddress.mutate({ ...draft, line2: draft.line2 || undefined }, {
      onSuccess: (a) => { if (newFor === "shipping") setShippingChoice(a.id); else setBillingChoice(a.id); setNewFor(null); showToast("Address saved."); },
      onError: (e) => { setFormErrors(fieldErrors(e)); showToast(errorMessage(e)); },
    });
  };

  const place = async () => {
    if (processing || !quote || !shippingId) return;
    setProcessing(true);
    try {
      const { order } = await placeOrder.mutateAsync({
        idempotencyKey: idempotencyKey.current,
        input: { shippingAddressId: shippingId, billingAddressId: sameBilling ? undefined : billingId, gstin: gstin || undefined, couponCode: cart?.coupon?.code, previewToken: quote.previewToken },
      });
      const paymentSession = await startPayment.mutateAsync(order.orderNumber);
      const proof = await collectPayment(paymentSession);
      if (!proof) { showToast("Payment was not completed. You can pay from your orders page."); nav.go(routes.order(order.orderNumber)); return; }
      const result = await verifyPayment.mutateAsync({ paymentId: paymentSession.paymentId, proof });
      idempotencyKey.current = newIdempotencyKey();
      nav.go(result.outcome === "paid" || result.orderPaymentStatus === "paid" ? `${routes.orderSuccess}?order=${encodeURIComponent(order.orderNumber)}` : routes.order(order.orderNumber));
    } catch (e) {
      showToast(errorMessage(e));
    } finally {
      setProcessing(false);
    }
  };

  const addressOptions = (kind: AddressKind) => {
    const selectedId = kind === "shipping" ? shippingId : billingId;
    return (
      <>
        <div className="za-checkout-address-options" role="radiogroup" aria-label={`${kind === "shipping" ? "Shipping" : "Billing"} address`}>
          {addresses.map((a) => (
            <label className={`za-checkout-address-option${selectedId === a.id ? " selected" : ""}`} key={`${kind}-${a.id}`}>
              <input type="radio" name={`checkout-${kind}-address`} value={a.id} checked={selectedId === a.id}
                onChange={() => (kind === "shipping" ? setShippingChoice(a.id) : setBillingChoice(a.id))} />
              <span className="za-checkout-address-check"><Check size={12} /></span>
              <span className="za-checkout-address-copy">
                <span className="za-checkout-address-label"><strong style={{ textTransform: "capitalize" }}>{a.type}</strong>{a.isDefault && <em>Default</em>}</span>
                <strong>{a.recipient}</strong>
                <span>{formatLine(a)}</span>
                <span>{a.city}, {a.state} {a.postalCode}</span>
                <small>{a.phone}</small>
              </span>
            </label>
          ))}
        </div>
        {addresses.length === 0 && <div className="za-checkout-address-empty"><MapPin size={17} /><span>No saved addresses yet. Add one to continue.</span></div>}
        {newFor === kind && <NewAddressForm draft={draft} setDraft={setDraft} onSave={saveNew} onClose={() => setNewFor(null)} saving={addAddress.isPending} errors={formErrors} />}
      </>
    );
  };

  const addressBlock = (title: string, a: Address | null) => (
    <article><small>{title}</small><strong>{a?.recipient}</strong><span>{a && formatLine(a)}</span><span>{a?.city}, {a?.state} {a?.postalCode}</span></article>
  );

  if (sessionLoading || cartLoading) return <LoadingBlock label="Preparing checkout…" />;
  if (!signedIn) {
    return (
      <div className="za-empty">
        <strong>Sign in to check out.</strong>Your cart is saved and will be waiting for you.
        <div style={{ marginTop: 15 }}><PageButton primary onClick={() => nav.go(routes.login)}>Sign in or create account <ArrowRight size={13} /></PageButton></div>
      </div>
    );
  }
  if (!lines.length) {
    return (
      <div className="za-empty">
        <strong>Your cart is empty.</strong>Add something to your cart to check out.
        <div style={{ marginTop: 15 }}><PageButton primary onClick={() => nav.explore()}>Explore the workshop <ArrowRight size={13} /></PageButton></div>
      </div>
    );
  }

  const shippingIssue = quote && !quote.shipping.serviceable ? "We cannot deliver to this address yet." : preview.error ? errorMessage(preview.error) : null;

  return (
    <>
      <Heading title="Secure checkout" subtitle="Choose delivery details, then pay securely with Razorpay." />
      <div className="za-stepper">
        <span className={`za-step${step === 0 ? " active" : ""}`}><b>1</b> Delivery</span><span className="za-progress-line" />
        <span className={`za-step${step === 1 ? " active" : ""}`}><b>2</b> Review &amp; pay</span>
      </div>
      <div className="za-checkout-grid">
        <section className="za-card">
          <div className="za-card-head"><h2>{step === 0 ? "Delivery address" : "Review your order"}</h2><small>Step {step + 1} of 2</small></div>
          <div className="za-card-body">
            {step === 0 && (
              <form className="za-form-grid za-checkout-delivery-form" onSubmit={(e) => { e.preventDefault(); if (!shipping || !billing) { showToast("Choose a shipping and billing address to continue."); return; } setStep(1); }}>
                <section className="za-checkout-address-section full">
                  <div className="za-checkout-address-heading">
                    <span><strong>Shipping address</strong><small>Select a saved address for delivery</small></span>
                    <button type="button" className="za-checkout-add-address" onClick={() => beginNew("shipping")}><Plus size={13} /> Add new address</button>
                  </div>
                  {addressesLoading ? <LoadingBlock label="Loading addresses…" /> : addressOptions("shipping")}
                </section>
                <label className="za-checkout-same-billing full">
                  <input type="checkbox" checked={sameBilling} onChange={(e) => setSameBilling(e.target.checked)} />
                  <span><strong>Use shipping address for billing</strong><small>Billing details will match your selected delivery address.</small></span>
                </label>
                {!sameBilling && (
                  <section className="za-checkout-address-section full">
                    <div className="za-checkout-address-heading">
                      <span><strong>Billing address</strong><small>Choose from saved addresses or add a new one</small></span>
                      <button type="button" className="za-checkout-add-address" onClick={() => beginNew("billing")}><Plus size={13} /> Add new address</button>
                    </div>
                    {addressOptions("billing")}
                  </section>
                )}
                <div className="za-field full"><label>GSTIN <span className="za-subtle">(optional, for business invoice)</span></label><input maxLength={15} value={gstin} onChange={(e) => setGstin(e.target.value.toUpperCase())} placeholder="15-character GST identification number" /></div>
                <div className="za-field full">
                  {shipping && (preview.isLoading ? <small>Checking delivery…</small> : shippingIssue ? <small className="za-field-error">{shippingIssue}</small>
                    : quote && <small>{quote.shipping.carrier} · {quote.shipping.etaDays.min}–{quote.shipping.etaDays.max} business days{quote.shipping.free ? " · free shipping" : ""}</small>)}
                </div>
                <div className="za-field full"><PageButton primary>Continue to review <ArrowRight size={14} /></PageButton></div>
              </form>
            )}

            {step === 1 && (
              <div>
                <div className="za-checkout-review-addresses">
                  {addressBlock("Shipping to", shipping)}
                  {!sameBilling && addressBlock("Billing address", billing)}
                </div>
                <div className="za-checkout-review-payment"><Wallet size={15} /><span>You will pay in a secure Razorpay window: UPI, card or netbanking.</span></div>
                {quote && <p className="za-subtle za-checkout-delivery-note">{quote.shipping.carrier} delivery · estimated {quote.shipping.etaDays.min}–{quote.shipping.etaDays.max} business days · tracking link sent by email.</p>}
                {quote?.lines.map((l) => <div className="za-review-order-line" key={l.lineId}><span>{l.quantity} × {l.name}</span><strong>{formatPaise(l.linePaise)}</strong></div>)}
                {quote?.warnings.length ? <p className="za-notice">Some items in your cart changed. Review the totals before paying.</p> : null}
                <div className="za-checkout-actions">
                  <PageButton onClick={() => setStep(0)}>Back to addresses</PageButton>
                  <button type="button" className="za-btn za-btn-primary" disabled={processing || !quote || !!shippingIssue} onClick={place}>
                    <LockKeyhole size={13} />{processing ? "Processing…" : quote ? `Pay & place order · ${formatPaise(quote.totalPaise)}` : "Calculating…"}
                  </button>
                </div>
              </div>
            )}
          </div>
        </section>

        <aside className="za-order-summary">
          <h3>Order summary</h3>
          {(quote?.lines ?? []).map((l) => <div className="za-summary-item" key={l.lineId}><span>{l.quantity} × {l.name}</span><strong>{formatPaise(l.linePaise)}</strong></div>)}
          {quote ? (
            <>
              <div className="za-total-row"><span>Shipping · {quote.shipping.carrier}</span><span>{quote.shippingPaise ? formatPaise(quote.shippingPaise) : "Free"}</span></div>
              <div className="za-total-row"><span>GST (included)</span><span>{formatPaise(quote.taxPaise)}</span></div>
              <div className="za-total-row"><span>Discount</span><span>{quote.discountPaise ? `−${formatPaise(quote.discountPaise)}` : "—"}</span></div>
              <div className="za-total-row"><strong>Total</strong><strong>{formatPaise(quote.totalPaise)}</strong></div>
            </>
          ) : <p className="za-subtle">{preview.isLoading ? "Calculating totals…" : "Choose a delivery address to see your total."}</p>}
          <p className="za-secure-note"><ShieldCheck size={13} /> Encrypted payment through Razorpay</p>
        </aside>
      </div>
    </>
  );
}
