"use client";

import { useState } from "react";
import { ArrowRight, Check, ChevronLeft, CreditCard, Download, LifeBuoy, Package, Truck } from "lucide-react";
import { formatPaise } from "@aeroparthub/types";
import { useCancelOrder, useMyOrder, useRaiseOrderTicket, useStoreConfig } from "@aeroparthub/data";
import { useApi } from "@aeroparthub/data";
import { useUiStore } from "@aeroparthub/store";
import { errorMessage } from "@aeroparthub/utils";
import { Heading, LoadingBlock, PageButton, Status } from "@/components/common/ui";
import { useNav } from "@/hooks/useNav";
import { routes } from "@/lib/routes";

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
const dateLabel = (v: unknown) => (typeof v === "string" ? new Date(/^\d{4}-\d{2}-\d{2}$/.test(v) ? `${v}T00:00:00` : v).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }) : "");
const when = (v: unknown) => (typeof v === "string" ? new Date(v).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" }) : "");
type Addr = { recipient?: string; phone?: string; line1?: string; line2?: string; city?: string; state?: string; postalCode?: string };
const addressLines = (a?: Record<string, unknown> | null) => {
  const x = (a ?? {}) as Addr;
  return x.recipient ? <><strong>{x.recipient}</strong><span>{x.line1}{x.line2 ? `, ${x.line2}` : ""}</span><span>{x.city}, {x.state} {x.postalCode}</span><span>{x.phone}</span></> : <span>Not available</span>;
};

export function OrderDetailPage({ orderId }: { orderId: string }) {
  const nav = useNav();
  const api = useApi();
  const showToast = useUiStore((s) => s.showToast);
  const { data: config } = useStoreConfig();
  const { data: order, isLoading, error } = useMyOrder(orderId);
  const cancel = useCancelOrder();
  const raiseTicket = useRaiseOrderTicket();
  const [ticketRef, setTicketRef] = useState<string | null>(null);

  if (isLoading) return <LoadingBlock label="Loading your order…" />;
  if (!order) {
    return (
      <div className="za-order-list-empty">
        <Package size={25} /><strong>We couldn’t find order {orderId}</strong><span>{error ? errorMessage(error) : "It may belong to another account."}</span>
        <PageButton primary onClick={() => nav.go(routes.orders)}>Back to your orders <ArrowRight size={13} /></PageButton>
      </div>
    );
  }

  const supportEmail = config?.supportEmail ?? "";
  const shipment = order.shipments[0];
  const payment = order.payment;
  const doCancel = () => {
    const reason = window.prompt("Why do you want to cancel this order?");
    if (!reason?.trim()) return;
    cancel.mutate({ orderNumber: order.orderNumber, reason: reason.trim() }, { onSuccess: () => showToast("Order cancelled."), onError: (e) => showToast(errorMessage(e)) });
  };

  return (
    <>
      <Heading
        title={`Order ${order.orderNumber}`}
        subtitle={`Placed ${when(order.placedAt)} · View items, payment, delivery, and support.`}
        actions={<PageButton onClick={() => nav.go(routes.orders)} icon={<ChevronLeft size={14} />}>All orders</PageButton>}
      />
      <div className="za-order-detail-layout">
        <div className="za-order-detail-primary">
          <section className="za-card">
            <div className="za-card-head">
              <div><h2>Items in this order</h2><small>{order.lines.length} {order.lines.length === 1 ? "product" : "products"} · {order.itemCount} {order.itemCount === 1 ? "item" : "items"}</small></div>
              <Status>{statusLabel(order.status)}</Status>
            </div>
            <div className="za-card-body za-order-detail-items">
              {order.lines.map((line) => (
                <div className="za-order-detail-product" key={line.id}>
                  <span className="za-order-detail-thumb">{line.image ? <img src={line.image} alt="" /> : <Package size={28} />}</span>
                  <span className="za-order-detail-product-copy"><strong>{line.name}</strong><small>{line.sku}</small><span>Quantity · {line.quantity}</span></span>
                  <strong className="za-order-detail-product-price">{formatPaise(line.linePaise)}</strong>
                </div>
              ))}
              <div className="za-total-row"><span>Shipping</span><span>{order.totals.shippingPaise ? formatPaise(order.totals.shippingPaise) : "Free"}</span></div>
              <div className="za-total-row"><span>GST (included)</span><span>{formatPaise(order.totals.taxPaise)}</span></div>
              {order.totals.discountPaise > 0 && <div className="za-total-row"><span>Discount</span><span>−{formatPaise(order.totals.discountPaise)}</span></div>}
              <div className="za-order-detail-total"><span>Order total</span><strong>{formatPaise(order.totalPaise)}</strong></div>
            </div>
          </section>

          <section className="za-card">
            <div className="za-card-head"><div><h2>Track order</h2><small>Current status · {statusLabel(order.status)}</small></div><Truck size={17} /></div>
            <div className="za-card-body">
              <div className="za-order-track-id">
                <Truck size={16} />
                <span>
                  <strong>{shipment?.awb ?? "Tracking will appear at dispatch"}</strong>
                  <small>
                    {shipment?.carrier
                      ? `${shipment.carrierName || shipment.carrier} · ${statusLabel(shipment.status)}`
                      : "Carrier details are not available yet"}
                  </small>
                  {typeof shipment?.expectedDeliveryDate === "string" && shipment.expectedDeliveryDate && (
                    <small>Expected delivery · {dateLabel(shipment.expectedDeliveryDate)}</small>
                  )}
                  {shipment?.trackingUrl && <a href={shipment.trackingUrl} target="_blank" rel="noreferrer">Track with carrier</a>}
                </span>
              </div>
              <div className="za-order-detail-timeline">
                {order.timeline.map((ev, i) => (
                  <div className="za-order-event done" key={ev.id ?? i}>
                    <span className="za-order-dot"><Check size={9} /></span>
                    <div><strong>{statusLabel(ev.to ?? ev.status ?? "update")}</strong><small>{when(ev.at)}{ev.note ? ` · ${ev.note}` : ""}</small></div>
                  </div>
                ))}
              </div>
            </div>
          </section>
        </div>

        <aside className="za-order-detail-aside">
          <section className="za-card">
            <div className="za-card-head"><h2>Payment</h2><Status>{statusLabel(order.paymentStatus)}</Status></div>
            <div className="za-card-body za-order-payment-details">
              <div><small>Payment method</small><strong>{payment?.method ? payment.method.toUpperCase() : "Razorpay"}</strong></div>
              <div><small>Order number</small><strong>{order.orderNumber}</strong></div>
              {payment?.failureMessage && <div><small>Last attempt</small><strong>{payment.failureMessage}</strong></div>}
              <div className="za-order-payment-total"><span>Total</span><strong>{formatPaise(order.totalPaise)}</strong></div>
              {order.invoice && <PageButton onClick={() => api.account.downloadInvoice(order.orderNumber).catch((e) => showToast(errorMessage(e)))} icon={<Download size={13} />}>Download invoice</PageButton>}
              {order.canCancel && <PageButton onClick={doCancel}>Cancel order</PageButton>}
            </div>
          </section>

          <section className="za-card">
            <div className="za-card-head"><h2>Addresses</h2></div>
            <div className="za-card-body za-order-address-details">
              <div><small><Truck size={12} /> Delivery address</small>{addressLines(order.shippingAddress)}</div>
              <div><small><CreditCard size={12} /> Billing address</small>{addressLines(order.billingAddress)}</div>
            </div>
          </section>

          <section className="za-card za-order-support-card">
            <div className="za-card-head"><div><h2>Need support?</h2><small>We’re here to help with this order.</small></div><LifeBuoy size={16} /></div>
            <div className="za-card-body">
              {ticketRef ? (
                <div className="za-order-support-confirmation" role="status">
                  <span className="za-order-support-confirmation-icon"><Check size={15} /></span>
                  <div><strong>Support request raised</strong><p>Request {ticketRef} is linked to order {order.orderNumber}.</p></div>
                </div>
              ) : (
                <PageButton primary onClick={() => raiseTicket.mutate({ orderNumber: order.orderNumber, message: `I need help with order ${order.orderNumber}.` }, { onSuccess: (t) => setTicketRef(t.reference), onError: (e) => showToast(errorMessage(e)) })}>Contact order support <ArrowRight size={13} /></PageButton>
              )}
              {supportEmail && <span className="za-order-support-email">Prefer email? <a href={`mailto:${supportEmail}`}>{supportEmail}</a></span>}
            </div>
          </section>
        </aside>
      </div>
    </>
  );
}
