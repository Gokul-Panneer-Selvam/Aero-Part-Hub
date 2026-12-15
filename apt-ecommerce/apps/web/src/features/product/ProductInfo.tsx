"use client";

import { useState } from "react";
import { ArrowRight, Check, ChevronLeft, ChevronRight, Play, Plus, RotateCcw, ShieldCheck, Star, Truck, X } from "lucide-react";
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
      <article><Truck size={20} /><h3>Delivery</h3><p>Delivery in 3–5 business days across India. Shipping charges are confirmed at checkout.</p></article>
      <article><RotateCcw size={20} /><h3>Replacement support</h3><p>If an item arrives damaged or has a covered issue, you can ask for a replacement within {product.replacementWindowDays} days of delivery.</p></article>
      <article><ShieldCheck size={20} /><h3>Warranty &amp; care</h3><p>Manufacturer coverage and care guidance vary by product. Check the package documentation or contact our support team.</p></article>
    </div>
  );
}

function Reviews({ idOrSlug, product }: { idOrSlug: string; product: ProductDetail }) {
  const { data: env, isLoading } = useProductReviews(idOrSlug);
  const [writing, setWriting] = useState(false);
  const [activeReviewId, setActiveReviewId] = useState<string | null>(null);
  const [mediaIndex, setMediaIndex] = useState<number | null>(null);
  if (isLoading) return <LoadingBlock label="Loading reviews…" />;
  const reviews = (env?.data ?? []) as ReviewsPage["data"];
  const summary = env?.meta["summary"] as ReviewsPage["summary"] | undefined;
  const average = summary?.average ?? product.rating.average;
  const total = summary?.count ?? product.rating.count;
  const filledStars = Math.max(0, Math.min(5, Math.round(average)));
  const activeReview = reviews.find((review) => review.id === activeReviewId) ?? null;
  const activeMedia = activeReview?.media ?? [];
  const viewerItem = mediaIndex !== null ? activeMedia[mediaIndex] ?? null : null;

  return (
    <>
      <div className="za-product-reviews-panel">
        <div className="za-review-score">
          <strong>{average.toFixed(1)}</strong>
          <div>
            <span className="za-review-stars" aria-label={`${average.toFixed(1)} out of 5 stars`}>
              {"★".repeat(filledStars)}
              {"☆".repeat(5 - filledStars)}
            </span>
            <small>{total} customer {total === 1 ? "review" : "reviews"}</small>
          </div>
        </div>
        <div className="za-rating-distribution">
          {[5, 4, 3, 2, 1].map((rating) => {
            const count = summary?.distribution[String(rating)] ?? 0;
            const percent = total ? Math.round((count / total) * 100) : 0;
            return <div key={rating}><span>{rating} stars</span><i><b style={{ width: `${percent}%` }} /></i><small>{percent}%</small></div>;
          })}
        </div>
        <div className="za-review-list">
          <div className="za-review-write">
            <PageButton onClick={() => setWriting((v) => !v)}>
              {writing ? "Close review form" : <>Write a review <Plus size={13} /></>}
            </PageButton>
            <small>Only for products delivered to you. Add photos or a short video if you like.</small>
          </div>
          {writing && <ReviewForm idOrSlug={idOrSlug} productName={product.name} onClose={() => setWriting(false)} />}
          {reviews.length === 0 && <p className="za-review-empty">No reviews yet. Be the first verified buyer to review this part.</p>}
          {reviews.map((review) => (
            <article className="za-review-card" key={review.id}>
              <button
                type="button"
                className="za-review-main"
                onClick={() => { setMediaIndex(null); setActiveReviewId(review.id); }}
                aria-label={`Read ${review.author.displayName}'s review`}
              >
                <span className="za-review-author-row">
                  <span className="za-review-avatar">{review.author.initials}</span>
                  <span className="za-review-author-copy">
                    <strong>{review.author.displayName}</strong>
                    <small>{review.verifiedPurchase ? "Verified purchase" : "Customer review"} · {new Date(review.createdAt).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" })}</small>
                  </span>
                  <span className="za-review-rating"><Star size={12} fill="currentColor" /> {review.rating.toFixed(1)}</span>
                </span>
                {review.title && <strong className="za-review-title">{review.title}</strong>}
                <span className="za-review-excerpt">{review.body}</span>
                <span className="za-review-open">Read full review <ArrowRight size={12} /></span>
              </button>
              {!!review.media?.length && (
                <div className="za-review-photo-strip" aria-label={`${review.media.length} customer media items`}>
                  {review.media.map((m, index) => (
                    <button
                      type="button"
                      key={m.id}
                      aria-label={m.kind === "video" ? `Play customer video ${index + 1}` : `View customer photo ${index + 1}`}
                      onClick={() => { setActiveReviewId(review.id); setMediaIndex(index); }}
                    >
                      {m.kind === "video" ? (
                        <span className="za-review-video-thumb">
                          <video src={m.url} preload="metadata" muted playsInline />
                          <span className="za-review-video-play" aria-hidden="true"><Play size={14} fill="currentColor" /></span>
                        </span>
                      ) : (
                        <img src={m.url} alt="Customer photo" loading="lazy" />
                      )}
                    </button>
                  ))}
                </div>
              )}
            </article>
          ))}
        </div>
      </div>

      {activeReview && mediaIndex === null && (
        <div
          className="za-review-modal-backdrop"
          role="presentation"
          tabIndex={-1}
          ref={(el) => el?.focus()}
          onClick={() => setActiveReviewId(null)}
          onKeyDown={(event) => { if (event.key === "Escape") setActiveReviewId(null); }}
        >
          <section className="za-review-modal" role="dialog" aria-modal="true" aria-labelledby="za-review-modal-title" onClick={(event) => event.stopPropagation()}>
            <header className="za-review-modal-header">
              <div className="za-review-modal-author">
                <span className="za-review-avatar">{activeReview.author.initials}</span>
                <span>
                  <strong>{activeReview.author.displayName}</strong>
                  <small>{activeReview.verifiedPurchase ? "Verified purchase" : "Customer review"} · {new Date(activeReview.createdAt).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" })}</small>
                </span>
              </div>
              <button type="button" className="za-review-modal-close" aria-label="Close review" onClick={() => setActiveReviewId(null)}><X size={19} /></button>
            </header>
            <div className="za-review-modal-rating">
              <span className="za-review-stars">{"★".repeat(Math.round(activeReview.rating))}{"☆".repeat(5 - Math.round(activeReview.rating))}</span>
              <strong>{activeReview.rating.toFixed(1)} / 5</strong>
            </div>
            <h2 id="za-review-modal-title">{activeReview.title || "Customer review"}</h2>
            <p className="za-review-modal-body">{activeReview.body}</p>
            {!!activeMedia.length && (
              <div className="za-review-modal-photos">
                <strong>Customer photos &amp; videos</strong>
                <div>
                  {activeMedia.map((m, index) => (
                    <button
                      type="button"
                      key={m.id}
                      aria-label={m.kind === "video" ? `Play customer video ${index + 1}` : `Open customer photo ${index + 1}`}
                      onClick={() => setMediaIndex(index)}
                    >
                      {m.kind === "video" ? (
                        <span className="za-review-video-thumb">
                          <video src={m.url} preload="metadata" muted playsInline />
                          <span className="za-review-video-play" aria-hidden="true"><Play size={16} fill="currentColor" /></span>
                        </span>
                      ) : (
                        <img src={m.url} alt="Customer review photo" />
                      )}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </section>
        </div>
      )}

      {activeReview && mediaIndex !== null && viewerItem && (
        <div
          className="za-review-photo-viewer"
          role="dialog"
          aria-modal="true"
          aria-label="Customer review media viewer"
          tabIndex={-1}
          ref={(el) => el?.focus()}
          onClick={() => setMediaIndex(null)}
          onKeyDown={(event) => {
            if (event.key === "Escape") setMediaIndex(null);
            if (activeMedia.length > 1 && event.key === "ArrowLeft") setMediaIndex((i) => (i === null ? 0 : (i + activeMedia.length - 1) % activeMedia.length));
            if (activeMedia.length > 1 && event.key === "ArrowRight") setMediaIndex((i) => (i === null ? 0 : (i + 1) % activeMedia.length));
          }}
        >
          <div className="za-review-photo-viewer-top">
            <span>{activeReview.author.displayName} · {viewerItem.kind === "video" ? "Customer video" : "Customer photo"}</span>
            <button type="button" aria-label="Close media viewer" onClick={() => setMediaIndex(null)}><X size={20} /></button>
          </div>
          {activeMedia.length > 1 && (
            <button
              type="button"
              className="za-review-photo-prev"
              aria-label="Previous customer media"
              onClick={(event) => { event.stopPropagation(); setMediaIndex((i) => (i === null ? 0 : (i + activeMedia.length - 1) % activeMedia.length)); }}
            >
              <ChevronLeft size={24} />
            </button>
          )}
          {viewerItem.kind === "video" ? (
            <video className="za-review-photo-full" src={viewerItem.url} controls autoPlay playsInline onClick={(event) => event.stopPropagation()} />
          ) : (
            <img className="za-review-photo-full" src={viewerItem.url} alt={`${activeReview.author.displayName} review photo`} onClick={(event) => event.stopPropagation()} />
          )}
          {activeMedia.length > 1 && (
            <button
              type="button"
              className="za-review-photo-next"
              aria-label="Next customer media"
              onClick={(event) => { event.stopPropagation(); setMediaIndex((i) => (i === null ? 0 : (i + 1) % activeMedia.length)); }}
            >
              <ChevronRight size={24} />
            </button>
          )}
          <div className="za-review-photo-viewer-bottom">
            <span>{activeReview.title || "Customer review"}</span>
            <small>{mediaIndex + 1} / {activeMedia.length}</small>
          </div>
        </div>
      )}
    </>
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
