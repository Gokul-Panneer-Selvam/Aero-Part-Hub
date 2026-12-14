"use client";

import { Check, Truck } from "lucide-react";
import { useSearchParams } from "next/navigation";
import { formatPaise } from "@aeroparthub/types";
import { useMyOrder } from "@aeroparthub/data";
import { PageButton } from "@/components/common/ui";
import { useNav } from "@/hooks/useNav";
import { routes } from "@/lib/routes";

export function SuccessPage() {
  const nav = useNav();
  const orderNumber = useSearchParams().get("order") ?? undefined;
  const { data: order } = useMyOrder(orderNumber);
  const address = order?.shippingAddress as { city?: string; state?: string; postalCode?: string } | undefined;

  return (
    <div className="za-success-layout">
      <div className="za-success-mark"><Check size={26} /></div>
      <div className="za-eyebrow">Order placed</div>
      <h1>You&apos;re all set for takeoff.</h1>
      <p>Your payment was received. Your receipt and delivery updates are on their way to your email.</p>
      <section className="za-card">
        <div className="za-card-body">
          <div className="za-total-row"><span>Order number</span><strong>{order?.orderNumber ?? orderNumber ?? "—"}</strong></div>
          <div className="za-total-row"><span>Payment</span><strong>{order?.paymentStatus === "paid" ? "Confirmed" : order?.paymentStatus ?? "—"}</strong></div>
          <div className="za-total-row"><span>Delivery</span><strong>{address?.city ? `${address.city}, ${address.state} ${address.postalCode}` : "—"}</strong></div>
          <div className="za-total-row"><span>Total paid</span><strong>{order ? formatPaise(order.totalPaise) : "—"}</strong></div>
        </div>
      </section>
      <div className="za-success-actions">
        <PageButton primary onClick={() => nav.go(orderNumber ? routes.order(orderNumber) : routes.orders)}>Track your order <Truck size={14} /></PageButton>
        <PageButton onClick={() => nav.go(routes.home)}>Back to the workshop</PageButton>
      </div>
    </div>
  );
}
