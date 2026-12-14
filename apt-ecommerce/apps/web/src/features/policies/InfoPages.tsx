"use client";

import { useState } from "react";
import { ArrowRight, LifeBuoy, Mail } from "lucide-react";
import { usePublicPolicies, usePublicPolicy, useStoreConfig } from "@aeroparthub/data";
import { Heading, LoadingBlock, PageButton } from "@/components/common/ui";
import { useNav } from "@/hooks/useNav";
import { routes } from "@/lib/routes";

export function ContactPage() {
  const nav = useNav();
  const SALES_EMAIL = useStoreConfig().data?.salesEmail ?? "";
  return (
    <>
      <Heading title="Contact AeroPartHub" subtitle="For sales enquiries, product availability, or business orders, contact our sales team." />
      <section className="za-card za-customer-support-contact">
        <span className="za-customer-support-icon"><Mail size={22} /></span>
        <div>
          <div className="za-eyebrow">Sales team</div><h2>We’re ready to help.</h2>
          <p>Share what you’re looking for and our sales team will get back to you. For an order issue, use Help &amp; support so we can connect your request to the right order.</p>
          <a href={`mailto:${SALES_EMAIL}`}>{SALES_EMAIL}</a>
        </div>
        <PageButton primary onClick={() => nav.go(routes.quotes)}>Request a business quote <ArrowRight size={13} /></PageButton>
      </section>
      <div className="za-notice" style={{ marginTop: 12 }}>
        <LifeBuoy size={14} /><span>Need help with an existing order? <button type="button" className="za-inline-text-button" onClick={() => nav.go(routes.support)}>Visit Help &amp; support</button></span>
      </div>
    </>
  );
}

export function SupportPage() {
  const nav = useNav();
  const SUPPORT_EMAIL = useStoreConfig().data?.supportEmail ?? "";
  return (
    <>
      <Heading title="Contact AeroPartHub support" subtitle="Need a person? Reach the support team directly, or raise order-specific help from your order details." />
      <section className="za-card za-customer-support-contact">
        <span className="za-customer-support-icon"><LifeBuoy size={22} /></span>
        <div>
          <div className="za-eyebrow">AeroPartHub support</div><h2>We’re here to help.</h2>
          <p>For order questions, open Orders &amp; tracking and choose <strong>Contact order support</strong>. Our team will create a ticket and call you shortly.</p>
          <a href={`mailto:${SUPPORT_EMAIL}`}>{SUPPORT_EMAIL}</a>
        </div>
        <PageButton primary onClick={() => nav.go(routes.orders)}>Go to your orders <ArrowRight size={13} /></PageButton>
      </section>
    </>
  );
}

export function PoliciesPage() {
  const nav = useNav();
  const { data: list = [], isLoading } = usePublicPolicies();
  const [chosen, setChosen] = useState<string | undefined>();
  const active = chosen ?? list[0]?.slug;
  const { data: policy, isLoading: loadingPolicy } = usePublicPolicy(active);
  return (
    <>
      <Heading title="Policies & compliance" subtitle="Clear guidance for responsible flying, privacy, delivery, and replacements." />
      {isLoading ? <LoadingBlock label="Loading policies…" /> : (
        <div className="za-order-tabs">
          {list.map((p) => <button key={p.slug} className={p.slug === active ? "active" : ""} onClick={() => setChosen(p.slug)}>{p.title}</button>)}
        </div>
      )}
      {loadingPolicy ? <LoadingBlock label="Loading…" /> : policy && (
        <section className="za-policy-card">
          <div className="za-eyebrow">AeroPartHub guide</div>
          <h1>{policy.title}</h1>
          <div className="za-policy-details">{policy.body.split(/\n{2,}/).map((para, index) => <div key={index}><span>{String(index + 1).padStart(2, "0")}</span><p>{para}</p></div>)}</div>
          {policy.facts.length > 0 && <div className="za-policy-details">{policy.facts.map((f) => <div key={f.label}><span>{f.label}</span><p>{f.value}</p></div>)}</div>}
          <div className="za-policy-meta"><span>Last updated · {new Date(policy.lastUpdated).toLocaleDateString("en-IN", { dateStyle: "long" })}</span><span>Version {policy.version}</span></div>
        </section>
      )}
      <section className="za-card" style={{ marginTop: 14 }}>
        <div className="za-card-head"><h2>Need help understanding a policy?</h2><LifeBuoy size={15} /></div>
        <div className="za-card-body">
          <p className="za-subtle">Our support team can clarify the store process. For legal or regulatory requirements, always consult the latest official guidance.</p>
          <PageButton primary onClick={() => nav.go(routes.assistant)}>Ask the product guide <ArrowRight size={13} /></PageButton>
        </div>
      </section>
    </>
  );
}
