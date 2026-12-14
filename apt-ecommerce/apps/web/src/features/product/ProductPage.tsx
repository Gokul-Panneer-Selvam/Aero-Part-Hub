"use client";

import { useState } from "react";
import { ArrowRight, BadgeCheck, ChevronRight, FileText, Heart, LifeBuoy, MapPin, RotateCcw, ShieldCheck, ShoppingCart, Star, Truck } from "lucide-react";
import { formatPaise } from "@aeroparthub/types";
import type { ProductCard as Card } from "@aeroparthub/types";
import { useAddToCart as useAddMutation, useProductDetail, useRelatedProducts, useShop } from "@aeroparthub/data";
import { useQuery } from "@tanstack/react-query";
import { useUiStore, useSavedProductsStore } from "@aeroparthub/store";
import { errorMessage } from "@aeroparthub/utils";
import { LoadingBlock, PageButton, Status } from "@/components/common/ui";
import { ProductCard, availabilityLabel, useAddToCart, useToggleWishlist } from "@/components/common/ProductCard";
import { useNav } from "@/hooks/useNav";
import { routes } from "@/lib/routes";
import { ProductGallery } from "./ProductGallery";
import { ProductInfo, type InfoTab } from "./ProductInfo";

export function ProductPage({ idOrSlug }: { idOrSlug: string }) {
  const nav = useNav();
  const shop = useShop();
  const showToast = useUiStore((s) => s.showToast);
  const addToCart = useAddToCart();
  const buyNow = useAddMutation();
  const toggleWishlist = useToggleWishlist();
  const { data: product, isLoading } = useProductDetail(idOrSlug);
  const { data: related = [] } = useRelatedProducts(idOrSlug);
  const saved = useSavedProductsStore((s) => (product ? s.items.some((p) => p.id === product.id) : false));

  const [quantity, setQuantity] = useState(1);
  const [tab, setTab] = useState<InfoTab>("details");
  const [pinEditing, setPinEditing] = useState(false);
  const [pinCode, setPinCode] = useState("");
  const [checkedPin, setCheckedPin] = useState<string | null>(null);
  const delivery = useQuery({
    queryKey: ["shop", "delivery", idOrSlug, checkedPin, quantity],
    queryFn: () => shop.checkDelivery(idOrSlug, checkedPin!, quantity),
    enabled: !!checkedPin,
  });

  if (isLoading) return <LoadingBlock label="Loading product…" />;
  if (!product) {
    return (
      <div className="za-empty">
        <strong>We couldn’t find that product.</strong>It may have been removed from the catalogue.
        <div style={{ marginTop: 15 }}><PageButton primary onClick={() => nav.explore()}>Browse all gear <ArrowRight size={13} /></PageButton></div>
      </div>
    );
  }

  const { price, availability } = product;
  const discountPercent = price.discountPercent ?? 0;
  const top = product.category.path[0] ?? product.category.name;
  const stockState = availabilityLabel(availability.state);
  const card = product as unknown as Card;
  const gstRate = price.gstRatePercent;
  const base = Math.round(price.sellingPaise / (1 + gstRate / 100));
  const gst = price.sellingPaise - base;
  const half = Math.round(gst / 2);
  const maxQty = availability.available > 0 ? availability.available : 100;
  const dlv = delivery.data;

  return (
    <>
      <nav className="za-product-breadcrumb" aria-label="Breadcrumb">
        <button onClick={() => nav.go(routes.home)}>Home</button><ChevronRight size={13} />
        <button onClick={() => nav.category(product.category.slug)}>{top}</button><ChevronRight size={13} />
        <span>{product.name}</span>
      </nav>

      <div className="za-product-detail-grid">
        <ProductGallery key={product.id} product={product} />

        <section className="za-product-detail-copy">
          <div className="za-product-badges">
            <Status>{stockState}</Status>
            {product.badges.map((b) => <span key={b} className="za-product-badge">{b}</span>)}
            {discountPercent > 0 && <span className="za-product-badge za-product-badge-discount">{discountPercent}% off</span>}
          </div>
          <div className="za-eyebrow">{product.category.name} · {product.brand.name}</div>
          <h1>{product.name}</h1>
          <div className="za-rating-line">
            <Star size={14} /><strong>{product.rating.average}</strong><span>({product.rating.count} verified reviews)</span>
            <button onClick={() => { setTab("reviews"); document.getElementById("product-information")?.scrollIntoView({ behavior: "smooth" }); }}>Read reviews</button>
          </div>
          <p className="za-product-intro" data-testid="text-product-description">{product.description || "Product description is being updated. Please review the specifications below."}</p>

          <div className="za-detail-price">
            <strong data-testid="text-product-price-including-gst">{formatPaise(price.sellingPaise)}</strong>
            {price.mrpPaise && price.mrpPaise > price.sellingPaise && <><del>{formatPaise(price.mrpPaise)}</del><span className="za-detail-discount">Save {formatPaise(price.mrpPaise - price.sellingPaise)} ({discountPercent}%)</span></>}
          </div>
          <p className="za-gst-note">Customer price includes GST · GST invoice available</p>
          <div className="za-customer-tax-breakdown" data-testid="section-customer-gst-breakdown">
            <div><span>Base price</span><strong>{formatPaise(base)}</strong></div>
            <div><span>GST total · {gstRate}%</span><strong>{formatPaise(gst)}</strong></div>
            <div className="za-customer-tax-heading">Intra-state supply</div>
            <div><span>CGST · {gstRate / 2}%</span><strong>{formatPaise(half)}</strong></div>
            <div><span>SGST · {gstRate / 2}%</span><strong>{formatPaise(gst - half)}</strong></div>
            <div className="za-customer-tax-heading">Inter-state alternative</div>
            <div><span>IGST · {gstRate}%</span><strong>{formatPaise(gst)}</strong></div>
            <p>CGST and SGST apply to intra-state supply; IGST applies to inter-state orders. The exact split is on your invoice.</p>
          </div>

          <div className="za-product-highlight-row">
            <span><ShieldCheck size={15} /><small>Manufacturer warranty</small></span>
            <span><BadgeCheck size={15} /><small>Compliance guidance</small></span>
            <span><LifeBuoy size={15} /><small>Expert support</small></span>
          </div>
          <div className="za-availability-copy">{availability.available > 0 ? `${availability.available} in stock · dispatches in 24 hours` : availability.state === "pre_order" ? "Pre-order available" : "Currently unavailable"}</div>

          <div className="za-product-purchase-row">
            <div className="za-quantity-row">
              <button className="za-qty-btn" aria-label="Decrease quantity" disabled={quantity <= 1} onClick={() => setQuantity((v) => Math.max(1, v - 1))}>−</button>
              <span>{quantity}</span>
              <button className="za-qty-btn" aria-label="Increase quantity" disabled={quantity >= maxQty} onClick={() => setQuantity((v) => Math.min(maxQty, v + 1))}>+</button>
            </div>
            <div className="za-detail-actions">
              <PageButton primary onClick={() => addToCart(product, quantity)} icon={<ShoppingCart size={15} />}>Add to Cart</PageButton>
              <PageButton onClick={() => buyNow.mutate({ productId: product.id, quantity }, { onSuccess: () => nav.go(routes.checkout), onError: (e) => showToast(errorMessage(e)) })}>Buy Now</PageButton>
            </div>
          </div>
          <div className="za-product-secondary-actions">
            <button onClick={() => toggleWishlist(card)}><Heart size={14} fill={saved ? "currentColor" : "none"} />{saved ? "Saved to Wishlist" : "Add to Wishlist"}</button>
            <button onClick={() => nav.go(routes.quotes)}><FileText size={14} />Bulk Order Quote</button>
          </div>

          <div className="za-pincode-box">
            <div className="za-delivery-heading">
              <span><Truck size={15} /><strong>Delivery information</strong></span>
              <button onClick={() => setPinEditing((e) => !e)}>{pinEditing || !checkedPin ? (pinEditing ? "Cancel" : "Check") : "Change"}</button>
            </div>
            {(pinEditing || !checkedPin) ? (
              <label>
                <input value={pinCode} onChange={(e) => setPinCode(e.target.value.replace(/\D/g, "").slice(0, 6))} placeholder="Enter delivery pincode" inputMode="numeric" />
                <button className="za-mini-button" onClick={() => { if (pinCode.length === 6) { setCheckedPin(pinCode); setPinEditing(false); } else showToast("Enter a valid 6-digit pincode."); }}>Check</button>
              </label>
            ) : (
              <div className="za-delivery-location"><MapPin size={13} /><span>Delivering to <strong>{checkedPin}</strong></span></div>
            )}
            <div className="za-delivery-estimate">
              <strong>Estimated delivery</strong>
              <span>
                {!checkedPin ? "Enter your pincode for an estimate"
                  : delivery.isLoading ? "Checking…"
                  : delivery.error ? errorMessage(delivery.error)
                  : dlv?.serviceable ? `${dlv.etaDays?.min ?? ""}–${dlv.etaDays?.max ?? ""} business days · ${dlv.freeShipping ? "free shipping" : dlv.shippingPaise != null ? formatPaise(dlv.shippingPaise) + " shipping" : ""}`
                  : "We do not deliver to this pincode yet."}
              </span>
            </div>
          </div>
        </section>
      </div>

      <section className="za-product-service-strip" aria-label="Shopping benefits">
        <div><Truck size={20} /><span><strong>Fast Dispatch</strong><small>Tracked delivery options at checkout</small></span></div>
        <div><ShieldCheck size={20} /><span><strong>Secure Payments</strong><small>Safe checkout every time</small></span></div>
        <div><RotateCcw size={20} /><span><strong>Easy Returns</strong><small>Helpful replacement support</small></span></div>
        <div><LifeBuoy size={20} /><span><strong>Expert Support</strong><small>Build advice when you need it</small></span></div>
      </section>

      <ProductInfo product={product} idOrSlug={idOrSlug} tab={tab} onTab={setTab} />

      {related.length > 0 && (
        <section className="za-product-suggestions za-related-products">
          <div className="za-product-section-heading">
            <div><div className="za-eyebrow">Parts that pair well</div><h2>Related Products</h2><p>Compatible categories and useful additions for this product.</p></div>
            <button className="za-link-button" onClick={() => nav.category(product.category.slug)}>View All <ArrowRight size={13} /></button>
          </div>
          <div className={`za-product-grid za-related-grid za-product-count-${related.length}`}>{related.map((p) => <ProductCard key={p.id} product={p} />)}</div>
        </section>
      )}
    </>
  );
}
