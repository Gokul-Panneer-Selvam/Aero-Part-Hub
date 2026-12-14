"use client";

import { useState } from "react";
import { Check, RotateCcw, ShieldCheck, Star, Truck } from "lucide-react";
import type { ProductDetail, ReviewsPage } from "@aeroparthub/types";
import { useProductReviews } from "@aeroparthub/data";
import { LoadingBlock, PageButton } from "@/components/common/ui";
import { ReviewForm } from "./ReviewForm";

export type InfoTab = "details" | "specifications" | "reviews" | "shipping";

const TABS: { id: InfoTab; label: string }[] = [
  { id: "details", label: "Product Details" },
  { id: "specifications", label: "Specifications" },
  { id: "reviews", label: "Ratings & Reviews" },
  { id: "shipping", label: "Shipping & Returns" },
];

const specText = (s: { value: string; unit?: string | null }) => (s.unit ? `${s.value} ${s.unit}` : s.value);

function Overview({ product }: { product: ProductDetail }) {
  return (
    <div className="za-product-overview">
      <div>
        <div className="za-eyebrow">Made for your workbench</div>
        <h3>Product overview</h3>
        <p data-testid="text-product-overview-description">
          {product.description || `${product.name} is built for reliable performance. Review the specifications before pairing it with other components, and contact our build desk if you need compatibility advice.`}
        </p>
        {product.useCase && <><h4>Where it is used</h4><p>{product.useCase}</p></>}
        {product.complianceNotes && <><h4>Compliance</h4><p>{product.complianceNotes}</p></>}
      </div>
      <aside>
        <div className="za-eyebrow">Key features</div>
        <div className="za-product-feature-list">
          {product.specHighlights.slice(0, 4).map((s) => (
            <div key={s.key}><Check size={14} /><span><small>{s.label}</small><strong>{specText(s)}</strong></span></div>
          ))}
        </div>
        {product.dgca.applies && (
          <div className="za-notice" style={{ marginTop: 15 }}><ShieldCheck size={15} /><span>{product.dgca.notes || "Check current DGCA guidance, airspace restrictions and local permissions before flying."}</span></div>
        )}
      </aside>
    </div>
  );
}

function Specifications({ product }: { product: ProductDetail }) {
  const rows: [string, string][] = [
    ...product.specs.map((s): [string, string] => [s.label, specText(s)]),
    ["Model / SKU", product.sku],
    ["Brand", product.brand.name],
    ["Category", product.category.name],
    ["Availability", product.availability.available > 0 ? `${product.availability.available} in stock` : "Pre-order"],
  ];
  return (
    <div className="za-product-specification-table">
      {rows.map(([label, value]) => <div className="za-product-specification-row" key={label}><span>{label}</span><strong>{value}</strong></div>)}
    </div>
  );
}

function Shipping({ product }: { product: ProductDetail }) {
  return (
    <div className="za-product-shipping-grid">
      <article><Truck size={20} /><h3>Delivery</h3><p>Tracked shipping across serviceable Indian pincodes. Delivery timing and cost are confirmed after checking your location.</p></article>
      <article><RotateCcw size={20} /><h3>Replacement support</h3><p>If an item arrives damaged or has a covered issue, you can ask for a replacement within {product.replacementWindowDays} days of delivery.</p></article>
      <article><ShieldCheck size={20} /><h3>Warranty &amp; care</h3><p>Manufacturer coverage and care guidance vary by product. Check the package documentation or contact our support team.</p></article>
    </div>
  );
}

function Reviews({ idOrSlug, product }: { idOrSlug: string; product: ProductDetail }) {
  const { data: env, isLoading } = useProductReviews(idOrSlug);
  const [writing, setWriting] = useState(false);
  if (isLoading) return <LoadingBlock label="Loading reviews…" />;
  const reviews = (env?.data ?? []) as ReviewsPage["data"];
  const summary = env?.meta["summary"] as ReviewsPage["summary"] | undefined;
  const total = summary?.count ?? product.rating.count;
  return (
    <div className="za-product-reviews-panel">
      <div className="za-review-write"><PageButton primary onClick={() => setWriting(true)}>Write a review</PageButton><small>Only for products delivered to you. Add photos or a short video if you like.</small></div>
      {writing && <ReviewForm idOrSlug={idOrSlug} productName={product.name} onClose={() => setWriting(false)} />}
      <div className="za-review-score">
        <strong>{(summary?.average ?? product.rating.average).toFixed(1)}</strong>
        <div><span className="za-review-stars">★★★★★</span><small>{total} customer reviews</small></div>
      </div>
      {summary && (
        <div className="za-rating-distribution">
          {[5, 4, 3, 2, 1].map((rating) => {
            const count = summary.distribution[String(rating)] ?? 0;
            const percent = total ? Math.round((count / total) * 100) : 0;
            return <div key={rating}><span>{rating} stars</span><i><b style={{ width: `${percent}%` }} /></i><small>{percent}%</small></div>;
          })}
        </div>
      )}
      <div className="za-review-list">
        {reviews.length === 0 && <p>No reviews yet.</p>}
        {reviews.map((review) => (
          <article className="za-review-card" key={review.id}>
            <div className="za-review-main">
              <span className="za-review-author-row">
                <span className="za-review-avatar">{review.author.initials}</span>
                <span className="za-review-author-copy"><strong>{review.author.displayName}</strong><small>{review.verifiedPurchase ? "Verified purchase" : "Customer review"} · {new Date(review.createdAt).toLocaleDateString("en-IN")}</small></span>
                <span className="za-review-rating"><Star size={12} fill="currentColor" /> {review.rating.toFixed(1)}</span>
              </span>
              <strong className="za-review-title">{review.title}</strong>
              <span className="za-review-excerpt">{review.body}</span>
              {!!review.media?.length && (
                <span className="za-review-media">
                  {review.media.map((m) => m.kind === "video"
                    ? <video key={m.id} src={m.url} controls preload="metadata" />
                    : <a key={m.id} href={m.url} target="_blank" rel="noopener noreferrer"><img src={m.url} alt="Customer photo" loading="lazy" /></a>)}
                </span>
              )}
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}

export function ProductInfo({ product, idOrSlug, tab, onTab }: { product: ProductDetail; idOrSlug: string; tab: InfoTab; onTab: (tab: InfoTab) => void }) {
  return (
    <section className="za-product-information" id="product-information">
      <div className="za-product-info-heading"><div><div className="za-eyebrow">Everything you need to know</div><h2>Product information</h2></div></div>
      <div className="za-product-info-tabs" role="tablist" aria-label="Product information">
        {TABS.map((t) => <button key={t.id} role="tab" aria-selected={tab === t.id} className={tab === t.id ? "active" : ""} onClick={() => onTab(t.id)}>{t.label}</button>)}
      </div>
      <div className="za-product-info-content" role="tabpanel">
        {tab === "specifications" && <Specifications product={product} />}
        {tab === "reviews" && <Reviews idOrSlug={idOrSlug} product={product} />}
        {tab === "shipping" && <Shipping product={product} />}
        {tab === "details" && <Overview product={product} />}
      </div>
    </section>
  );
}
