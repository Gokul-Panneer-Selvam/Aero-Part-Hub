"use client";

import { useState } from "react";
import { ArrowRight, LockKeyhole, ShoppingBag, Ticket } from "lucide-react";
import { formatPaise } from "@aeroparthub/types";
import { useApplyCoupon, useCart, useRemoveCartLine, useRemoveCoupon, useSetCartQuantity } from "@aeroparthub/data";
import { useUiStore } from "@aeroparthub/store";
import { errorMessage } from "@aeroparthub/utils";
import { Heading, LoadingBlock, PageButton } from "@/components/common/ui";
import { ProductVisual } from "@/components/common/ProductVisual";
import { useNav } from "@/hooks/useNav";
import { routes } from "@/lib/routes";

export function CartPage() {
  const nav = useNav();
  const showToast = useUiStore((s) => s.showToast);
  const { data: cart, isLoading, error } = useCart();
  const setQuantity = useSetCartQuantity();
  const removeLine = useRemoveCartLine();
  const applyCoupon = useApplyCoupon();
  const removeCoupon = useRemoveCoupon();
  const [couponCode, setCouponCode] = useState("");

  const lines = cart?.items ?? [];
  const totals = cart?.totals;
  const fail = (e: unknown) => showToast(errorMessage(e));

  const change = (lineId: string, quantity: number, max: number) => {
    if (quantity > max) return showToast(`Only ${max} left in stock.`);
    if (quantity <= 0) return removeLine.mutate(lineId, { onError: fail });
    setQuantity.mutate({ lineId, quantity }, { onError: fail });
  };

  return (
    <>
      <Heading
        title="Your cart"
        subtitle={`${totals?.itemCount ?? 0} ${totals?.itemCount === 1 ? "item" : "items"} ready for your workbench`}
        actions={<PageButton onClick={() => nav.explore()}>Continue shopping <ArrowRight size={13} /></PageButton>}
      />
      {isLoading ? <LoadingBlock label="Loading your cart…" /> : error ? (
        <div className="za-empty"><strong>We could not load your cart.</strong>{errorMessage(error)}</div>
      ) : lines.length && totals ? (
        <div className="za-cart-layout">
          <section className="za-card">
            <div className="za-card-head"><h2>Selected gear</h2><small>Stock is reserved at order placement</small></div>
            {cart?.warnings.map((w, i) => <p key={i} className="za-notice">{w.message}</p>)}
            {lines.map((line) => {
              const product = line.product;
              if (!product) return null;
              return (
                <div className="za-cart-line" key={line.id}>
                  <button className="za-cart-visual" onClick={() => nav.product(product.slug)}><ProductVisual product={product} /></button>
                  <div className="za-cart-line-copy">
                    <button className="za-link-button" onClick={() => nav.product(product.slug)}><strong>{product.name}</strong></button>
                    <small>{product.sku} · {line.unavailable ? "Unavailable" : line.preOrder ? "Pre-order" : `${product.availability.available} available`}</small>
                    <div className="za-quantity-controls">
                      <button aria-label="Decrease quantity" onClick={() => change(line.id, line.quantity - 1, line.maxQuantity)}>−</button>
                      <span>{line.quantity}</span>
                      <button aria-label="Increase quantity" onClick={() => change(line.id, line.quantity + 1, line.maxQuantity)}>+</button>
                      <button className="za-remove" onClick={() => removeLine.mutate(line.id, { onError: fail })}>Remove</button>
                    </div>
                  </div>
                  <strong className="za-line-price">{formatPaise(line.linePaise)}</strong>
                </div>
              );
            })}
          </section>
          <aside className="za-order-summary">
            <h3>Order summary</h3>
            <div className="za-total-row"><span>Subtotal</span><span>{formatPaise(totals.subtotalPaise)}</span></div>
            {cart?.coupon && (
              <div className="za-total-row"><span>{cart.coupon.code} discount <button className="za-remove" onClick={() => removeCoupon.mutate(undefined, { onError: fail })}>Remove</button></span><span>−{formatPaise(cart.coupon.discountPaise ?? 0)}</span></div>
            )}
            {!!totals.freeShippingRemainingPaise && <p className="za-gst-note">Add {formatPaise(totals.freeShippingRemainingPaise)} more for free shipping.</p>}
            <p className="za-gst-note">Shipping is calculated at checkout. Prices include GST.</p>
            {!cart?.coupon && (
              <div className="za-coupon-box">
                <Ticket size={15} />
                <input value={couponCode} onChange={(e) => setCouponCode(e.target.value)} placeholder="Coupon code" />
                <button disabled={!couponCode.trim()} onClick={() => applyCoupon.mutate(couponCode.trim(), { onSuccess: () => { setCouponCode(""); showToast("Coupon applied."); }, onError: fail })}>Apply</button>
              </div>
            )}
            <div className="za-total-row"><span>Total inc. GST</span><strong>{formatPaise(totals.totalPaise)}</strong></div>
            <PageButton primary onClick={() => nav.go(routes.checkout)}>Proceed to checkout <ArrowRight size={14} /></PageButton>
            <p className="za-secure-note"><LockKeyhole size={12} /> Secure payment · card details handled by Razorpay</p>
          </aside>
        </div>
      ) : (
        <div className="za-empty">
          <ShoppingBag size={26} /><strong>It&apos;s a little lonely in here.</strong>Let&apos;s find something you&apos;ll love.
          <div style={{ marginTop: 15 }}><PageButton primary onClick={() => nav.explore()}>Explore the workshop <ArrowRight size={14} /></PageButton></div>
        </div>
      )}
    </>
  );
}
