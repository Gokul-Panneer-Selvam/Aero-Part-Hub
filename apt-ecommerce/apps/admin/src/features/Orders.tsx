"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  CreditCard,
  Download,
  Mail,
  Package,
  RefreshCw,
  Search,
  Send,
  Truck,
  Users,
} from "lucide-react";
import {
  useBookManualShipment,
  useOrders,
  useProducts,
  useResendShipmentNotification,
  useUpdateOrderStatus,
} from "@aeroparthub/data";
import {
  COURIER_OPTIONS,
  errorMessage,
  formatMoney,
  formatShipmentDateLabel,
  formatShipmentNotificationText,
  getOrderLines,
  nextOrderStatus,
  ORDER_STATUSES,
  productPhotoFile,
} from "@aeroparthub/utils";
import { useToast } from "@/lib/useToast";
import { Heading, IconCell, LoadingBlock, PageButton, Status, Tabs } from "@/components/ui";

const TABS = ["All orders", ...ORDER_STATUSES] as const;
const isBusiness = (customer: string) => customer.includes("LLP") || customer.includes("Academy");

function exportCsv(
  rows: { id: string; customer: string; date: string; total: number; status: string; payment: string; track: string }[]
) {
  const esc = (v: string | number) => `"${String(v).replace(/"/g, '""')}"`;
  const csv = [
    ["Order", "Customer", "Date", "Total", "Status", "Payment", "Tracking"].join(","),
    ...rows.map((o) => [o.id, o.customer, o.date, o.total, o.status, o.payment, o.track].map(esc).join(",")),
  ].join("\n");
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = "order-queue.csv";
  a.click();
  URL.revokeObjectURL(url);
}

export function OrdersList() {
  const router = useRouter();
  const { data: orders = [], isLoading } = useOrders();
  const [tab, setTab] = useState<string>("All orders");
  const [query, setQuery] = useState("");
  const [buyerType, setBuyerType] = useState("All");

  const q = query.trim().toLowerCase();
  const counts = Object.fromEntries(
    TABS.map((s) => [s, s === "All orders" ? orders.length : orders.filter((o) => o.status === s).length])
  );
  const visible = (tab === "All orders" ? orders : orders.filter((o) => o.status === tab))
    .filter((o) => buyerType === "All" || (buyerType === "Business" ? isBusiness(o.customer) : !isBusiness(o.customer)))
    .filter((o) => !q || `${o.id} ${o.customer} ${o.payment} ${o.track}`.toLowerCase().includes(q));

  return (
    <>
      <Heading
        group="Orders"
        title="Order queue"
        subtitle="A status-led queue for every order. Status changes and manual courier dispatch move each order into its matching tab."
        actions={
          <PageButton soft onClick={() => exportCsv(visible)}>
            <Download size={13} /> Export CSV
          </PageButton>
        }
      />

      <section className="za-card za-status-queue">
        <Tabs tabs={TABS} value={tab} onChange={setTab} counts={counts} />

        <div className="za-table-tools">
          <div className="za-filter-input">
            <Search size={13} color="#768295" />
            <input
              placeholder="Search order ID, customer, payment, or tracking..."
              aria-label="Search orders"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <select
            className="za-filter-input"
            style={{ flex: "0 0 auto", minWidth: 155, minHeight: 34, padding: "0 10px" }}
            aria-label="Filter by buyer type"
            value={buyerType}
            onChange={(e) => setBuyerType(e.target.value)}
          >
            <option value="All">All buyer types</option>
            <option value="Business">Business Buyer (B2B)</option>
            <option value="B2C">Consumer (B2C)</option>
          </select>
          <span className="za-tool-spacer" />
          <span className="za-tool-note">{visible.length} matching records</span>
        </div>

        {isLoading ? (
          <LoadingBlock />
        ) : (
          <div className="za-table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Order</th>
                  <th>Customer</th>
                  <th>Date</th>
                  <th>Total</th>
                  <th>Status</th>
                  <th>Payment</th>
                  <th>Type</th>
                  <th>Tracking / Courier</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {visible.map((o) => (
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
                      <IconCell icon={<Package size={14} />} title={o.customer} sub={o.item} />
                    </td>
                    <td>{o.date}</td>
                    <td>
                      <b>{formatMoney(o.total)}</b>
                    </td>
                    <td>
                      <Status>{o.status}</Status>
                    </td>
                    <td>
                      {o.payment.includes("Razorpay")
                        ? `Paid · ${o.payment.split("·")[1]?.trim() ?? "Online"}`
                        : o.payment}
                    </td>
                    <td>
                      <span className="za-pill neutral">{isBusiness(o.customer) ? "Business Buyer" : "B2C"}</span>
                    </td>
                    <td>{o.track || "Not assigned"}</td>
                    <td onClick={(e) => e.stopPropagation()}>
                      <Link className="za-mini" href={`/orders/${o.id}`}>
                        Inspect
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {visible.length === 0 && (
              <div className="za-empty">
                <Package size={20} style={{ margin: "0 auto 8px", opacity: 0.55 }} />
                <strong>No orders in {tab.toLowerCase()}</strong>
                <div className="za-cell-sub">Status changes will move matching orders into this tab.</div>
              </div>
            )}
          </div>
        )}

        <div className="za-pager">
          <span>
            Showing {visible.length ? `1–${visible.length}` : "0"} of {visible.length} records
          </span>
          <div className="za-inline">
            <button aria-label="Previous page" disabled>
              <ChevronLeft size={13} />
            </button>
            <button aria-label="Next page" disabled>
              <ChevronRight size={13} />
            </button>
          </div>
        </div>
      </section>
    </>
  );
}

export function OrderDetail({ orderId }: { orderId: string }) {
  const { data: orders = [], isLoading } = useOrders();
  const { data: products = [] } = useProducts();
  const update = useUpdateOrderStatus();
  const bookShipment = useBookManualShipment();
  const resendNotification = useResendShipmentNotification();
  const { toast, show } = useToast();
  const order = orders.find((o) => o.id === orderId);

  const todayIso = new Date().toISOString().slice(0, 10);
  const plus4Iso = new Date(Date.now() + 4 * 86_400_000).toISOString().slice(0, 10);
  const [courierCompany, setCourierCompany] = useState<string>("DTDC");
  const [customCourierName, setCustomCourierName] = useState("");
  const [awb, setAwb] = useState("");
  const [trackingUrl, setTrackingUrl] = useState("");
  const [dispatchDate, setDispatchDate] = useState(todayIso);
  const [expectedDeliveryDate, setExpectedDeliveryDate] = useState(plus4Iso);
  const [remarks, setRemarks] = useState("");

  useEffect(() => {
    if (!order?.shipment) return;
    const saved = order.shipment.courierCompany;
    const isPreset = (COURIER_OPTIONS as readonly string[]).includes(saved) && saved !== "Other Courier";
    setCourierCompany(isPreset ? saved : "Other Courier");
    setCustomCourierName(isPreset ? "" : saved);
    setAwb(order.shipment.awb);
    setTrackingUrl(order.shipment.trackingUrl ?? "");
    if (order.shipment.dispatchDate) setDispatchDate(order.shipment.dispatchDate);
    if (order.shipment.expectedDeliveryDate) setExpectedDeliveryDate(order.shipment.expectedDeliveryDate);
    setRemarks(order.shipment.remarks ?? "");
  }, [order?.id, order?.shipment]);

  if (isLoading) return <LoadingBlock />;
  if (!order) {
    return (
      <div className="za-empty">
        <strong>Order {orderId} not found.</strong>
        <div style={{ marginTop: 12 }}>
          <Link className="za-btn soft" href="/orders">
            Back to order queue
          </Link>
        </div>
      </div>
    );
  }

  const attempts = order.paymentAttempts ?? [];
  const next = nextOrderStatus(order.status);
  const lines = getOrderLines(order, products);
  const resolvedCourier =
    (courierCompany === "Other Courier" ? customCourierName : courierCompany).trim() || "Courier";
  const isPaid =
    attempts.some((a) => a.status.toLowerCase() === "paid") || /paid|razorpay/i.test(order.payment);

  const setStatus = (status: string) => {
    if (status === "Shipped" && !order.shipment) {
      show("Enter and save the manual courier booking details to mark this order Shipped.");
      return;
    }
    update.mutate(
      { orderId: order.id, status },
      {
        onSuccess: () => show(`${order.id} moved to ${status}.`),
        onError: (e) => show(errorMessage(e)),
      }
    );
  };

  const submitManualShipment = (event: FormEvent) => {
    event.preventDefault();
    if (courierCompany === "Other Courier" && !customCourierName.trim()) {
      show("Enter the courier company name.");
      return;
    }
    if (!awb.trim()) {
      show("Enter the AWB / tracking number.");
      return;
    }
    bookShipment.mutate(
      {
        orderId: order.id,
        input: {
          courierCompany,
          customCourierName: courierCompany === "Other Courier" ? customCourierName.trim() : undefined,
          awb: awb.trim(),
          trackingUrl: trackingUrl.trim() || undefined,
          dispatchDate,
          expectedDeliveryDate,
          remarks: remarks.trim() || undefined,
        },
      },
      {
        onSuccess: () => show(`Shipment booked for ${order.id}. Status changed to Shipped and email sent.`),
        onError: (e) => show(errorMessage(e)),
      }
    );
  };

  const resendEmail = () => {
    resendNotification.mutate(
      { orderId: order.id, shipmentId: order.shipment?.id },
      {
        onSuccess: () => show(`Shipment notification email resent for ${order.id}.`),
        onError: (e) => show(errorMessage(e)),
      }
    );
  };

  const emailPreview =
    order.shipment?.notificationEmailPreview ??
    formatShipmentNotificationText({
      customerName: order.customer,
      orderNumber: order.id,
      courierName: order.shipment?.courierCompany ?? resolvedCourier,
      awb: order.shipment?.awb ?? (awb.trim() || "[AWB Number]"),
      trackingUrl: order.shipment ? order.shipment.trackingUrl : trackingUrl.trim() || undefined,
      expectedDeliveryDate: order.shipment?.expectedDeliveryDate ?? expectedDeliveryDate,
    });

  const timelineSteps = ["Ordered", "Processing", "Packed", "Shipped", "Delivered"] as const;
  const currentStepIdx = timelineSteps.indexOf(order.status as (typeof timelineSteps)[number]);

  return (
    <div className="za-order-detail">
      <div className="za-detail-top">
        <Heading
          group="Orders"
          title={`Order ${order.id}`}
          subtitle="Order items, customer verification, manual courier dispatch, and payment records."
        />
        <Link className="za-back-link" href="/orders">
          <ChevronLeft size={14} /> Back to order queue
        </Link>
      </div>

      <section className="za-card">
        <div className="za-card-head">
          <div>
            <div className="za-eyebrow">Order overview</div>
            <h2 className="za-order-number">{order.id}</h2>
          </div>
          <Status>{order.status}</Status>
        </div>
        <div className="za-card-body">
          <div className="za-order-summary">
            <div>
              <Package size={16} />
              <span>
                Order date
                <b>{order.date}</b>
              </span>
            </div>
            <div>
              <Truck size={16} />
              <span>
                Fulfilment stage
                <b>{order.status}</b>
              </span>
            </div>
            <div>
              <CreditCard size={16} />
              <span>
                Payment status
                <b>{isPaid ? "Paid" : "Pending"}</b>
              </span>
            </div>
          </div>
        </div>
      </section>

      <section className="za-card">
        <div className="za-card-head">
          <div>
            <h2>Customer details</h2>
            <small>Buyer account and delivery context</small>
          </div>
          <Users size={15} color="#768295" />
        </div>
        <div className="za-card-body">
          <div className="za-order-detail-pairs">
            <div>
              <small>Customer name</small>
              <b>{order.customer}</b>
            </div>
            <div>
              <small>Account type</small>
              <b>{isBusiness(order.customer) ? "Business Buyer (GST eligible)" : "Consumer account"}</b>
            </div>
            {order.customerEmail && (
              <div>
                <small>Customer email</small>
                <b>{order.customerEmail}</b>
              </div>
            )}
            <div>
              <small>Current tracking summary</small>
              <b>{order.shipment ? `${order.shipment.courierCompany} · ${order.shipment.awb}` : order.track}</b>
            </div>
          </div>
        </div>
      </section>

      <section className="za-card">
        <div className="za-card-head">
          <div>
            <h2>Order items</h2>
            <small>
              {lines.length} {lines.length === 1 ? "line item" : "line items"}
            </small>
          </div>
        </div>
        <div className="za-table-wrap">
          <table className="za-order-items-table">
            <thead>
              <tr>
                <th>Product</th>
                <th>SKU</th>
                <th>Quantity</th>
                <th>Unit price</th>
                <th>Subtotal</th>
              </tr>
            </thead>
            <tbody>
              {lines.map((l) => (
                <tr key={l.key}>
                  <td>
                    <div className="za-order-item">
                      {l.product && (
                        <span className="za-order-product-image">
                          <img src={`/images/${productPhotoFile(l.product)}`} alt="" />
                        </span>
                      )}
                      <b>{l.name}</b>
                    </div>
                  </td>
                  <td>{l.product?.sku ?? "—"}</td>
                  <td>{l.quantity}</td>
                  <td>{l.product ? formatMoney(l.product.price) : "—"}</td>
                  <td>
                    <b>{l.product ? formatMoney(l.product.price * l.quantity) : "—"}</b>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="za-order-items-total">
          <span>Order total (GST inclusive)</span>
          <b>{formatMoney(order.total)}</b>
        </div>
      </section>

      <div className="za-grid-2">
        <section className="za-card">
          <div className="za-card-head">
            <div>
              <h2>{order.shipment ? "Shipment & courier details" : "Manual courier booking"}</h2>
              <small>
                {order.shipment
                  ? "Booked manually outside storefront; customer notified via email"
                  : "Enter courier & AWB details once packed; saving marks Shipped and emails the customer"}
              </small>
            </div>
            <Truck size={15} color="#1764d7" />
          </div>
          {order.shipment ? (
            <div className="za-card-body">
              <div className="za-order-detail-pairs">
                <div>
                  <small>Courier company</small>
                  <b>{order.shipment.courierCompany}</b>
                </div>
                <div>
                  <small>AWB / tracking number</small>
                  <b>{order.shipment.awb}</b>
                </div>
                <div>
                  <small>Tracking link</small>
                  <b>
                    {order.shipment.trackingUrl ? (
                      <a
                        className="za-link"
                        href={order.shipment.trackingUrl}
                        target="_blank"
                        rel="noreferrer"
                        style={{ marginTop: 0 }}
                      >
                        {order.shipment.trackingUrl}
                      </a>
                    ) : (
                      "Not provided"
                    )}
                  </b>
                </div>
                <div>
                  <small>Dispatch date</small>
                  <b>{formatShipmentDateLabel(order.shipment.dispatchDate) || "Not recorded"}</b>
                </div>
                <div>
                  <small>Expected delivery date</small>
                  <b>{formatShipmentDateLabel(order.shipment.expectedDeliveryDate) || "Not recorded"}</b>
                </div>
                <div>
                  <small>Notification sent</small>
                  <b>{order.shipment.notifiedAt || "Sent automatically on ship"}</b>
                </div>
                {order.shipment.remarks && (
                  <div className="za-order-address">
                    <small>Shipping remarks</small>
                    <b>{order.shipment.remarks}</b>
                  </div>
                )}
              </div>

              <div className="za-email-preview-box" style={{ marginTop: 14 }}>
                <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 6 }}>
                  <Mail size={13} color="#1764d7" />
                  <strong>Customer email notification</strong>
                </div>
                <pre>{emailPreview}</pre>
              </div>

              <div className="za-inline" style={{ marginTop: 12 }}>
                <PageButton primary disabled={resendNotification.isPending} onClick={resendEmail}>
                  <RefreshCw size={13} />{" "}
                  {resendNotification.isPending ? "Sending…" : "Resend notification"}
                </PageButton>
              </div>
            </div>
          ) : (
            <form className="za-card-body" onSubmit={submitManualShipment}>
              {order.status === "Ordered" && (
                <div className="za-notice" style={{ marginBottom: 12 }}>
                  Move the order to Processing or Packed before booking the courier, or save once packed.
                </div>
              )}
              {order.status === "Cancelled" ? (
                <div className="za-notice">Cancelled orders cannot be shipped.</div>
              ) : (
                <>
                  <div className="za-manual-courier-grid">
                    <div className="za-field">
                      <label>
                        Courier company
                        <select
                          value={courierCompany}
                          onChange={(e) => setCourierCompany(e.target.value)}
                          required
                        >
                          {COURIER_OPTIONS.map((c) => (
                            <option key={c} value={c}>
                              {c}
                            </option>
                          ))}
                        </select>
                      </label>
                    </div>

                    {courierCompany === "Other Courier" && (
                      <div className="za-field">
                        <label>
                          Other courier name
                          <input
                            type="text"
                            required
                            value={customCourierName}
                            onChange={(e) => setCustomCourierName(e.target.value)}
                            placeholder="Enter courier name"
                          />
                        </label>
                      </div>
                    )}

                    <div className="za-field">
                      <label>
                        AWB / tracking number
                        <input
                          type="text"
                          required
                          value={awb}
                          onChange={(e) => setAwb(e.target.value)}
                          placeholder="e.g. D12374820"
                        />
                      </label>
                    </div>

                    <div className="za-field">
                      <label>
                        Tracking link (optional)
                        <input
                          type="url"
                          value={trackingUrl}
                          onChange={(e) => setTrackingUrl(e.target.value)}
                          placeholder="https://tracking.example.com/..."
                        />
                      </label>
                    </div>

                    <div className="za-field">
                      <label>
                        Dispatch date
                        <input
                          type="date"
                          required
                          value={dispatchDate}
                          onChange={(e) => setDispatchDate(e.target.value)}
                        />
                      </label>
                    </div>

                    <div className="za-field">
                      <label>
                        Expected delivery date
                        <input
                          type="date"
                          required
                          value={expectedDeliveryDate}
                          onChange={(e) => setExpectedDeliveryDate(e.target.value)}
                        />
                      </label>
                    </div>

                    <div className="za-field" style={{ gridColumn: "1 / -1" }}>
                      <label>
                        Shipping remarks (optional)
                        <textarea
                          rows={2}
                          value={remarks}
                          onChange={(e) => setRemarks(e.target.value)}
                          placeholder="Parcel weight, box count, or handover notes"
                        />
                      </label>
                    </div>
                  </div>

                  <div className="za-email-preview-box" style={{ marginTop: 12 }}>
                    <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 6 }}>
                      <Mail size={13} color="#1764d7" />
                      <strong>Notification email preview</strong>
                    </div>
                    <pre>{emailPreview}</pre>
                  </div>

                  <div className="za-inline" style={{ marginTop: 12 }}>
                    <button
                      type="submit"
                      className="za-btn primary"
                      disabled={bookShipment.isPending || order.status === "Ordered"}
                    >
                      <Send size={13} />{" "}
                      {bookShipment.isPending ? "Saving & notifying…" : "Save shipment & mark Shipped"}
                    </button>
                  </div>
                </>
              )}
            </form>
          )}
        </section>

        <section className="za-card">
          <div className="za-card-head">
            <div>
              <h2>Payment details</h2>
              <small>Recorded charge &amp; gateway method</small>
            </div>
            <CreditCard size={15} color="#768295" />
          </div>
          <div className="za-card-body">
            <div className="za-order-actual-amount" style={{ marginBottom: 14 }}>
              <small className="za-eyebrow">Actual order charge</small>
              <strong>{formatMoney(order.total)}</strong>
            </div>
            <div className="za-order-detail-pairs">
              <div>
                <small>Payment method</small>
                <b>{order.payment}</b>
              </div>
              <div>
                <small>Gateway reference</small>
                <b>{attempts.find((a) => a.status.toLowerCase() === "paid")?.reference ?? "Pending"}</b>
              </div>
            </div>
          </div>
        </section>
      </div>

      <section className="za-card">
        <div className="za-card-head">
          <div>
            <h2>Payment attempt history</h2>
            <small>All recorded checkout and capture transactions</small>
          </div>
        </div>
        {attempts.length ? (
          <div className="za-table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Attempt</th>
                  <th>Time</th>
                  <th>Method</th>
                  <th>Amount</th>
                  <th>Result</th>
                  <th>Gateway reference</th>
                </tr>
              </thead>
              <tbody>
                {attempts.map((a, i) => (
                  <tr key={`${a.reference}-${i}`}>
                    <td>
                      <b>#{i + 1}</b>
                    </td>
                    <td>{a.at || "—"}</td>
                    <td>{a.method}</td>
                    <td>
                      <b>{formatMoney(a.amount)}</b>
                    </td>
                    <td>
                      <Status>{a.status}</Status>
                    </td>
                    <td>{a.reference}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="za-empty">
            <strong>No payment attempts recorded</strong>
            <div className="za-cell-sub">Gateway attempts for this order will appear here.</div>
          </div>
        )}
      </section>

      <div className="za-grid-2">
        <section className="za-card">
          <div className="za-card-head">
            <div>
              <h2>Fulfilment timeline</h2>
              <small>Progress from order placement to completion</small>
            </div>
          </div>
          <div className="za-card-body">
            <div className="za-order-timeline">
              {timelineSteps.map((step, i) => {
                const done = currentStepIdx >= i || order.status === "Replaced";
                return (
                  <div
                    key={step}
                    className={`za-order-timeline-event ${done ? "is-complete" : "is-pending"}`}
                  >
                    <i />
                    <span>
                      <b>{step}</b>
                      <small>
                        {step === "Ordered"
                          ? `Placed on ${order.date}`
                          : step === "Shipped" && order.shipment
                            ? `${order.shipment.courierCompany} · AWB ${order.shipment.awb}`
                            : done
                              ? "Completed"
                              : "Pending next step"}
                      </small>
                    </span>
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        <section className="za-card">
          <div className="za-card-head">
            <div>
              <h2>Order processing actions</h2>
              <small>Move status along the fulfilment workflow</small>
            </div>
          </div>
          <div className="za-card-body">
            <div className="za-order-process-actions">
              {ORDER_STATUSES.filter((s) => s !== "Cancelled").map((statusOption) => (
                <button
                  key={statusOption}
                  type="button"
                  className={`za-btn ${order.status === statusOption ? "primary" : "soft"}`}
                  disabled={order.status === statusOption}
                  onClick={() => setStatus(statusOption)}
                >
                  {statusOption}
                </button>
              ))}
            </div>

            <div className="za-order-cancel">
              {next && (
                <div style={{ marginRight: "auto" }}>
                  <PageButton primary onClick={() => setStatus(next)}>
                    Advance to {next} <ArrowRight size={13} />
                  </PageButton>
                </div>
              )}
              {order.status !== "Cancelled" && (
                <PageButton danger onClick={() => setStatus("Cancelled")}>
                  Cancel order
                </PageButton>
              )}
            </div>
          </div>
        </section>
      </div>

      {toast}
    </div>
  );
}
