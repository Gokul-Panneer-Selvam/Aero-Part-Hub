"use client";

import { useState, type FormEvent } from "react";
import { Check, ChevronLeft, Eye, Percent, Plus, Search, Send, ShoppingCart, Zap } from "lucide-react";
import {
  useAbandonedCarts,
  useBroadcasts,
  useCoupons,
  useDeals,
  useProducts,
  useRemindCart,
  useSaveCoupon,
  useSaveDeal,
  useSendBroadcast,
} from "@aeroparthub/data";
import type { AbandonedCart, BroadcastChannel, Coupon, Deal, DiscountKind } from "@aeroparthub/types";
import { formatMoney } from "@aeroparthub/utils";
import { useToast } from "@/lib/useToast";
import { Heading, IconCell, ListCard, Modal, PageButton, Status, Tabs, matches } from "@/components/ui";

const off = (kind: DiscountKind, value: number) =>
  kind === "percent" ? `${value}% off` : `${formatMoney(value)} off`;

/* ───────────── Coupons ───────────── */

function CouponForm({
  coupon,
  onClose,
  onSave,
}: {
  coupon: Coupon | null;
  onClose: () => void;
  onSave: (c: Omit<Coupon, "id" | "used"> & { id?: string }) => void;
}) {
  const [code, setCode] = useState(coupon?.code ?? "");
  const [kind, setKind] = useState<DiscountKind>(coupon?.kind ?? "percent");
  const [value, setValue] = useState(String(coupon?.value ?? 10));
  const [minOrder, setMinOrder] = useState(String(coupon?.minOrder ?? 2000));
  const [limit, setLimit] = useState(String(coupon?.usageLimit ?? 500));
  const [expires, setExpires] = useState(coupon?.expires ?? "");
  const [error, setError] = useState("");

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!code.trim() || !(Number(value) > 0) || !expires || (kind === "percent" && Number(value) > 100)) {
      return setError("Enter a coupon code, valid discount value, and expiry date.");
    }
    onSave({
      id: coupon?.id,
      code: code.trim().toUpperCase(),
      kind,
      value: Number(value),
      minOrder: Number(minOrder) || 0,
      usageLimit: Number(limit) || 0,
      expires,
      active: coupon?.active ?? true,
    });
  };

  return (
    <Modal title={coupon ? `Edit coupon ${coupon.code}` : "Create coupon code"} onClose={onClose}>
      <form className="za-form-grid" onSubmit={submit}>
        <div className="za-field">
          <label>
            Coupon code
            <input
              value={code}
              onChange={(e) => setCode(e.target.value)}
              placeholder="BUILD10"
              disabled={!!coupon}
            />
          </label>
        </div>
        <div className="za-field">
          <label>
            Discount type
            <select value={kind} onChange={(e) => setKind(e.target.value as DiscountKind)}>
              <option value="percent">Percentage off</option>
              <option value="flat">Flat amount</option>
            </select>
          </label>
        </div>
        <div className="za-field">
          <label>
            Value
            <input type="number" min={1} value={value} onChange={(e) => setValue(e.target.value)} />
          </label>
        </div>
        <div className="za-field">
          <label>
            Minimum order (INR)
            <input type="number" min={0} value={minOrder} onChange={(e) => setMinOrder(e.target.value)} />
          </label>
        </div>
        <div className="za-field">
          <label>
            Usage limit
            <input type="number" min={0} value={limit} onChange={(e) => setLimit(e.target.value)} />
          </label>
        </div>
        <div className="za-field">
          <label>
            Expiry date
            <input type="date" value={expires} onChange={(e) => setExpires(e.target.value)} />
          </label>
        </div>
        {error && (
          <div className="za-notice full" role="alert" style={{ color: "#a0494b" }}>
            {error}
          </div>
        )}
        <div className="za-modal-actions full">
          <PageButton type="button" onClick={onClose}>
            Cancel
          </PageButton>
          <PageButton primary>
            <Check size={13} /> {coupon ? "Save coupon" : "Create coupon"}
          </PageButton>
        </div>
      </form>
    </Modal>
  );
}

export function Coupons() {
  const { data: coupons = [], isLoading } = useCoupons();
  const save = useSaveCoupon();
  const { toast, show } = useToast();
  const [editing, setEditing] = useState<Coupon | "new" | null>(null);
  const [query, setQuery] = useState("");
  const couponsRows = coupons.filter((c) => matches(query, c.code));

  const persist = (c: Omit<Coupon, "id" | "used"> & { id?: string }, message: string) =>
    save.mutate(c, {
      onSuccess: () => {
        setEditing(null);
        show(message);
      },
      onError: (e) => show(e.message),
    });

  return (
    <>
      <Heading
        group="Marketing"
        title="Coupons"
        subtitle="Manage promotional codes that customers can redeem in cart & checkout."
        actions={
          <PageButton primary onClick={() => setEditing("new")}>
            <Plus size={13} /> Create coupon
          </PageButton>
        }
      />
      <ListCard query={query} onQuery={setQuery} count={couponsRows.length} loading={isLoading}>
        <table>
          <thead>
            <tr>
              <th>Code</th>
              <th>Discount</th>
              <th>Min. order</th>
              <th>Used</th>
              <th>Expires</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {couponsRows.map((c) => (
              <tr key={c.id}>
                <td>
                  <IconCell icon={<Percent size={14} />} title={c.code} />
                </td>
                <td>{off(c.kind, c.value)}</td>
                <td>{formatMoney(c.minOrder)}</td>
                <td>
                  {c.used} / {c.usageLimit}
                </td>
                <td>{c.expires}</td>
                <td>
                  <Status>{c.active ? "Active" : "Inactive"}</Status>
                </td>
                <td>
                  <div className="za-inline">
                    <button className="za-mini" onClick={() => setEditing(c)}>
                      Edit
                    </button>
                    <button
                      className="za-mini"
                      onClick={() =>
                        persist(
                          { ...c, active: !c.active },
                          `${c.code} ${c.active ? "deactivated" : "activated"}.`
                        )
                      }
                    >
                      {c.active ? "Deactivate" : "Activate"}
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </ListCard>

      {editing && (
        <CouponForm
          coupon={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onSave={(c) => persist(c, c.id ? "Coupon updated." : "Coupon created.")}
        />
      )}
      {toast}
    </>
  );
}

/* ───────────── Deals ───────────── */

function DealForm({
  deal,
  onClose,
  onSave,
}: {
  deal: Deal | null;
  onClose: () => void;
  onSave: (d: Omit<Deal, "id"> & { id?: string }) => void;
}) {
  const { data: products = [] } = useProducts();
  const [name, setName] = useState(deal?.name ?? "");
  const [productId, setProductId] = useState(deal?.productId ?? 0);
  const [skuFilter, setSkuFilter] = useState("");
  const [kind, setKind] = useState<DiscountKind>(deal?.kind ?? "percent");
  const [value, setValue] = useState(String(deal?.value ?? 15));
  const [starts, setStarts] = useState(deal?.starts ?? "");
  const [ends, setEnds] = useState(deal?.ends ?? "");
  const [error, setError] = useState("");

  const matchingProducts = products.filter((p) => matches(skuFilter, p.name, p.sku, p.brand));
  const selectedId = productId || matchingProducts[0]?.id || products[0]?.id || 0;

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!name.trim() || !selectedId || !(Number(value) > 0) || !starts || !ends || ends < starts) {
      return setError("Enter a promotion name, product, discount, and valid start/end dates.");
    }
    onSave({
      id: deal?.id,
      name: name.trim(),
      productId: selectedId,
      kind,
      value: Number(value),
      starts,
      ends,
      active: deal?.active ?? true,
    });
  };

  return (
    <Modal title={deal ? "Edit deal" : "Create featured deal"} onClose={onClose}>
      <form className="za-form-grid" onSubmit={submit}>
        <div className="za-field full">
          <label>
            Promotion name
            <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Weekend Flight Deal" />
          </label>
        </div>
        <div className="za-field full">
          <label>
            Filter product by SKU or name
            <input
              value={skuFilter}
              onChange={(e) => setSkuFilter(e.target.value)}
              placeholder="Search SKU or title…"
            />
          </label>
        </div>
        <div className="za-field full">
          <label>
            Featured product
            <select value={selectedId} onChange={(e) => setProductId(Number(e.target.value))}>
              {(matchingProducts.length ? matchingProducts : products).map((p) => (
                <option key={p.id} value={p.id}>
                  {p.sku} · {p.name}
                </option>
              ))}
            </select>
          </label>
        </div>
        <div className="za-field">
          <label>
            Discount type
            <select value={kind} onChange={(e) => setKind(e.target.value as DiscountKind)}>
              <option value="percent">Percentage</option>
              <option value="flat">Flat amount</option>
            </select>
          </label>
        </div>
        <div className="za-field">
          <label>
            Discount value
            <input type="number" min={1} value={value} onChange={(e) => setValue(e.target.value)} />
          </label>
        </div>
        <div className="za-field">
          <label>
            Starts
            <input type="date" value={starts} onChange={(e) => setStarts(e.target.value)} />
          </label>
        </div>
        <div className="za-field">
          <label>
            Ends
            <input type="date" value={ends} onChange={(e) => setEnds(e.target.value)} />
          </label>
        </div>
        {error && (
          <div className="za-notice full" role="alert" style={{ color: "#a0494b" }}>
            {error}
          </div>
        )}
        <div className="za-modal-actions full">
          <PageButton type="button" onClick={onClose}>
            Cancel
          </PageButton>
          <PageButton primary>
            <Check size={13} /> {deal ? "Save deal" : "Create deal"}
          </PageButton>
        </div>
      </form>
    </Modal>
  );
}

export function Deals() {
  const { data: deals = [], isLoading } = useDeals();
  const { data: products = [] } = useProducts();
  const save = useSaveDeal();
  const { toast, show } = useToast();
  const [editing, setEditing] = useState<Deal | "new" | null>(null);
  const [query, setQuery] = useState("");
  const dealsRows = deals.filter((d) =>
    matches(query, d.name, products.find((p) => p.id === d.productId)?.name)
  );

  const persist = (d: Omit<Deal, "id"> & { id?: string }, message: string) =>
    save.mutate(d, {
      onSuccess: () => {
        setEditing(null);
        show(message);
      },
    });

  return (
    <>
      <Heading
        group="Marketing"
        title="Deals"
        subtitle="Time-boxed offers highlighted across the Deals tab and storefront hero."
        actions={
          <PageButton primary onClick={() => setEditing("new")}>
            <Plus size={13} /> New deal
          </PageButton>
        }
      />
      <ListCard query={query} onQuery={setQuery} count={dealsRows.length} loading={isLoading}>
        <table>
          <thead>
            <tr>
              <th>Deal</th>
              <th>Product</th>
              <th>Discount</th>
              <th>Runs</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {dealsRows.map((d) => (
              <tr key={d.id}>
                <td>
                  <IconCell icon={<Zap size={14} />} title={d.name} />
                </td>
                <td>{products.find((p) => p.id === d.productId)?.name ?? `#${d.productId}`}</td>
                <td>{off(d.kind, d.value)}</td>
                <td>
                  {d.starts} → {d.ends}
                </td>
                <td>
                  <Status>{d.active ? "Active" : "Inactive"}</Status>
                </td>
                <td>
                  <div className="za-inline">
                    <button className="za-mini" onClick={() => setEditing(d)}>
                      Edit
                    </button>
                    <button
                      className="za-mini"
                      onClick={() =>
                        persist(
                          { ...d, active: !d.active },
                          `${d.name} ${d.active ? "paused" : "activated"}.`
                        )
                      }
                    >
                      {d.active ? "Pause" : "Activate"}
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </ListCard>

      {editing && (
        <DealForm
          deal={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onSave={(d) => persist(d, d.id ? "Deal updated." : "Deal created.")}
        />
      )}
      {toast}
    </>
  );
}

/* ───────────── Abandoned Carts ───────────── */

const CART_TABS = ["Abandoned carts", "Offered carts"] as const;

export function AbandonedCarts() {
  const { data: carts = [], isLoading } = useAbandonedCarts();
  const remind = useRemindCart();
  const { toast, show } = useToast();
  const [tab, setTab] = useState<(typeof CART_TABS)[number]>("Abandoned carts");
  const [query, setQuery] = useState("");
  const [minVal, setMinVal] = useState("");
  const [maxVal, setMaxVal] = useState("");
  const [inspectingId, setInspectingId] = useState<string | null>(null);
  const [offerPercent, setOfferPercent] = useState("10");
  const [offerNote, setOfferNote] = useState("Complete your AeroPartHub build today with a dedicated recovery discount.");

  const inTab = (t: (typeof CART_TABS)[number]) =>
    carts.filter((c) => (t === "Abandoned carts" ? !c.reminded : c.reminded));
  const minNum = minVal ? Number(minVal) : 0;
  const maxNum = maxVal ? Number(maxVal) : Infinity;
  const invalidRange = Boolean(minVal && maxVal && minNum > maxNum);
  const cartsRows = invalidRange
    ? []
    : inTab(tab).filter(
        (c) => matches(query, c.customer, c.email, c.items) && c.value >= minNum && c.value <= maxNum
      );
  const filteredTotal = cartsRows.reduce((s, c) => s + c.value, 0);
  const total = carts.reduce((s, c) => s + c.value, 0);

  const inspecting: AbandonedCart | undefined = carts.find((c) => c.id === inspectingId);

  if (inspecting) {
    const pct = Math.max(0, Math.min(50, Number(offerPercent) || 0));
    const discounted = Math.max(0, Math.round(inspecting.value * (1 - pct / 100)));
    return (
      <div className="za-cart-detail">
        <div className="za-detail-top">
          <Heading
            group="Marketing"
            title={`Abandoned cart · ${inspecting.customer}`}
            subtitle={`${inspecting.email} · Last active ${inspecting.lastActive}`}
          />
          <button type="button" className="za-back-link" onClick={() => setInspectingId(null)}>
            <ChevronLeft size={14} /> Back to abandoned carts
          </button>
        </div>

        <section className="za-card">
          <div className="za-card-head">
            <div>
              <h2>Cart summary</h2>
              <small>Ref {inspecting.id}</small>
            </div>
            <Status>{inspecting.reminded ? "Reminded" : "Abandoned"}</Status>
          </div>
          <div className="za-card-body">
            <div className="za-order-detail-pairs">
              <div>
                <small>Customer</small>
                <b>{inspecting.customer}</b>
              </div>
              <div>
                <small>Email</small>
                <b>{inspecting.email}</b>
              </div>
              <div>
                <small>Original cart total</small>
                <b>{formatMoney(inspecting.value)}</b>
              </div>
              <div>
                <small>Last activity</small>
                <b>{inspecting.lastActive}</b>
              </div>
              <div className="za-order-address">
                <small>Items left in cart</small>
                <b>{inspecting.items}</b>
              </div>
            </div>
          </div>
        </section>

        <section className="za-card">
          <div className="za-card-head">
            <div>
              <h2>Recovery offer</h2>
              <small>Email an incentive link directly to {inspecting.email}</small>
            </div>
          </div>
          <div className="za-card-body">
            <form
              className="za-form za-cart-offer-form"
              onSubmit={(e) => {
                e.preventDefault();
                remind.mutate(inspecting.id, {
                  onSuccess: () => {
                    show(`Recovery email sent to ${inspecting.email} (${pct}% off).`);
                    setInspectingId(null);
                  },
                });
              }}
            >
              <div className="za-field">
                <label>
                  Recovery discount (%)
                  <input
                    type="number"
                    min={0}
                    max={50}
                    value={offerPercent}
                    onChange={(e) => setOfferPercent(e.target.value)}
                  />
                </label>
              </div>
              <div className="za-field">
                <label>
                  Customer message
                  <textarea value={offerNote} onChange={(e) => setOfferNote(e.target.value)} />
                </label>
              </div>
              <div className="za-notice">
                Projected cart value after {pct}% recovery discount:{" "}
                <b>{formatMoney(discounted)}</b> (saving {formatMoney(inspecting.value - discounted)})
              </div>
              <div className="za-inline" style={{ marginTop: 12 }}>
                <PageButton primary disabled={remind.isPending}>
                  <Send size={13} />{" "}
                  {inspecting.reminded ? "Resend recovery offer" : "Send recovery offer"}
                </PageButton>
              </div>
            </form>
          </div>
        </section>
        {toast}
      </div>
    );
  }

  return (
    <>
      <Heading
        group="Marketing"
        title="Abandoned carts"
        subtitle={`${carts.length} uncompleted carts totalling ${formatMoney(total)} across web & mobile checkouts.`}
      />

      <section className="za-card za-cart-queue">
        <Tabs
          tabs={CART_TABS}
          value={tab}
          onChange={setTab}
          counts={{
            "Abandoned carts": inTab("Abandoned carts").length,
            "Offered carts": inTab("Offered carts").length,
          }}
        />

        <div className="za-card-body" style={{ paddingBottom: 4 }}>
          <div className="za-cart-filter-tools">
            <label className="za-filter-input">
              <Search size={13} color="#768295" />
              <input
                placeholder="Search customer, email, or SKU in cart..."
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </label>
            <div className="za-cart-value-filters">
              <span className="za-cart-filter-label">Cart value:</span>
              <label>
                Min (INR)
                <input
                  type="number"
                  min={0}
                  placeholder="0"
                  value={minVal}
                  onChange={(e) => setMinVal(e.target.value)}
                />
              </label>
              <span className="za-cart-range-dash">–</span>
              <label>
                Max (INR)
                <input
                  type="number"
                  min={0}
                  placeholder="Any"
                  value={maxVal}
                  onChange={(e) => setMaxVal(e.target.value)}
                />
              </label>
            </div>
            <button
              type="button"
              className="za-btn soft za-clear-cart-filters"
              disabled={!minVal && !maxVal && !query}
              onClick={() => {
                setMinVal("");
                setMaxVal("");
                setQuery("");
              }}
            >
              Clear filters
            </button>
          </div>

          <div className="za-cart-filter-summary">
            <span className={invalidRange ? "za-cart-filter-error" : ""}>
              {invalidRange
                ? "Min cart value cannot exceed max cart value."
                : `Showing ${cartsRows.length} carts · ${formatMoney(filteredTotal)}`}
            </span>
            <small>Click any row to configure a targeted discount link</small>
          </div>
        </div>

        <ListCard loading={isLoading} count={cartsRows.length}>
          <table>
            <thead>
              <tr>
                <th>Customer</th>
                <th>Items</th>
                <th>Value</th>
                <th>Last active</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {cartsRows.map((c) => (
                <tr key={c.id} className="za-clickable-row" onClick={() => setInspectingId(c.id)}>
                  <td>
                    <IconCell icon={<ShoppingCart size={14} />} title={c.customer} sub={c.email} />
                  </td>
                  <td>{c.items}</td>
                  <td>
                    <b>{formatMoney(c.value)}</b>
                  </td>
                  <td>{c.lastActive}</td>
                  <td onClick={(e) => e.stopPropagation()}>
                    <div className="za-inline">
                      <button className="za-mini" onClick={() => setInspectingId(c.id)}>
                        <Eye size={12} /> Inspect
                      </button>
                      {c.reminded ? (
                        <Status>Reminded</Status>
                      ) : (
                        <button
                          className="za-mini"
                          onClick={() =>
                            remind.mutate(c.id, {
                              onSuccess: () => show(`Reminder email sent to ${c.email}.`),
                            })
                          }
                        >
                          Send offer
                        </button>
                      )}
                    </div>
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

/* ───────────── Offer Broadcast (Email & Push ONLY) ───────────── */

export function OfferBroadcast() {
  const { data: history = [] } = useBroadcasts();
  const send = useSendBroadcast();
  const { toast, show } = useToast();
  const [channel, setChannel] = useState<BroadcastChannel>("email");
  const [audience, setAudience] = useState("All customers");
  const [subject, setSubject] = useState("");
  const [message, setMessage] = useState("");
  const [confirmOpen, setConfirmOpen] = useState(false);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!subject.trim() || !message.trim()) return show("Enter a subject and a message.");
    setConfirmOpen(true);
  };

  const confirmSend = () => {
    send.mutate(
      { channel, audience, subject: subject.trim(), message: message.trim() },
      {
        onSuccess: (r) => {
          setConfirmOpen(false);
          show(`Broadcast sent to ${r.recipients} recipient(s).`);
          setSubject("");
          setMessage("");
        },
      }
    );
  };

  return (
    <>
      <Heading
        group="Marketing"
        title="Offer broadcast"
        subtitle="Send announcements and flash offers to customers via email or mobile push notifications."
      />
      <div className="za-grid-2">
        <section className="za-card">
          <div className="za-card-head">
            <div>
              <h2>Broadcast setup</h2>
              <small>Choose delivery channel, customer segment, and copy</small>
            </div>
          </div>
          <form className="za-card-body za-form-grid" onSubmit={submit}>
            <div className="za-field">
              <label>
                Channel
                <select value={channel} onChange={(e) => setChannel(e.target.value as BroadcastChannel)}>
                  <option value="email">Email</option>
                  <option value="push">Push notification</option>
                </select>
              </label>
            </div>
            <div className="za-field">
              <label>
                Audience
                <select value={audience} onChange={(e) => setAudience(e.target.value)}>
                  <option>All customers</option>
                  <option>Business buyers</option>
                  <option>Abandoned-cart customers</option>
                </select>
              </label>
            </div>
            <div className="za-field full">
              <label>
                Subject / notification title
                <input
                  value={subject}
                  onChange={(e) => setSubject(e.target.value)}
                  placeholder="This week’s 6S LiPo & motor deals"
                />
              </label>
            </div>
            <div className="za-field full">
              <label>
                Message body
                <textarea
                  value={message}
                  onChange={(e) => setMessage(e.target.value)}
                  placeholder="Write your promotional copy…"
                />
              </label>
            </div>
            <div className="za-field full">
              <PageButton primary>
                Review &amp; send broadcast <Send size={13} />
              </PageButton>
            </div>
          </form>
        </section>

        <section className="za-card">
          <div className="za-card-head">
            <div>
              <h2>Customer preview</h2>
              <small>
                {channel === "email" ? "Email campaign" : "Mobile push alert"} · {audience}
              </small>
            </div>
          </div>
          <div className="za-card-body">
            <div className="za-email-preview-box">
              <div style={{ marginBottom: 8 }}>
                <strong>{subject || "Subject line preview appears here"}</strong>
              </div>
              <pre>{message || "Your offer announcement body will render here."}</pre>
            </div>
          </div>
        </section>
      </div>

      <section className="za-card" style={{ marginTop: 14 }}>
        <div className="za-card-head">
          <div>
            <h2>Sent broadcast log</h2>
            <small>{history.length} previous dispatch(es)</small>
          </div>
        </div>
        <div className="za-table-wrap">
          <table>
            <thead>
              <tr>
                <th>Sent</th>
                <th>Channel</th>
                <th>Audience</th>
                <th>Subject</th>
                <th>Recipients</th>
              </tr>
            </thead>
            <tbody>
              {history.map((h) => (
                <tr key={h.id}>
                  <td>{h.at}</td>
                  <td>
                    <span className="za-pill neutral">{h.channel}</span>
                  </td>
                  <td>{h.audience}</td>
                  <td>
                    <div className="za-cell-main">{h.subject}</div>
                    <div className="za-cell-sub">{h.message}</div>
                  </td>
                  <td>
                    <b>{h.recipients}</b>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {history.length === 0 && (
            <div className="za-empty">
              <Send size={20} style={{ margin: "0 auto 8px", opacity: 0.55 }} />
              <strong>No broadcasts dispatched yet</strong>
            </div>
          )}
        </div>
      </section>

      {confirmOpen && (
        <Modal title="Confirm offer broadcast" onClose={() => setConfirmOpen(false)}>
          <div className="za-detail-list" style={{ marginBottom: 14 }}>
            <div className="za-detail-item">
              <span>Channel</span>
              <b>{channel === "email" ? "Email" : "Push notification"}</b>
            </div>
            <div className="za-detail-item">
              <span>Audience</span>
              <b>{audience}</b>
            </div>
            <div className="za-detail-item full">
              <span>Subject</span>
              <b>{subject}</b>
            </div>
            <div className="za-detail-item full">
              <span>Message preview</span>
              <b>{message}</b>
            </div>
          </div>
          <div className="za-modal-actions">
            <PageButton type="button" onClick={() => setConfirmOpen(false)}>
              Cancel
            </PageButton>
            <PageButton primary disabled={send.isPending} onClick={confirmSend}>
              <Send size={13} /> Confirm &amp; send
            </PageButton>
          </div>
        </Modal>
      )}
      {toast}
    </>
  );
}
