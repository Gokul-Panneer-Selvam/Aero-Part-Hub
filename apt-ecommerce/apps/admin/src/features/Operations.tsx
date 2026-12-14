"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Building2, Check, ChevronLeft, LifeBuoy, MessageSquareText, RotateCcw } from "lucide-react";
import { useCustomers, useOrders, useQuotes, useReplacements, useResolveTicket, useRespondToQuote, useSupportTickets, useUpdateReplacementStatus } from "@aeroparthub/data";
import { formatMoney, isB2bOrder } from "@aeroparthub/utils";
import { useToast } from "@/lib/useToast";
import { Heading, IconCell, ListCard, LoadingBlock, PageButton, Status, Tabs, matches } from "@/components/ui";

/* ───────────── Quotes ───────────── */

const QUOTE_TABS = ["New requests", "Fulfilled"] as const;

export function QuotesList() {
  const router = useRouter();
  const { data: quotes = [], isLoading } = useQuotes();
  const [tab, setTab] = useState<(typeof QUOTE_TABS)[number]>("New requests");
  const [query, setQuery] = useState("");
  const isNew = (status: string) => status === "Needs review";
  const inTab = (t: (typeof QUOTE_TABS)[number]) => quotes.filter((q) => (t === "New requests" ? isNew(q.status) : !isNew(q.status)));
  const visible = inTab(tab).filter((q) => matches(query, q.id, q.company, q.contact, q.product));
  return (
    <>
      <Heading title="Bulk quote requests" subtitle="Review requests from business buyers and prepare a tailored quote." />
      <Tabs tabs={QUOTE_TABS} value={tab} onChange={setTab} counts={{ "New requests": inTab("New requests").length, Fulfilled: inTab("Fulfilled").length }} />
      <div style={{ marginTop: 12 }}>
        <ListCard query={query} onQuery={setQuery} count={visible.length} loading={isLoading}>
          <table>
            <thead><tr><th>Reference</th><th>Company</th><th>Contact</th><th>Product</th><th>Qty</th><th>GSTIN</th><th>Timeline</th><th>Status</th></tr></thead>
            <tbody>
              {visible.map((q) => (
                <tr key={q.id} className="za-clickable-row" tabIndex={0} role="button" onClick={() => router.push(`/quotes/${q.id}`)} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); router.push(`/quotes/${q.id}`); } }}>
                  <td><span className="adm-order-link">{q.id}</span><small className="za-cell-sub">{q.date}</small></td>
                  <td><IconCell icon={<Building2 size={14} />} title={q.company} /></td>
                  <td>{q.contact}<small className="za-cell-sub">{q.email}</small></td>
                  <td>{q.product}</td><td>{q.quantity}</td><td>{q.gstin || "—"}</td><td>{q.timeline}</td><td><Status>{q.status}</Status></td>
                </tr>
              ))}
            </tbody>
          </table>
        </ListCard>
      </div>
    </>
  );
}

export function QuoteDetail({ quoteId }: { quoteId: string }) {
  const router = useRouter();
  const { data: quotes = [], isLoading } = useQuotes();
  const respond = useRespondToQuote();
  const { toast, show } = useToast();
  const quote = quotes.find((q) => q.id === quoteId);
  if (isLoading) return <LoadingBlock />;
  if (!quote) return <div className="za-empty"><strong>Quote {quoteId} not found.</strong></div>;
  const Field = ({ label, children }: { label: string; children: React.ReactNode }) => <div><small>{label}</small><b>{children}</b></div>;
  return (
    <>
      <Heading title="Bulk quote requests" subtitle="Review the buyer’s submitted requirements and mark completed requests as fulfilled." />
      <Link className="za-back-link" href="/quotes"><ChevronLeft size={14} /> Back to Bulk quote requests</Link>
      <section className="adm-card adm-order-hero">
        <div><h2 style={{ fontSize: 15 }}>{quote.id} · {quote.company}</h2><small style={{ color: "#7a869a", letterSpacing: 0, fontWeight: 500 }}>Customer-submitted form · {quote.date}</small></div>
        <Status>{quote.status}</Status>
      </section>
      <section className="adm-card" style={{ marginTop: 14 }}>
        <div className="adm-card-head"><div><h2>Submitted requirements</h2><small>Original details provided by the customer</small></div></div>
        <div className="adm-card-body adm-kv">
          <Field label="Company">{quote.company}</Field><Field label="Contact person">{quote.contact}</Field>
          <Field label="Email">{quote.email}</Field><Field label="Phone">{quote.phone}</Field>
          <Field label="GSTIN">{quote.gstin || "Not provided"}</Field><Field label="Requested product / configuration">{quote.product}</Field>
          <Field label="Quantity">{quote.quantity} units</Field><Field label="Required timeline">{quote.timeline}</Field>
          <Field label="Delivery location">{quote.deliveryLocation || "Not provided"}</Field><Field label="Submitted">{quote.date}</Field>
          <div style={{ gridColumn: "1 / -1" }}><small>Additional notes</small><b>{quote.notes || "No notes."}</b></div>
        </div>
      </section>
      {quote.status === "Needs review" && (
        <section className="adm-card" style={{ marginTop: 14 }}>
          <div className="adm-card-head"><div><h2>Request fulfilment</h2><small>Mark completed when this request has been handled.</small></div></div>
          <div className="adm-card-body">
            <button className="adm-btn adm-btn-primary" disabled={respond.isPending} onClick={() => respond.mutate(quote.id, { onSuccess: () => { show("Quote response recorded and moved to Fulfilled."); setTimeout(() => router.push("/quotes"), 900); } })}>Mark as Fulfilled</button>
          </div>
        </section>
      )}
      {toast}
    </>
  );
}

/* ───────────── Returns & replacements ───────────── */

export function Returns() {
  const { data: requests = [], isLoading } = useReplacements();
  const update = useUpdateReplacementStatus();
  const { toast, show } = useToast();
  const [query, setQuery] = useState("");
  const rows = requests.filter((r) => matches(query, r.id, r.orderId, r.customer, r.reason));
  return (
    <>
      <Heading title="Replacements" subtitle="Review replacement requests raised from customer orders." />
      <ListCard query={query} onQuery={setQuery} count={rows.length} loading={isLoading} empty={<div className="za-empty-state"><RotateCcw size={20} /><strong>No replacement requests yet</strong><small>Requests raised from a customer’s order page appear here.</small></div>}>
        <table>
          <thead><tr><th>Request</th><th>Order</th><th>Customer</th><th>Reason</th><th>Status</th><th>Actions</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id}>
                <td><IconCell icon={<RotateCcw size={14} />} title={r.id} sub={`${r.replacementOrderId} · ${r.submittedAt}`} /></td>
                <td><Link className="adm-order-link" href={`/orders/${r.orderId}`}>{r.orderId}</Link></td><td>{r.customer}</td>
                <td>{r.reason}<small className="za-cell-sub">{r.description}</small></td>
                <td><Status>{r.status}</Status></td>
                <td><div className="za-inline-actions">
                  <button className="adm-mini" onClick={() => update.mutate({ id: r.id, status: "Replacement approved" }, { onSuccess: () => show(`${r.id} approved.`) })}>Approve</button>
                  <button className="adm-mini" onClick={() => update.mutate({ id: r.id, status: "Information needed" }, { onSuccess: () => show(`More information requested for ${r.id}.`) })}>Need info</button>
                </div></td>
              </tr>
            ))}
          </tbody>
        </table>
      </ListCard>
      {toast}
    </>
  );
}

/* ───────────── Customers ───────────── */

export function Customers() {
  const { data: customers = [], isLoading } = useCustomers();
  const [query, setQuery] = useState("");
  const [type, setType] = useState("All");
  const rows = customers.filter((c) => matches(query, c.name, c.email) && (type === "All" || (type === "Business" ? c.type === "B2B" : c.type !== "B2B")));
  return (
    <>
      <Heading title="Customer list" subtitle="Consumer and business accounts with order history." />
      <ListCard
        query={query} onQuery={setQuery} count={rows.length} loading={isLoading}
        filters={<select className="adm-select-sm" aria-label="Customer type" value={type} onChange={(e) => setType(e.target.value)}><option>All</option><option>Consumer</option><option>Business</option></select>}
      >
        <table>
          <thead><tr><th>Customer</th><th>Email</th><th>Orders</th><th>Lifetime value</th><th>Account type</th></tr></thead>
          <tbody>
            {rows.map((c) => (
              <tr key={c.email}>
                <td><span className="adm-cust"><span className="adm-thumb">{c.initials}</span><b>{c.name}</b></span></td>
                <td>{c.email}</td><td>{c.orders}</td><td><b>{formatMoney(c.value)}</b></td>
                <td><span className="adm-type">{c.type === "B2B" ? "Business Buyer" : "B2C"}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </ListCard>
    </>
  );
}

/* ───────────── Support ───────────── */

const TICKET_TABS = ["New tickets", "Resolved tickets"] as const;

export function Support() {
  const { data: tickets = [], isLoading } = useSupportTickets();
  const resolve = useResolveTicket();
  const { toast, show } = useToast();
  const [tab, setTab] = useState<(typeof TICKET_TABS)[number]>("New tickets");
  const [query, setQuery] = useState("");
  const [activeId, setActiveId] = useState<string | null>(null);
  const inTab = (t: (typeof TICKET_TABS)[number]) => tickets.filter((x) => (t === "New tickets" ? x.status !== "Resolved" : x.status === "Resolved"));
  const rows = inTab(tab).filter((x) => matches(query, x.id, x.customer, x.issue, x.orderId));
  const active = tickets.find((x) => x.id === activeId);

  return (
    <>
      <Heading title="Tickets" subtitle="Order-linked requests from customers. Newest first." />
      <Tabs tabs={TICKET_TABS} value={tab} onChange={setTab} counts={{ "New tickets": inTab("New tickets").length, "Resolved tickets": inTab("Resolved tickets").length }} />
      <div style={{ marginTop: 12 }}>
        <ListCard query={query} onQuery={setQuery} count={rows.length} loading={isLoading}>
          <table>
            <thead><tr><th>Ticket</th><th>Customer</th><th>Issue</th><th>Received</th><th>Status</th><th>Order</th></tr></thead>
            <tbody>
              {rows.map((x) => (
                <tr key={x.id} className="za-clickable-row" onClick={() => setActiveId(x.id)}>
                  <td><span className="adm-order-link">{x.id}</span></td>
                  <td><IconCell icon={<LifeBuoy size={14} />} title={x.customer} /></td>
                  <td>{x.issue}</td><td>{x.time}</td><td><Status>{x.status}</Status></td>
                  <td><Link className="adm-order-link" href={`/orders/${x.orderId}`} onClick={(e) => e.stopPropagation()}>{x.orderId}</Link></td>
                </tr>
              ))}
            </tbody>
          </table>
        </ListCard>
      </div>
      {active && (
        <section className="adm-card" style={{ marginTop: 14 }}>
          <div className="adm-card-head"><div><h2>Ticket {active.id}</h2><small>Order-linked support · {active.orderId}</small></div><Status>{active.status}</Status></div>
          <div className="adm-card-body">
            <div className="za-ticket-customer"><span className="za-avatar">{active.customer.split(" ").map((p) => p[0]).slice(0, 2).join("")}</span><span><strong>{active.customer}</strong><small>{active.email} · Order {active.orderId}</small></span></div>
            <div className="za-order-ticket-summary"><div className="za-eyebrow">Customer request</div><strong>{active.issue}</strong><p>Customer asked for help with this order and requested a call from the support team.</p></div>
            <div className="za-inline-actions">
              <PageButton primary onClick={() => show(`Reply composer opened for ${active.id}.`)}><MessageSquareText size={13} /> Reply to customer</PageButton>
              {active.status !== "Resolved" && <PageButton onClick={() => resolve.mutate(active.id, { onSuccess: () => show(`${active.id} resolved.`) })}><Check size={13} /> Resolve ticket</PageButton>}
              <PageButton onClick={() => setActiveId(null)}>Close</PageButton>
            </div>
          </div>
        </section>
      )}
      {toast}
    </>
  );
}

/* ───────────── B2B orders ───────────── */

export function B2bOrders() {
  const router = useRouter();
  const { data: orders = [], isLoading } = useOrders();
  const { data: customers = [] } = useCustomers();
  const [query, setQuery] = useState("");
  const b2b = orders.filter((o) => isB2bOrder(o, customers)).filter((o) => matches(query, o.id, o.customer, o.item));
  return (
    <>
      <Heading title="B2B orders" subtitle="Orders placed by business buyers (GST invoices on file)." />
      <ListCard query={query} onQuery={setQuery} count={b2b.length} loading={isLoading} empty={<div className="za-empty-state"><strong>No business orders yet</strong></div>}>
        <table>
          <thead><tr><th>Order</th><th>Business</th><th>Date</th><th>Total</th><th>Status</th><th>Payment</th><th>Tracking</th></tr></thead>
          <tbody>{b2b.map((o) => (
            <tr key={o.id} className="za-clickable-row" tabIndex={0} role="button" onClick={() => router.push(`/orders/${o.id}`)}>
              <td><span className="adm-order-link">{o.id}</span></td><td><IconCell icon={<Building2 size={14} />} title={o.customer} sub={o.item} /></td><td>{o.date}</td><td><b>{formatMoney(o.total)}</b></td><td><Status>{o.status}</Status></td><td>{o.payment}</td><td>{o.track}</td>
            </tr>
          ))}</tbody>
        </table>
      </ListCard>
    </>
  );
}
