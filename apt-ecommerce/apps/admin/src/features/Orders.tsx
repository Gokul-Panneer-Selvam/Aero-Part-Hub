"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, ChevronLeft, ChevronRight, CreditCard, Download, Package, Search, Truck, Users } from "lucide-react";
import { useOrders, useProducts, useUpdateOrderStatus } from "@aeroparthub/data";
import { formatMoney, getOrderLines, nextOrderStatus, ORDER_STATUSES, productPhotoFile } from "@aeroparthub/utils";
import { useToast } from "@/lib/useToast";
import { Heading, LoadingBlock, PageButton, Status } from "@/components/ui";

const TABS = ["All orders", ...ORDER_STATUSES];
const isBusiness = (customer: string) => customer.includes("LLP") || customer.includes("Academy");

function exportCsv(rows: { id: string; customer: string; date: string; total: number; status: string; payment: string; track: string }[]) {
  const esc = (v: string | number) => `"${String(v).replace(/"/g, '""')}"`;
  const csv = [["Order", "Customer", "Date", "Total", "Status", "Payment", "Tracking"].join(","), ...rows.map((o) => [o.id, o.customer, o.date, o.total, o.status, o.payment, o.track].map(esc).join(","))].join("\n");
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
  const a = document.createElement("a");
  a.href = url; a.download = "order-queue.csv"; a.click();
  URL.revokeObjectURL(url);
}

export function OrdersList() {
  const router = useRouter();
  const { data: orders = [], isLoading } = useOrders();
  const [tab, setTab] = useState("All orders");
  const [query, setQuery] = useState("");
  const q = query.trim().toLowerCase();
  const visible = (tab === "All orders" ? orders : orders.filter((o) => o.status === tab))
    .filter((o) => !q || `${o.id} ${o.customer} ${o.payment} ${o.track}`.toLowerCase().includes(q));

  return (
    <>
      <div className="adm-page-head">
        <div>
          <div className="adm-crumb">Workspace <span>/</span> Orders</div>
          <h1>Order queue</h1>
          <p>A status-led queue for every order. Status changes move each order into its matching tab.</p>
        </div>
        <button className="adm-btn" onClick={() => exportCsv(visible)}><Download size={13} /> Export queue</button>
      </div>
      <div className="adm-tabs" role="tablist" aria-label="Order status tabs">
        {TABS.map((s) => {
          const n = s === "All orders" ? orders.length : orders.filter((o) => o.status === s).length;
          return <button role="tab" aria-selected={tab === s} className={tab === s ? "active" : ""} key={s} onClick={() => setTab(s)}>{s}<span>{n}</span></button>;
        })}
      </div>
      <section className="adm-card adm-table-card">
        <div className="adm-table-tools">
          <label className="adm-filter"><Search size={13} /><input placeholder="Search this list" aria-label="Search this list" value={query} onChange={(e) => setQuery(e.target.value)} /></label>
        </div>
        {isLoading ? <LoadingBlock /> : (
          <div className="adm-table-wrap">
            <table className="adm-table">
              <thead><tr><th>Order</th><th>Customer</th><th>Date</th><th>Total</th><th>Status</th><th>Payment</th><th>Type</th><th>Tracking</th><th>Actions</th></tr></thead>
              <tbody>
                {visible.map((o) => (
                  <tr key={o.id} className="click-row" onClick={() => router.push(`/orders/${o.id}`)}>
                    <td><Link className="adm-order-link" href={`/orders/${o.id}`} onClick={(e) => e.stopPropagation()}>{o.id}</Link></td>
                    <td><span className="adm-cust"><span className="adm-thumb"><Package size={14} /></span><b>{o.customer}</b></span></td>
                    <td>{o.date}</td>
                    <td><b>{formatMoney(o.total)}</b></td>
                    <td><Status>{o.status}</Status></td>
                    <td>{o.payment.includes("Razorpay") ? `Paid · ${o.payment.split("·")[1]?.trim() ?? "Online"}` : "Payment pending"}</td>
                    <td><span className="adm-type">{isBusiness(o.customer) ? "Business Buyer" : "B2C"}</span></td>
                    <td>{o.track.includes("DTDC") ? <span className="adm-order-link">{o.track}</span> : o.track}</td>
                    <td><Link className="adm-mini" href={`/orders/${o.id}`} onClick={(e) => e.stopPropagation()}>View order</Link></td>
                  </tr>
                ))}
              </tbody>
            </table>
            {visible.length === 0 && <div className="za-empty-state"><Package size={20} /><strong>No orders in {tab.toLowerCase()}</strong><small>Status changes will move orders into this tab.</small></div>}
          </div>
        )}
        <div className="adm-pager"><span>Showing {visible.length ? `1–${visible.length}` : "0"} of {visible.length} records</span><span><button aria-label="Previous page" disabled><ChevronLeft size={13} /></button><button aria-label="Next page" disabled><ChevronRight size={13} /></button></span></div>
      </section>
    </>
  );
}

export function OrderDetail({ orderId }: { orderId: string }) {
  const { data: orders = [], isLoading } = useOrders();
  const { data: products = [] } = useProducts();
  const update = useUpdateOrderStatus();
  const { toast, show } = useToast();
  const order = orders.find((o) => o.id === orderId);

  if (isLoading) return <LoadingBlock />;
  if (!order) return <div className="za-empty"><strong>Order {orderId} not found.</strong><div style={{ marginTop: 12 }}><Link className="adm-btn" href="/orders">Back to order queue</Link></div></div>;

  const attempts = order.paymentAttempts ?? [];
  const next = nextOrderStatus(order.status);
  const lines = getOrderLines(order, products);
  const setStatus = (status: string) => update.mutate({ orderId: order.id, status }, { onSuccess: () => show(`${order.id} moved to ${status}.`) });
  const Field = ({ label, children }: { label: string; children: React.ReactNode }) => <div><small>{label}</small><b>{children}</b></div>;

  return (
    <>
      <Heading title="Order queue" subtitle="Order, customer, fulfilment and payment records." />
      <Link className="za-back-link" href="/orders"><ChevronLeft size={14} /> Back to order queue</Link>
      <section className="adm-card adm-order-hero">
        <div><small>ORDER OVERVIEW</small><h2>{order.id}</h2></div>
        <Status>{order.status}</Status>
        <div className="adm-order-tiles">
          <div><Package size={14} /><span><small>Order date</small><b>{order.date}</b></span></div>
          <div><Truck size={14} /><span><small>Current status</small><b>{order.status}</b></span></div>
          <div><CreditCard size={14} /><span><small>Payment status</small><b>{attempts.some((a) => a.status.toLowerCase() === "paid") || /paid/i.test(order.payment) ? "Paid" : "Pending"}</b></span></div>
        </div>
      </section>

      <section className="adm-card" style={{ marginTop: 14 }}>
        <div className="adm-card-head"><div><h2>Customer details</h2><small>Account holder for this order</small></div><Users size={15} /></div>
        <div className="adm-card-body adm-kv">
          <Field label="Customer name">{order.customer}</Field>
          <Field label="Account type">{order.customer.includes("LLP") ? "Business buyer" : "Consumer account"}</Field>
        </div>
      </section>

      <section className="adm-card adm-table-card" style={{ marginTop: 14 }}>
        <div className="adm-card-head"><div><h2>Order items</h2><small>{lines.length} {lines.length === 1 ? "item" : "items"}</small></div></div>
        <div className="adm-table-wrap"><table>
          <thead><tr><th>Product</th><th>SKU</th><th>Quantity</th><th>Unit price</th><th>Subtotal</th></tr></thead>
          <tbody>{lines.map((l) => (
            <tr key={l.key}>
              <td><span className="adm-cust">{l.product && <span className="adm-thumb adm-photo"><img src={`/images/${productPhotoFile(l.product)}`} alt="" /></span>}<b>{l.name}</b></span></td>
              <td>{l.product?.sku ?? "—"}</td><td>{l.quantity}</td>
              <td>{l.product ? formatMoney(l.product.price) : "—"}</td><td>{l.product ? formatMoney(l.product.price * l.quantity) : "—"}</td>
            </tr>
          ))}</tbody>
        </table></div>
        <div className="adm-card-foot adm-order-total"><small>Items subtotal · current catalogue pricing</small><b>{formatMoney(order.total)}</b></div>
      </section>

      <div className="adm-grid-2 adm-equal" style={{ marginTop: 14 }}>
        <section className="adm-card">
          <div className="adm-card-head"><div><h2>Shipping details</h2><small>Delivery and carrier tracking</small></div><Truck size={15} /></div>
          <div className="adm-card-body adm-kv"><Field label="Shipping method">DTDC Standard</Field><Field label="Courier / tracking">{order.track}</Field></div>
        </section>
        <section className="adm-card">
          <div className="adm-card-head"><div><h2>Payment details</h2><small>Actual order charge and method</small></div><CreditCard size={15} /></div>
          <div className="adm-card-body adm-kv"><Field label="Payment method">{order.payment}</Field><Field label="Actual order amount">{formatMoney(order.total)}</Field></div>
        </section>
      </div>

      <section className="adm-card" style={{ marginTop: 14 }}>
        <div className="adm-card-head"><div><h2>Payment attempt history</h2><small>Every recorded attempt for this order</small></div></div>
        {attempts.length ? (
          <div className="za-payment-attempt-list">
            {attempts.map((a, i) => (
              <article className="za-payment-attempt" key={`${a.reference}-${i}`}>
                <span className={`za-payment-attempt-mark ${a.status.toLowerCase() === "paid" ? "paid" : "failed"}`}>{a.status.toLowerCase() === "paid" ? "✓" : "✕"}</span>
                <div className="za-payment-attempt-copy"><strong>{a.method}</strong><small>{a.at} · {a.reference}</small></div>
                <Status>{a.status}</Status><b>{formatMoney(a.amount)}</b>
              </article>
            ))}
          </div>
        ) : <div className="adm-card-body"><div className="za-empty-state"><strong>No payment attempts recorded</strong><small>Attempts for this order will appear here.</small></div></div>}
      </section>

      <section className="adm-card" style={{ marginTop: 14 }}>
        <div className="adm-card-head"><div><h2>Update order status</h2><small>Orders appear under the matching status tab after an update.</small></div></div>
        <div className="adm-card-body"><div className="za-inline-actions">
          <label className="za-field za-status-select-label">Current status
            <select className="adm-select-sm" value={order.status} onChange={(e) => setStatus(e.target.value)}>{ORDER_STATUSES.map((s) => <option key={s}>{s}</option>)}</select>
          </label>
          {next && <button className="adm-btn adm-btn-primary" onClick={() => setStatus(next)}>Move to {next} <ArrowRight size={13} /></button>}
        </div></div>
      </section>
      {toast}
    </>
  );
}
