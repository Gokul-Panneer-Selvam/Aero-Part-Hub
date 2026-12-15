"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Building2,
  Check,
  ChevronLeft,
  Eye,
  LifeBuoy,
  MessageSquareText,
  Package,
  RotateCcw,
  UserCheck,
} from "lucide-react";
import {
  useCustomers,
  useOrders,
  useQuotes,
  useReplacements,
  useResolveTicket,
  useRespondToQuote,
  useSupportTickets,
  useUpdateReplacementStatus,
} from "@aeroparthub/data";
import type { Customer, ReplacementRequest } from "@aeroparthub/types";
import { formatMoney, isB2bOrder } from "@aeroparthub/utils";
import { useToast } from "@/lib/useToast";
import { Heading, IconCell, ListCard, LoadingBlock, PageButton, Status, Tabs, matches } from "@/components/ui";

/* ───────────── Bulk Quote Requests ───────────── */

const QUOTE_TABS = ["New requests", "Fulfilled"] as const;

export function QuotesList() {
  const router = useRouter();
  const { data: quotes = [], isLoading } = useQuotes();
  const [tab, setTab] = useState<(typeof QUOTE_TABS)[number]>("New requests");
  const [query, setQuery] = useState("");
  const isNew = (status: string) => status === "Needs review";
  const inTab = (t: (typeof QUOTE_TABS)[number]) =>
    quotes.filter((q) => (t === "New requests" ? isNew(q.status) : !isNew(q.status)));
  const visible = inTab(tab).filter((q) => matches(query, q.id, q.company, q.contact, q.product));

  return (
    <>
      <Heading
        group="Orders"
        title="Bulk quote requests"
        subtitle="Review B2B requirements from procurement teams and mark fulfilled quotes once dispatched."
      />
      <section className="za-card za-b2b-requests">
        <Tabs
          tabs={QUOTE_TABS}
          value={tab}
          onChange={setTab}
          counts={{ "New requests": inTab("New requests").length, Fulfilled: inTab("Fulfilled").length }}
        />
        <ListCard query={query} onQuery={setQuery} count={visible.length} loading={isLoading}>
          <table>
            <thead>
              <tr>
                <th>Reference</th>
                <th>Company</th>
                <th>Contact</th>
                <th>Product / Spec</th>
                <th>Qty</th>
                <th>GSTIN</th>
                <th>Timeline</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {visible.map((q) => (
                <tr
                  key={q.id}
                  className="za-clickable-row"
                  tabIndex={0}
                  role="button"
                  onClick={() => router.push(`/quotes/${q.id}`)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      router.push(`/quotes/${q.id}`);
                    }
                  }}
                >
                  <td>
                    <span className="za-link">{q.id}</span>
                    <div className="za-cell-sub">{q.date}</div>
                  </td>
                  <td>
                    <IconCell icon={<Building2 size={14} />} title={q.company} />
                  </td>
                  <td>
                    <div className="za-cell-main">{q.contact}</div>
                    <div className="za-cell-sub">{q.email}</div>
                  </td>
                  <td>{q.product}</td>
                  <td>{q.quantity}</td>
                  <td>{q.gstin || "—"}</td>
                  <td>{q.timeline}</td>
                  <td>
                    <Status>{q.status}</Status>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </ListCard>
      </section>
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
  if (!quote) {
    return (
      <div className="za-empty">
        <strong>Quote {quoteId} not found.</strong>
        <div style={{ marginTop: 12 }}>
          <Link className="za-btn soft" href="/quotes">
            Back to bulk quote requests
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="za-focused-detail-page">
      <div className="za-detail-top">
        <Heading
          group="Orders"
          title="Bulk quote request"
          subtitle="Inspect buyer requirements and mark fulfilled once Commercial Team completes outreach."
        />
        <Link className="za-back-link" href="/quotes">
          <ChevronLeft size={14} /> Back to bulk quote requests
        </Link>
      </div>

      <section className="za-card za-focused-detail">
        <div className="za-card-head">
          <div>
            <div className="za-eyebrow">Submitted {quote.date}</div>
            <h2>
              {quote.id} · {quote.company}
            </h2>
          </div>
          <Status>{quote.status}</Status>
        </div>
        <div className="za-card-body">
          <div className="za-order-detail-pairs za-b2b-submission">
            <div>
              <small>Company</small>
              <b>{quote.company}</b>
            </div>
            <div>
              <small>Contact person</small>
              <b>{quote.contact}</b>
            </div>
            <div>
              <small>Email</small>
              <b>{quote.email}</b>
            </div>
            <div>
              <small>Phone</small>
              <b>{quote.phone}</b>
            </div>
            <div>
              <small>GSTIN</small>
              <b>{quote.gstin || "Not provided"}</b>
            </div>
            <div>
              <small>Requested product / configuration</small>
              <b>{quote.product}</b>
            </div>
            <div>
              <small>Quantity</small>
              <b>{quote.quantity} units</b>
            </div>
            <div>
              <small>Required timeline</small>
              <b>{quote.timeline}</b>
            </div>
            <div>
              <small>Delivery location</small>
              <b>{quote.deliveryLocation || "Not provided"}</b>
            </div>
            <div>
              <small>Submitted date</small>
              <b>{quote.date}</b>
            </div>
            <div className="za-b2b-notes">
              <small>Additional procurement notes</small>
              <b>{quote.notes || "No extra notes submitted."}</b>
            </div>
          </div>
        </div>

        {quote.status === "Needs review" ? (
          <div className="za-card-body" style={{ borderTop: "1px solid #e6ebf2" }}>
            <div className="za-inline" style={{ justifyContent: "flex-end" }}>
              <PageButton
                primary
                disabled={respond.isPending}
                onClick={() =>
                  respond.mutate(quote.id, {
                    onSuccess: () => {
                      show("Quote marked Fulfilled.");
                      setTimeout(() => router.push("/quotes"), 800);
                    },
                  })
                }
              >
                <Check size={13} /> Mark as Fulfilled
              </PageButton>
            </div>
          </div>
        ) : (
          <div className="za-notice za-b2b-fulfilled-note">
            <Check size={14} /> <span>This commercial quote has been fulfilled.</span>
          </div>
        )}
      </section>
      {toast}
    </div>
  );
}

/* ───────────── Returns & Replacements ───────────── */

export function Returns() {
  const { data: requests = [], isLoading } = useReplacements();
  const update = useUpdateReplacementStatus();
  const { toast, show } = useToast();
  const [query, setQuery] = useState("");
  const [activeId, setActiveId] = useState<string | null>(null);

  const rows = requests.filter((r) => matches(query, r.id, r.orderId, r.customer, r.reason));
  const active: ReplacementRequest | undefined = requests.find((r) => r.id === activeId);

  if (active) {
    return (
      <div className="za-focused-detail-page">
        <div className="za-detail-top">
          <Heading
            group="Orders"
            title={`Replacement ${active.id}`}
            subtitle={`Submitted ${active.submittedAt} · Linked to ${active.orderId}`}
          />
          <button type="button" className="za-back-link" onClick={() => setActiveId(null)}>
            <ChevronLeft size={14} /> Back to replacements
          </button>
        </div>

        <section className="za-card za-replacement-request">
          <div className="za-card-head">
            <div>
              <div className="za-eyebrow">Replacement request</div>
              <h2>
                {active.id} · {active.product}
              </h2>
            </div>
            <Status>{active.status}</Status>
          </div>
          <div className="za-card-body" style={{ display: "grid", gap: 16 }}>
            <div className="za-order-detail-pairs">
              <div>
                <small>Original order</small>
                <b>
                  <Link className="za-link" href={`/orders/${active.orderId}`} style={{ marginTop: 0 }}>
                    {active.orderId}
                  </Link>
                </b>
              </div>
              <div>
                <small>Replacement reference</small>
                <b>{active.replacementOrderId}</b>
              </div>
              <div>
                <small>Customer</small>
                <b>{active.customer}</b>
              </div>
              <div>
                <small>Submitted at</small>
                <b>{active.submittedAt}</b>
              </div>
            </div>

            <div className="za-replacement-reason">
              <small>Reported issue</small>
              <b>{active.reason}</b>
              <small>Customer explanation</small>
              <p>{active.description}</p>
              {active.mediaFiles?.length > 0 && (
                <p style={{ marginTop: 10 }}>
                  <strong>Evidence attachments:</strong> {active.mediaFiles.join(", ")}
                </p>
              )}
            </div>

            <div className="za-replacement-decision">
              <Link className="za-btn soft" href={`/orders/${active.orderId}`}>
                Open linked order {active.orderId}
              </Link>
              <PageButton
                soft
                onClick={() =>
                  update.mutate(
                    { id: active.id, status: "Information needed" },
                    { onSuccess: () => show(`More information requested for ${active.id}.`) }
                  )
                }
              >
                Request info
              </PageButton>
              <button
                type="button"
                className="za-btn za-replacement-approve"
                onClick={() =>
                  update.mutate(
                    { id: active.id, status: "Replacement approved" },
                    { onSuccess: () => show(`${active.id} approved for replacement dispatch.`) }
                  )
                }
              >
                <Check size={13} /> Approve replacement
              </button>
            </div>
          </div>
        </section>
        {toast}
      </div>
    );
  }

  return (
    <>
      <Heading
        group="Orders"
        title="Replacements"
        subtitle="Inspect damage claims, media evidence, and dispatch approvals linked to orders."
      />
      <ListCard
        query={query}
        onQuery={setQuery}
        count={rows.length}
        loading={isLoading}
        empty={
          <div className="za-empty">
            <RotateCcw size={20} style={{ margin: "0 auto 8px", opacity: 0.55 }} />
            <strong>No replacement requests yet</strong>
            <div className="za-cell-sub">Requests raised from customer order pages appear here.</div>
          </div>
        }
      >
        <table>
          <thead>
            <tr>
              <th>Request</th>
              <th>Order</th>
              <th>Customer</th>
              <th>Reason</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id} className="za-clickable-row" onClick={() => setActiveId(r.id)}>
                <td>
                  <IconCell
                    icon={<RotateCcw size={14} />}
                    title={r.id}
                    sub={`${r.replacementOrderId} · ${r.submittedAt}`}
                  />
                </td>
                <td onClick={(e) => e.stopPropagation()}>
                  <Link className="za-link" href={`/orders/${r.orderId}`}>
                    {r.orderId}
                  </Link>
                </td>
                <td>{r.customer}</td>
                <td>
                  <div className="za-cell-main">{r.reason}</div>
                  <div className="za-cell-sub">{r.description}</div>
                </td>
                <td>
                  <Status>{r.status}</Status>
                </td>
                <td onClick={(e) => e.stopPropagation()}>
                  <div className="za-inline">
                    <button className="za-mini" onClick={() => setActiveId(r.id)}>
                      <Eye size={12} /> Inspect
                    </button>
                    <button
                      className="za-mini"
                      onClick={() =>
                        update.mutate(
                          { id: r.id, status: "Replacement approved" },
                          { onSuccess: () => show(`${r.id} approved.`) }
                        )
                      }
                    >
                      Approve
                    </button>
                  </div>
                </td>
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
  const { data: orders = [] } = useOrders();
  const [query, setQuery] = useState("");
  const [type, setType] = useState("All");
  const [selected, setSelected] = useState<Customer | null>(null);

  const rows = customers.filter(
    (c) => matches(query, c.name, c.email) && (type === "All" || (type === "Business" ? c.type === "B2B" : c.type !== "B2B"))
  );
  const customerOrders = selected
    ? orders.filter((o) => o.customerEmail === selected.email || o.customer === selected.name)
    : [];

  if (selected) {
    return (
      <div className="za-focused-detail-page">
        <div className="za-detail-top">
          <Heading
            group="Customers"
            title={selected.name}
            subtitle={selected.email}
          />
          <button type="button" className="za-back-link" onClick={() => setSelected(null)}>
            <ChevronLeft size={14} /> Back to customers
          </button>
        </div>

        <section className="za-card za-focused-detail">
          <div className="za-card-head">
            <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
              <span className="za-thumb" style={{ fontWeight: 700 }}>
                {selected.initials}
              </span>
              <div>
                <h2>{selected.name}</h2>
                <small>{selected.email}</small>
              </div>
            </div>
            <span className="za-pill neutral">
              {selected.type === "B2B" ? "Business Buyer" : "Consumer Account"}
            </span>
          </div>
          <div className="za-card-body">
            <div className="za-order-detail-pairs">
              <div>
                <small>Account classification</small>
                <b>{selected.type === "B2B" ? "Business Buyer (B2B)" : "Consumer (B2C)"}</b>
              </div>
              <div>
                <small>Total orders placed</small>
                <b>{selected.orders}</b>
              </div>
              <div>
                <small>Lifetime spend</small>
                <b>{formatMoney(selected.value)}</b>
              </div>
              <div>
                <small>Primary email</small>
                <b>{selected.email}</b>
              </div>
            </div>
          </div>
        </section>

        <section className="za-card">
          <div className="za-card-head">
            <div>
              <h2>Order history</h2>
              <small>{customerOrders.length} linked order(s) in queue</small>
            </div>
          </div>
          {customerOrders.length === 0 ? (
            <div className="za-empty">
              <strong>No linked orders in the active queue</strong>
            </div>
          ) : (
            <div className="za-table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Order ID</th>
                    <th>Date</th>
                    <th>Items</th>
                    <th>Total</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {customerOrders.map((o) => (
                    <tr key={o.id}>
                      <td>
                        <Link className="za-link" href={`/orders/${o.id}`}>
                          {o.id}
                        </Link>
                      </td>
                      <td>{o.date}</td>
                      <td>{o.item}</td>
                      <td>
                        <b>{formatMoney(o.total)}</b>
                      </td>
                      <td>
                        <Status>{o.status}</Status>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>
    );
  }

  return (
    <>
      <Heading
        group="Customers"
        title="Customer directory"
        subtitle="Consumer and business buyer accounts with lifetime order totals."
      />
      <ListCard
        query={query}
        onQuery={setQuery}
        count={rows.length}
        loading={isLoading}
        filters={
          <select
            className="za-filter-input"
            style={{ flex: "0 0 auto", minWidth: 145, minHeight: 34, padding: "0 10px" }}
            aria-label="Customer type"
            value={type}
            onChange={(e) => setType(e.target.value)}
          >
            <option>All</option>
            <option>Consumer</option>
            <option>Business</option>
          </select>
        }
      >
        <table>
          <thead>
            <tr>
              <th>Customer</th>
              <th>Email</th>
              <th>Orders</th>
              <th>Lifetime value</th>
              <th>Account type</th>
              <th>Profile</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((c) => (
              <tr key={c.email} className="za-clickable-row" onClick={() => setSelected(c)}>
                <td>
                  <IconCell icon={<UserCheck size={14} />} title={c.name} sub={c.initials} />
                </td>
                <td>{c.email}</td>
                <td>{c.orders}</td>
                <td>
                  <b>{formatMoney(c.value)}</b>
                </td>
                <td>
                  <span className="za-pill neutral">{c.type === "B2B" ? "Business Buyer" : "B2C"}</span>
                </td>
                <td onClick={(e) => e.stopPropagation()}>
                  <button className="za-mini" onClick={() => setSelected(c)}>
                    View profile
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </ListCard>
    </>
  );
}

/* ───────────── Support Tickets ───────────── */

const TICKET_TABS = ["New tickets", "Resolved tickets"] as const;

export function Support() {
  const { data: tickets = [], isLoading } = useSupportTickets();
  const resolve = useResolveTicket();
  const { toast, show } = useToast();
  const [tab, setTab] = useState<(typeof TICKET_TABS)[number]>("New tickets");
  const [query, setQuery] = useState("");
  const [activeId, setActiveId] = useState<string | null>(null);
  const [replyText, setReplyText] = useState("");

  const inTab = (t: (typeof TICKET_TABS)[number]) =>
    tickets.filter((x) => (t === "New tickets" ? x.status !== "Resolved" : x.status === "Resolved"));
  const rows = inTab(tab).filter((x) => matches(query, x.id, x.customer, x.issue, x.orderId));
  const active = tickets.find((x) => x.id === activeId);

  if (active) {
    return (
      <div className="za-ticket-detail">
        <div className="za-detail-top">
          <Heading
            group="Customers"
            title={`Ticket ${active.id}`}
            subtitle={`Order ${active.orderId} · Received ${active.time}`}
          />
          <button type="button" className="za-back-link" onClick={() => setActiveId(null)}>
            <ChevronLeft size={14} /> Back to tickets
          </button>
        </div>

        <section className="za-card">
          <div className="za-card-head">
            <div>
              <h2>{active.issue}</h2>
              <small>Customer service thread</small>
            </div>
            <Status>{active.status}</Status>
          </div>
          <div className="za-card-body">
            <div className="za-ticket-context">
              <div>
                <small>Customer name</small>
                <b>{active.customer}</b>
              </div>
              <div>
                <small>Customer email</small>
                <b>{active.email}</b>
              </div>
              <div>
                <small>Linked order</small>
                <b>
                  <Link className="za-link" href={`/orders/${active.orderId}`} style={{ marginTop: 0 }}>
                    {active.orderId}
                  </Link>
                </b>
              </div>
            </div>

            {active.status === "Resolved" && (
              <div className="za-ticket-resolver" style={{ marginTop: 14 }}>
                <small>Resolved by</small>
                <b>Support Desk</b>
              </div>
            )}

            <div className="za-chat-history" style={{ marginTop: 16 }}>
              <div className="za-chat-message is-customer">
                <div className="za-chat-message-head">
                  <b>{active.customer}</b>
                  <time>{active.time}</time>
                </div>
                <p>
                  {active.issue} — regarding order {active.orderId}. Please share an update.
                </p>
              </div>
              <div className="za-chat-message is-assistant">
                <div className="za-chat-message-head">
                  <b>AeroPartHub Support Desk</b>
                  <time>Queued</time>
                </div>
                <p>
                  Hello {active.customer}, we have linked your inquiry to order {active.orderId}. Use the composer below to email an update or mark the ticket resolved.
                </p>
              </div>
            </div>

            <div className="za-field" style={{ marginTop: 16 }}>
              <label>
                Support reply
                <textarea
                  value={replyText}
                  onChange={(e) => setReplyText(e.target.value)}
                  placeholder={`Write a response to ${active.email}…`}
                />
              </label>
            </div>

            <div className="za-inline" style={{ marginTop: 12 }}>
              <PageButton
                primary
                onClick={() => {
                  if (!replyText.trim()) return show("Enter a reply message first.");
                  show(`Reply sent to ${active.email} for ${active.id}.`);
                  setReplyText("");
                }}
              >
                <MessageSquareText size={13} /> Send reply
              </PageButton>
              {active.status !== "Resolved" && (
                <PageButton
                  soft
                  onClick={() =>
                    resolve.mutate(active.id, { onSuccess: () => show(`${active.id} resolved.`) })
                  }
                >
                  <Check size={13} /> Resolve ticket
                </PageButton>
              )}
            </div>
          </div>
        </section>
        {toast}
      </div>
    );
  }

  return (
    <>
      <Heading
        group="Customers"
        title="Support tickets"
        subtitle="Order-linked inquiries from storefront customers, newest first."
      />
      <section className="za-card za-ticket-queue">
        <Tabs
          tabs={TICKET_TABS}
          value={tab}
          onChange={setTab}
          counts={{ "New tickets": inTab("New tickets").length, "Resolved tickets": inTab("Resolved tickets").length }}
        />
        <ListCard query={query} onQuery={setQuery} count={rows.length} loading={isLoading}>
          <table>
            <thead>
              <tr>
                <th>Ticket</th>
                <th>Customer</th>
                <th>Issue</th>
                <th>Received</th>
                <th>Status</th>
                {tab === "Resolved tickets" && <th>Resolved by</th>}
                <th>Order</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((x) => (
                <tr
                  key={x.id}
                  className="za-clickable-row"
                  onClick={() => {
                    setActiveId(x.id);
                    setReplyText("");
                  }}
                >
                  <td>
                    <span className="za-link">{x.id}</span>
                  </td>
                  <td>
                    <IconCell icon={<LifeBuoy size={14} />} title={x.customer} sub={x.email} />
                  </td>
                  <td>{x.issue}</td>
                  <td>{x.time}</td>
                  <td>
                    <Status>{x.status}</Status>
                  </td>
                  {tab === "Resolved tickets" && <td>Support Desk</td>}
                  <td onClick={(e) => e.stopPropagation()}>
                    <Link className="za-link" href={`/orders/${x.orderId}`}>
                      {x.orderId}
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </ListCard>
      </section>
      {toast}
    </>
  );
}

/* ───────────── B2B Orders ───────────── */

export function B2bOrders() {
  const router = useRouter();
  const { data: orders = [], isLoading } = useOrders();
  const { data: customers = [] } = useCustomers();
  const [query, setQuery] = useState("");
  const b2b = orders
    .filter((o) => isB2bOrder(o, customers))
    .filter((o) => matches(query, o.id, o.customer, o.item));

  return (
    <>
      <Heading
        group="Orders"
        title="B2B orders"
        subtitle="Commercial and institutional orders placed under verified business accounts."
      />
      <ListCard
        query={query}
        onQuery={setQuery}
        count={b2b.length}
        loading={isLoading}
        empty={
          <div className="za-empty">
            <Package size={20} style={{ margin: "0 auto 8px", opacity: 0.55 }} />
            <strong>No business orders yet</strong>
          </div>
        }
      >
        <table>
          <thead>
            <tr>
              <th>Order</th>
              <th>Business</th>
              <th>Date</th>
              <th>Total</th>
              <th>Status</th>
              <th>Payment</th>
              <th>Tracking</th>
            </tr>
          </thead>
          <tbody>
            {b2b.map((o) => (
              <tr
                key={o.id}
                className="za-clickable-row"
                tabIndex={0}
                role="button"
                onClick={() => router.push(`/orders/${o.id}`)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    router.push(`/orders/${o.id}`);
                  }
                }}
              >
                <td>
                  <Link className="za-link" href={`/orders/${o.id}`} onClick={(e) => e.stopPropagation()}>
                    {o.id}
                  </Link>
                </td>
                <td>
                  <IconCell icon={<Building2 size={14} />} title={o.customer} sub={o.item} />
                </td>
                <td>{o.date}</td>
                <td>
                  <b>{formatMoney(o.total)}</b>
                </td>
                <td>
                  <Status>{o.status}</Status>
                </td>
                <td>{o.payment}</td>
                <td>{o.track}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </ListCard>
    </>
  );
}
