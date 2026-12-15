import {
  Wire, type AdminRole, type AdminSession, type ManualShipmentInput, type StoreOrder,
} from "@aeroparthub/types";
import { ApiError, createHttp, type HttpOptions, type TokenPair } from "./http-core";
import { createAuthApi } from "./auth-api";
import { createShopApi } from "./shop-api";
import { createAccountApi } from "./account-api";
import type { ApiClient } from "./types";

const ORDER_STATUS_TO_LABEL: Record<string, string> = {
  placed: "Ordered",
  processing: "Processing",
  packed: "Packed",
  shipped: "Shipped",
  delivered: "Delivered",
  cancelled: "Cancelled",
  replaced: "Replaced",
};

const ORDER_LABEL_TO_WIRE: Record<string, string> = {
  Ordered: "placed",
  Processing: "processing",
  Packed: "packed",
  Shipped: "shipped",
  Delivered: "delivered",
  Cancelled: "cancelled",
  Replaced: "replaced",
};

const toStoreOrderLabel = (status: string) => ORDER_STATUS_TO_LABEL[status.toLowerCase()] ?? status;

function mapListOrder(o: Wire.ListOrdersOutDataItem): StoreOrder {
  const courier = o.tracking?.carrierName || o.tracking?.carrier || "";
  const awb = o.tracking?.awb || "";
  return {
    id: o.orderNumber,
    customer: o.customer.fullName,
    customerEmail: o.customer.email,
    date: new Date(o.placedAt).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }),
    total: Math.round(o.totalPaise / 100),
    status: toStoreOrderLabel(o.status),
    payment: o.paymentStatus === "paid" ? "Razorpay · Paid" : `Payment ${o.paymentStatus}`,
    item: o.lines.map((l) => `${l.quantity} × ${l.name}`).join(", ") || o.headline,
    track: courier && awb ? `${courier} · ${awb}` : "Courier booking pending",
    shipment: courier && awb ? {
      courierCompany: courier,
      awb,
      trackingUrl: o.tracking?.trackingUrl ?? undefined,
      dispatchDate: o.tracking?.dispatchDate ?? undefined,
      expectedDeliveryDate: o.tracking?.expectedDeliveryDate ?? undefined,
    } : null,
  };
}

function mapDetailOrder(o: Wire.AdminOrderDetailOut): StoreOrder {
  const forward = o.shipments.find((s) => s.kind === "forward") ?? o.shipments[0];
  const courier = forward?.carrierName || forward?.carrier || "";
  const awb = forward?.awb || "";
  const latestPaid = [...o.payments].reverse().find((p) => String(p.status).toLowerCase() === "paid");
  const method = latestPaid?.method ? String(latestPaid.method) : "";
  return {
    id: o.orderNumber,
    customer: o.customer.fullName,
    customerEmail: o.customer.email,
    date: typeof o.placedAt === "string"
      ? new Date(o.placedAt).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })
      : String(o.placedAt),
    total: Math.round(o.totalPaise / 100),
    status: toStoreOrderLabel(o.status),
    payment: o.paymentStatus === "paid" ? `Razorpay${method ? ` · ${method.toUpperCase()}` : " · Paid"}` : `Payment ${o.paymentStatus}`,
    item: o.lines.map((l) => `${l.quantity} × ${l.name}`).join(", ") || o.headline,
    track: courier && awb ? `${courier} · ${awb}` : "Courier booking pending",
    shipment: forward && awb ? {
      id: forward.id,
      courierCompany: courier || "Courier",
      awb,
      trackingUrl: forward.trackingUrl ?? undefined,
      dispatchDate: typeof forward.dispatchDate === "string" ? forward.dispatchDate : undefined,
      expectedDeliveryDate: typeof forward.expectedDeliveryDate === "string" ? forward.expectedDeliveryDate : undefined,
      remarks: forward.remarks ?? undefined,
      notifiedAt: typeof forward.lastNotifiedAt === "string"
        ? new Date(forward.lastNotifiedAt).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })
        : undefined,
    } : null,
    paymentAttempts: o.payments.map((p) => ({
      method: String(p.method ?? "Razorpay"),
      status: String(p.status ?? "pending"),
      reference: String(p.id ?? ""),
      amount: Math.round(Number(p.amountPaise ?? o.totalPaise) / 100),
      at: typeof p.paidAt === "string" ? new Date(p.paidAt).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" }) : "",
    })),
  };
}

const ROLE_FROM_BACKEND: Record<string, AdminRole> = {
  owner: "Owner/Admin",
  admin: "Owner/Admin",
  inventory_manager: "Inventory Manager",
  order_manager: "Order Manager",
  support: "Support",
};

type StaffLogin = TokenPair & { user: { fullName: string; email: string; roles: string[] } };

/**
 * Real backend client — intentionally unimplemented until the API exists.
 * Implement each method with `fetch(baseUrl + path)` and parse the response with the Zod schemas in @aeroparthub/types.
 */
export function createHttpApi(baseUrl: string, options: Omit<HttpOptions, "baseUrl"> = {}): ApiClient {
  const http = createHttp({ baseUrl: baseUrl ? `${baseUrl.replace(/\/$/, "")}/api/v1` : "", ...options });
  const notReady = (method: string) => () => {
    throw new Error(`httpApi.${method} is not implemented yet (baseUrl: ${baseUrl || "unset"}). Use API mode "mock".`);
  };
  return {
    auth: createAuthApi(http),
    shop: createShopApi(http),
    account: createAccountApi(http),
    listProducts: notReady("listProducts"),
    getProduct: notReady("getProduct"),
    async listOrders() {
      const rows = await http.get<Wire.ListOrdersOutDataItem[]>("/admin/orders?limit=100");
      return rows.map(mapListOrder);
    },
    placeOrder: notReady("placeOrder"),
    listSupportTickets: notReady("listSupportTickets"),
    raiseSupportTicket: notReady("raiseSupportTicket"),
    listReplacements: notReady("listReplacements"),
    createReplacement: notReady("createReplacement"),
    listSubmittedReviews: notReady("listSubmittedReviews"),
    submitReview: notReady("submitReview"),
    listQuotes: notReady("listQuotes"),
    submitQuote: notReady("submitQuote"),
    async adminSignIn(email, password, role) {
      const login = await http.post<StaffLogin>("/auth/staff/login", { email, password });
      await http.accept(login);
      const roles = login.user.roles.map((r) => ROLE_FROM_BACKEND[r]).filter(Boolean);
      return { name: login.user.fullName, email: login.user.email, role: (roles.includes(role) ? role : roles[0] ?? role) as AdminSession["role"] };
    },
    saveProduct: notReady("saveProduct"),
    updateStock: notReady("updateStock"),
    async updateOrderStatus(orderId: string, status: string) {
      const target = ORDER_LABEL_TO_WIRE[status] ?? status.toLowerCase();
      if (target === "cancelled") {
        const detail = await http.post<Wire.AdminOrderDetailOut>(`/admin/orders/${encodeURIComponent(orderId)}/cancel`, { reason: "Cancelled by administrator" });
        return mapDetailOrder(detail);
      }
      const note = target === "delivered" ? "Marked delivered by administrator" : target === "replaced" ? "Marked replaced by administrator" : "";
      const detail = await http.post<Wire.AdminOrderDetailOut>(`/admin/orders/${encodeURIComponent(orderId)}/transitions`, { to: target, note });
      return mapDetailOrder(detail);
    },
    async bookManualShipment(orderId: string, input: ManualShipmentInput) {
      const courier = (input.courierCompany === "Other Courier" ? input.customCourierName : input.courierCompany)?.trim();
      const detail = await http.post<Wire.AdminOrderDetailOut>(`/admin/orders/${encodeURIComponent(orderId)}/shipments`, {
        carrier: courier,
        awb: input.awb.trim(),
        trackingUrl: input.trackingUrl?.trim() || null,
        dispatchDate: input.dispatchDate || null,
        expectedDeliveryDate: input.expectedDeliveryDate || null,
        remarks: input.remarks?.trim() ?? "",
        note: input.remarks?.trim() ?? "",
      });
      return mapDetailOrder(detail);
    },
    async resendShipmentNotification(orderId: string, shipmentId?: string) {
      let sid = shipmentId;
      if (!sid) {
        const current = await http.get<Wire.AdminOrderDetailOut>(`/admin/orders/${encodeURIComponent(orderId)}`);
        sid = (current.shipments.find((s) => s.kind === "forward") ?? current.shipments[0])?.id;
      }
      if (!sid) throw new ApiError(404, "SHIPMENT_NOT_FOUND", "No shipment record found for this order.");
      const detail = await http.post<Wire.AdminOrderDetailOut>(`/admin/orders/${encodeURIComponent(orderId)}/shipments/${encodeURIComponent(sid)}/resend-notification`, {});
      return mapDetailOrder(detail);
    },
    respondToQuote: notReady("respondToQuote"),
    updateReplacementStatus: notReady("updateReplacementStatus"),
    resolveTicket: notReady("resolveTicket"),
    listCustomers: notReady("listCustomers"),
    listCoupons: notReady("listCoupons"),
    saveCoupon: notReady("saveCoupon"),
    listDeals: notReady("listDeals"),
    saveDeal: notReady("saveDeal"),
    listAbandonedCarts: notReady("listAbandonedCarts"),
    remindAbandonedCart: notReady("remindAbandonedCart"),
    listBroadcasts: notReady("listBroadcasts"),
    sendBroadcast: notReady("sendBroadcast"),
    listStaff: notReady("listStaff"),
    saveStaff: notReady("saveStaff"),
    listAudit: notReady("listAudit"),
    listIncomingStock: notReady("listIncomingStock"),
    recordIncomingStock: notReady("recordIncomingStock"),
    importProducts: notReady("importProducts"),
    saveHero: notReady("saveHero"),
    saveHomeCategories: notReady("saveHomeCategories"),
    listCategoryEntries: notReady("listCategoryEntries"),
    saveCategoryEntry: notReady("saveCategoryEntry"),
    getPolicies: notReady("getPolicies"),
    savePolicy: notReady("savePolicy"),
    getHero: notReady("getHero"),
    getHomeCategories: notReady("getHomeCategories"),
  };
}
