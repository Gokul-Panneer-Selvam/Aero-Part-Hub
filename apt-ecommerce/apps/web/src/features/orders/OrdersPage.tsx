"use client";

import { ArrowRight, Package } from "lucide-react";
import { formatPaise } from "@aeroparthub/types";
import { useMyOrders } from "@aeroparthub/data";
import { errorMessage } from "@aeroparthub/utils";
import { Heading, LoadingBlock, PageButton, Status } from "@/components/common/ui";
import { useNav } from "@/hooks/useNav";
import { routes } from "@/lib/routes";

const STATUS_LABELS: Record<string, string> = {
  placed: "Ordered",
  processing: "Processing",
  packed: "Packed",
  shipped: "Shipped",
  delivered: "Delivered",
  cancelled: "Cancelled",
  replaced: "Replaced",
};
const statusLabel = (s: string) => STATUS_LABELS[s.toLowerCase()] ?? s.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());

export function OrdersPage() {
  const nav = useNav();
  const { data: orders = [], isLoading, error } = useMyOrders();

  return (
    <>
      <Heading title="Orders & tracking" subtitle="Your recent orders. Select an order to see its details." />
      <section className="za-card za-customer-order-list">
        <div className="za-card-head"><div><h2>Your orders</h2><small>{orders.length} {orders.length === 1 ? "order" : "orders"} · Select any order for details</small></div></div>
        {isLoading ? <LoadingBlock label="Loading your orders…" /> : error ? (
          <div className="za-order-list-empty"><Package size={25} /><strong>We could not load your orders</strong><span>{errorMessage(error)}</span><PageButton primary onClick={() => nav.go(routes.login)}>Sign in</PageButton></div>
        ) : orders.length ? (
          <div className="za-order-list" role="list">
            {orders.map((order) => (
              <button type="button" className="za-order-list-row" role="listitem" key={order.id} aria-label={`View order ${order.orderNumber}`} onClick={() => nav.go(routes.order(order.orderNumber))}>
                <span className="za-order-list-reference"><small>ORDER</small><strong>{order.orderNumber}</strong><span>{new Date(order.placedAt).toLocaleDateString("en-IN")}</span></span>
                <span className="za-order-list-item">
                  <span className="za-order-list-thumb">{order.thumbnail ? <img src={order.thumbnail} alt="" /> : <Package size={20} />}</span>
                  <span className="za-order-list-copy"><strong>{order.headline}</strong><small>{order.itemCount} {order.itemCount === 1 ? "item" : "items"}</small></span>
                </span>
                <span className="za-order-list-total"><small>ORDER TOTAL</small><strong>{formatPaise(order.totalPaise)}</strong></span>
                <span className="za-order-list-status"><Status>{statusLabel(order.status)}</Status></span>
                <ArrowRight className="za-order-list-chevron" size={16} />
              </button>
            ))}
          </div>
        ) : (
          <div className="za-order-list-empty">
            <Package size={25} /><strong>No orders yet</strong><span>Your AeroPartHub orders will appear here after checkout.</span>
            <PageButton primary onClick={() => nav.explore()}>Explore products <ArrowRight size={13} /></PageButton>
          </div>
        )}
      </section>
    </>
  );
}
