"use client";

import { useState, type FormEvent } from "react";
import { ArrowRight, BadgeCheck, Check, Cpu, FileText, Plus, ShieldCheck, Trash2 } from "lucide-react";
import { useProductList, useQuoteInfo, useSubmitStoreQuote } from "@aeroparthub/data";
import { useUiStore } from "@aeroparthub/store";
import { errorMessage, fieldErrors } from "@aeroparthub/utils";
import { Heading, PageButton } from "@/components/common/ui";
import { useNav } from "@/hooks/useNav";
import { routes } from "@/lib/routes";

type Line = { key: number; product: string; quantity: string; description: string };
const MAX_LINES = 20;
let lineKey = 1;
const newLine = (): Line => ({ key: lineKey++, product: "", quantity: "", description: "" });

export function QuotePage() {
  const nav = useNav();
  const showToast = useUiStore((s) => s.showToast);
  const list = useProductList({ sort: "popularity", limit: 100 });
  const products = list.data?.pages.flatMap((p) => p.items) ?? [];
  const { data: info } = useQuoteInfo();
  const submitQuote = useSubmitStoreQuote();
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [reference, setReference] = useState<string | null>(null);
  const [lines, setLines] = useState<Line[]>(() => [newLine()]);
  const setLine = (key: number, patch: Partial<Line>) => setLines((all) => all.map((l) => (l.key === key ? { ...l, ...patch } : l)));
  const lineError = (index: number, name: string) => errors[`items[${index}].${name}`] ?? (lines.length === 1 ? errors[name] : undefined);

  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const text = (name: string) => String(data.get(name) ?? "");
    submitQuote.mutate(
      {
        company: text("company"), contactName: text("contact"), phone: text("phone"), email: text("email"), gstin: text("gstin") || null,
        items: lines.map((l) => (l.product === "custom"
          ? { productId: null, customBuild: true, description: l.description.trim() || null, quantity: Number(l.quantity) }
          : { productId: l.product || null, customBuild: false, quantity: Number(l.quantity) })),
        timeline: (text("timeline") || undefined) as "within_2_weeks" | "within_1_month" | "within_3_months" | "flexible" | undefined, notes: text("notes") || undefined,
      },
      { onSuccess: (quote) => { setReference(quote.reference); setErrors({}); showToast("Your quote request is ready for the build desk."); }, onError: (e) => { setErrors(fieldErrors(e)); showToast(errorMessage(e)); } },
    );
  };

  return (
    <>
      <Heading title="Let's spec it together." subtitle="Tell our builders what you need. We’ll get back with a clear, no-pressure quote." />
      <div className="za-quote-layout">
        <section className="za-card">
          <div className="za-card-head"><h2>Request a bulk or custom-build quote</h2><span>{info?.slaText ?? "Usually replies within 1 business day"}</span></div>
          <div className="za-card-body">
            {reference ? (
              <div className="za-quote-success">
                <div className="za-success-icon"><Check size={20} /></div>
                <h2>Request received · {reference}</h2>
                <p>We’ve sent an acknowledgement to your email. A AeroPartHub builder will follow up with compatibility notes and a clear quote.</p>
                <PageButton primary onClick={() => nav.go(routes.home)}>Back to the workshop</PageButton>
              </div>
            ) : (
              <form className="za-form-grid" onSubmit={onSubmit}>
                <div className="za-field"><label>Company name</label><input name="company" required placeholder="Company or organisation" /></div>
                <div className="za-field"><label>Contact person</label><input name="contact" required placeholder="Full name" /></div>
                <div className="za-field"><label>Phone number</label><input name="phone" required type="tel" placeholder="+91" /></div>
                <div className="za-field"><label>Email address</label><input name="email" required type="email" placeholder="you@example.com" /></div>
                <div className="za-field"><label>GSTIN <span className="za-subtle">(optional)</span></label><input name="gstin" maxLength={15} placeholder="15 characters" /></div>
                <div className="za-field full za-quote-lines">
                  <label>Products or builds</label>
                  {lines.map((line, index) => (
                    <div className="za-quote-line" key={line.key}>
                      <div className="za-quote-line-fields">
                        <select aria-label={`Product ${index + 1}`} required value={line.product} onChange={(e) => setLine(line.key, { product: e.target.value })}>
                          <option value="" disabled>Select gear or custom build</option>
                          {products.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                          <option value="custom">Custom build</option>
                        </select>
                        <input aria-label={`Quantity ${index + 1}`} required type="number" min={1} max={100000} placeholder="Qty" value={line.quantity} onChange={(e) => setLine(line.key, { quantity: e.target.value })} />
                        {lines.length > 1 && <button type="button" className="za-icon-button" aria-label={`Remove product ${index + 1}`} onClick={() => setLines((all) => all.filter((l) => l.key !== line.key))}><Trash2 size={14} /></button>}
                      </div>
                      {line.product === "custom" && <input aria-label={`Describe custom build ${index + 1}`} maxLength={200} placeholder="Describe the custom build (e.g. mapping drone, 10-inch frame)" value={line.description} onChange={(e) => setLine(line.key, { description: e.target.value })} />}
                      {(lineError(index, "productId") || lineError(index, "quantity")) && <small role="alert" style={{ color: "#a0494b" }}>{lineError(index, "productId") ?? lineError(index, "quantity")}</small>}
                    </div>
                  ))}
                  <div className="za-quote-line-actions">
                    <button type="button" className="za-mini-button" disabled={lines.length >= MAX_LINES} onClick={() => setLines((all) => [...all, newLine()])}><Plus size={12} /> Add product</button>
                    <small className="za-subtle">{lines.length} {lines.length === 1 ? "product" : "products"} · {lines.reduce((n, l) => n + (Number(l.quantity) || 0), 0)} units in total</small>
                  </div>
                </div>
                <div className="za-field"><label>Delivery timeline</label>
                  <select name="timeline" required defaultValue=""><option value="" disabled>Select a timeframe</option><option value="within_2_weeks">Within 2 weeks</option><option value="within_1_month">Within 1 month</option><option value="within_3_months">Within 3 months</option><option value="flexible">Flexible</option></select>
                </div>
                <div className="za-field full"><label>Project notes</label><textarea name="notes" placeholder="Use case, compatibility questions, preferred delivery location..." /></div>
                <div className="za-field full">
                  <PageButton primary>Send quote request <ArrowRight size={14} /></PageButton>
                  <small className="za-subtle">No commitment. Your request will be shared with our quote team.</small>
                </div>
              </form>
            )}
          </div>
        </section>
        <aside>
          <div className="za-card za-quote-aside">
            <div className="za-card-head"><h2>Buying for a team?</h2></div>
            <div className="za-card-body">
              <div className="za-quote-benefit"><BadgeCheck size={16} /><span><strong>Volume pricing</strong><small>Quantity-based tiers appear on eligible gear.</small></span></div>
              <div className="za-quote-benefit"><Cpu size={16} /><span><strong>Compatibility help</strong><small>We’ll check components against your build.</small></span></div>
              <div className="za-quote-benefit"><FileText size={16} /><span><strong>GST-ready invoices</strong><small>Add a valid GSTIN at checkout.</small></span></div>
            </div>
          </div>
          <div className="za-notice" style={{ marginTop: 12 }}><ShieldCheck size={15} />A GST number tags a purchase for B2B reporting; it does not create a separate account.</div>
        </aside>
      </div>
    </>
  );
}
