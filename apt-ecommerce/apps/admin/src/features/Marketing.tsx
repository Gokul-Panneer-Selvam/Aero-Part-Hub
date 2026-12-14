"use client";

import { useState, type FormEvent } from "react";
import { Check, Percent, Plus, Send, ShoppingCart, Zap } from "lucide-react";
import { useAbandonedCarts, useBroadcasts, useCoupons, useDeals, useProducts, useRemindCart, useSaveCoupon, useSaveDeal, useSendBroadcast } from "@aeroparthub/data";
import type { BroadcastChannel, Coupon, Deal, DiscountKind } from "@aeroparthub/types";
import { formatMoney } from "@aeroparthub/utils";
import { useToast } from "@/lib/useToast";
import { Heading, IconCell, ListCard, Modal, PageButton, Status, matches } from "@/components/ui";

const off = (kind: DiscountKind, value: number) => (kind === "percent" ? `${value}% off` : `${formatMoney(value)} off`);

/* ───────────── Coupons ───────────── */

function CouponForm({ coupon, onClose, onSave }: { coupon: Coupon | null; onClose: () => void; onSave: (c: Omit<Coupon, "id" | "used"> & { id?: string }) => void }) {
  const [code, setCode] = useState(coupon?.code ?? "");
  const [kind, setKind] = useState<DiscountKind>(coupon?.kind ?? "percent");
  const [value, setValue] = useState(String(coupon?.value ?? 10));
  const [minOrder, setMinOrder] = useState(String(coupon?.minOrder ?? 2000));
  const [limit, setLimit] = useState(String(coupon?.usageLimit ?? 500));
  const [expires, setExpires] = useState(coupon?.expires ?? "");
  const [error, setError] = useState("");
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!code.trim() || !(Number(value) > 0) || !expires || (kind === "percent" && Number(value) > 100)) return setError("Enter a code, a valid discount value and an expiry date.");
    onSave({ id: coupon?.id, code, kind, value: Number(value), minOrder: Number(minOrder) || 0, usageLimit: Number(limit) || 0, expires, active: coupon?.active ?? true });
  };
  return (
    <Modal title={coupon ? "Edit coupon" : "Create coupon code"} onClose={onClose}>
      <form className="za-form-grid" onSubmit={submit}>
        <div className="za-field"><label>Coupon code</label><input value={code} onChange={(e) => setCode(e.target.value)} placeholder="BUILD10" disabled={!!coupon} /></div>
        <div className="za-field"><label>Discount</label><select value={kind} onChange={(e) => setKind(e.target.value as DiscountKind)}><option value="percent">Percentage off</option><option value="flat">Flat amount</option></select></div>
        <div className="za-field"><label>Value</label><input type="number" min={1} value={value} onChange={(e) => setValue(e.target.value)} /></div>
        <div className="za-field"><label>Minimum order (₹)</label><input type="number" min={0} value={minOrder} onChange={(e) => setMinOrder(e.target.value)} /></div>
        <div className="za-field"><label>Usage limit</label><input type="number" min={0} value={limit} onChange={(e) => setLimit(e.target.value)} /></div>
        <div className="za-field"><label>Expiry date</label><input type="date" value={expires} onChange={(e) => setExpires(e.target.value)} /></div>
        {error && <div className="za-notice full" role="alert" style={{ color: "#a0494b" }}>{error}</div>}
        <PageButton primary>{coupon ? "Save coupon" : "Create coupon"} <Check size={13} /></PageButton>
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
  const persist = (c: Omit<Coupon, "id" | "used"> & { id?: string }, message: string) => save.mutate(c, { onSuccess: () => { setEditing(null); show(message); }, onError: (e) => show(e.message) });
  return (
    <>
      <Heading title="Coupons" subtitle="Discount codes customers can apply in the cart." actions={<PageButton primary onClick={() => setEditing("new")}><Plus size={13} /> Create coupon</PageButton>} />
      <ListCard query={query} onQuery={setQuery} count={couponsRows.length} loading={isLoading}><table>
          <thead><tr><th>Code</th><th>Discount</th><th>Min. order</th><th>Used</th><th>Expires</th><th>Status</th><th>Actions</th></tr></thead>
          <tbody>{couponsRows.map((c) => (
            <tr key={c.id}><td><IconCell icon={<Percent size={14} />} title={c.code} /></td><td>{off(c.kind, c.value)}</td><td>{formatMoney(c.minOrder)}</td><td>{c.used} / {c.usageLimit}</td><td>{c.expires}</td><td><Status>{c.active ? "Active" : "Inactive"}</Status></td>
              <td><div className="za-inline-actions"><button className="adm-mini" onClick={() => setEditing(c)}>Edit</button><button className="adm-mini" onClick={() => persist({ ...c, active: !c.active }, `${c.code} ${c.active ? "deactivated" : "activated"}.`)}>{c.active ? "Deactivate" : "Activate"}</button></div></td></tr>
          ))}</tbody>
        </table></ListCard>
      {editing && <CouponForm coupon={editing === "new" ? null : editing} onClose={() => setEditing(null)} onSave={(c) => persist(c, c.id ? "Coupon updated." : "Coupon created.")} />}
      {toast}
    </>
  );
}

/* ───────────── Deals ───────────── */

function DealForm({ deal, onClose, onSave }: { deal: Deal | null; onClose: () => void; onSave: (d: Omit<Deal, "id"> & { id?: string }) => void }) {
  const { data: products = [] } = useProducts();
  const [name, setName] = useState(deal?.name ?? "");
  const [productId, setProductId] = useState(deal?.productId ?? 0);
  const [kind, setKind] = useState<DiscountKind>(deal?.kind ?? "percent");
  const [value, setValue] = useState(String(deal?.value ?? 15));
  const [starts, setStarts] = useState(deal?.starts ?? "");
  const [ends, setEnds] = useState(deal?.ends ?? "");
  const [error, setError] = useState("");
  const submit = (event: FormEvent) => {
    event.preventDefault();
    const pid = productId || products[0]?.id;
    if (!name.trim() || !pid || !(Number(value) > 0) || !starts || !ends || ends < starts) return setError("Enter a name, product, discount and a valid date range.");
    onSave({ id: deal?.id, name: name.trim(), productId: pid, kind, value: Number(value), starts, ends, active: deal?.active ?? true });
  };
  return (
    <Modal title={deal ? "Edit deal" : "New deal"} onClose={onClose}>
      <form className="za-form-grid" onSubmit={submit}>
        <div className="za-field full"><label>Promotion name</label><input value={name} onChange={(e) => setName(e.target.value)} placeholder="Today’s Deal" /></div>
        <div className="za-field full"><label>Featured product</label><select value={productId || products[0]?.id || 0} onChange={(e) => setProductId(Number(e.target.value))}>{products.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select></div>
        <div className="za-field"><label>Discount type</label><select value={kind} onChange={(e) => setKind(e.target.value as DiscountKind)}><option value="percent">Percentage</option><option value="flat">Flat amount</option></select></div>
        <div className="za-field"><label>Discount value</label><input type="number" min={1} value={value} onChange={(e) => setValue(e.target.value)} /></div>
        <div className="za-field"><label>Starts</label><input type="date" value={starts} onChange={(e) => setStarts(e.target.value)} /></div>
        <div className="za-field"><label>Ends</label><input type="date" value={ends} onChange={(e) => setEnds(e.target.value)} /></div>
        {error && <div className="za-notice full" role="alert" style={{ color: "#a0494b" }}>{error}</div>}
        <PageButton primary>{deal ? "Save deal" : "Create deal"} <Check size={13} /></PageButton>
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
  const dealsRows = deals.filter((d) => matches(query, d.name, products.find((p) => p.id === d.productId)?.name));
  const persist = (d: Omit<Deal, "id"> & { id?: string }, message: string) => save.mutate(d, { onSuccess: () => { setEditing(null); show(message); } });
  return (
    <>
      <Heading title="Deals" subtitle="Time-boxed offers on featured products." actions={<PageButton primary onClick={() => setEditing("new")}><Plus size={13} /> New deal</PageButton>} />
      <ListCard query={query} onQuery={setQuery} count={dealsRows.length} loading={isLoading}><table>
          <thead><tr><th>Deal</th><th>Product</th><th>Discount</th><th>Runs</th><th>Status</th><th>Actions</th></tr></thead>
          <tbody>{dealsRows.map((d) => (
            <tr key={d.id}><td><IconCell icon={<Zap size={14} />} title={d.name} /></td><td>{products.find((p) => p.id === d.productId)?.name ?? `#${d.productId}`}</td><td>{off(d.kind, d.value)}</td><td>{d.starts} → {d.ends}</td><td><Status>{d.active ? "Active" : "Inactive"}</Status></td>
              <td><div className="za-inline-actions"><button className="adm-mini" onClick={() => setEditing(d)}>Edit</button><button className="adm-mini" onClick={() => persist({ ...d, active: !d.active }, `${d.name} ${d.active ? "paused" : "activated"}.`)}>{d.active ? "Pause" : "Activate"}</button></div></td></tr>
          ))}</tbody>
        </table></ListCard>
      {editing && <DealForm deal={editing === "new" ? null : editing} onClose={() => setEditing(null)} onSave={(d) => persist(d, d.id ? "Deal updated." : "Deal created.")} />}
      {toast}
    </>
  );
}

/* ───────────── Abandoned carts ───────────── */

export function AbandonedCarts() {
  const { data: carts = [], isLoading } = useAbandonedCarts();
  const remind = useRemindCart();
  const { toast, show } = useToast();
  const [query, setQuery] = useState("");
  const cartsRows = carts.filter((c) => matches(query, c.customer, c.email));
  const total = carts.reduce((s, c) => s + c.value, 0);
  return (
    <>
      <Heading title="Abandoned carts" subtitle={`${carts.length} carts worth ${formatMoney(total)} were left behind.`} />
      <ListCard query={query} onQuery={setQuery} count={cartsRows.length} loading={isLoading}><table>
          <thead><tr><th>Customer</th><th>Items</th><th>Value</th><th>Last active</th><th>Action</th></tr></thead>
          <tbody>{cartsRows.map((c) => (
            <tr key={c.id}><td><IconCell icon={<ShoppingCart size={14} />} title={c.customer} sub={c.email} /></td><td>{c.items}</td><td>{formatMoney(c.value)}</td><td>{c.lastActive}</td>
              <td>{c.reminded ? <Status>Reminded</Status> : <button className="adm-mini" onClick={() => remind.mutate(c.id, { onSuccess: () => show(`Reminder sent to ${c.email}.`) })}>Send reminder</button>}</td></tr>
          ))}</tbody>
        </table></ListCard>
      {toast}
    </>
  );
}

/* ───────────── Offer broadcast ───────────── */

export function OfferBroadcast() {
  const { data: history = [] } = useBroadcasts();
  const send = useSendBroadcast();
  const { toast, show } = useToast();
  const [channel, setChannel] = useState<BroadcastChannel>("email");
  const [audience, setAudience] = useState("All customers");
  const [subject, setSubject] = useState("");
  const [message, setMessage] = useState("");
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!subject.trim() || !message.trim()) return show("Add a subject and a message.");
    send.mutate({ channel, audience, subject: subject.trim(), message: message.trim() }, { onSuccess: (r) => { show(`Broadcast sent to ${r.recipients} recipient(s).`); setSubject(""); setMessage(""); } });
  };
  return (
    <>
      <Heading title="Offer broadcast" subtitle="Send an offer to customers by email, WhatsApp or push notification." />
      <div className="adm-grid-2 adm-broadcast">
      <section className="adm-card"><div className="adm-card-head"><div><h2>Broadcast setup</h2><small>Choose an offer, channel and audience before sending.</small></div></div>
        <form className="za-card-body za-form-grid" onSubmit={submit}>
          <div className="za-field"><label>Channel</label><select value={channel} onChange={(e) => setChannel(e.target.value as BroadcastChannel)}><option value="email">Email</option><option value="whatsapp">WhatsApp</option><option value="push">Push notification</option></select></div>
          <div className="za-field"><label>Audience</label><select value={audience} onChange={(e) => setAudience(e.target.value)}><option>All customers</option><option>Business buyers</option><option>Abandoned-cart customers</option></select></div>
          <div className="za-field full"><label>Subject</label><input value={subject} onChange={(e) => setSubject(e.target.value)} placeholder="This week’s battery deals" /></div>
          <div className="za-field full"><label>Message</label><textarea value={message} onChange={(e) => setMessage(e.target.value)} placeholder="Write the offer…" /></div>
          <div className="za-field full"><PageButton primary>Send broadcast <Send size={13} /></PageButton></div>
        </form>
      </section>
        <section className="adm-card"><div className="adm-card-head"><div><h2>Message preview</h2><small>{channel === "email" ? "Email" : channel === "whatsapp" ? "WhatsApp" : "Push"} · {audience}</small></div></div><div className="adm-card-body adm-preview"><b>{subject || "Subject appears here"}</b><p>{message || "Your offer message appears here as customers will see it."}</p></div></section>
      </div>
      <section className="adm-card adm-table-card">
        <div className="adm-card-head"><h2>History</h2><small>{history.length} sent</small></div>
        <div className="adm-table-wrap"><table>
          <thead><tr><th>Sent</th><th>Channel</th><th>Audience</th><th>Subject</th><th>Recipients</th></tr></thead>
          <tbody>{history.map((h) => <tr key={h.id}><td>{h.at}</td><td>{h.channel}</td><td>{h.audience}</td><td><strong>{h.subject}</strong><small className="za-cell-sub">{h.message}</small></td><td>{h.recipients}</td></tr>)}</tbody>
        </table>{history.length === 0 && <div className="za-empty-state"><Send size={20} /><strong>No broadcasts yet</strong></div>}</div>
      </section>
      {toast}
    </>
  );
}
