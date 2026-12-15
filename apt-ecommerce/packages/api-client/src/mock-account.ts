import type { Coupon, OrderSupportTicket, Product, StoreOrder, Wire } from "@aeroparthub/types";
import { SEED_ADDRESSES, SEED_PROFILE, seedOrders } from "@aeroparthub/mock-data";
import { productPhotoFile } from "@aeroparthub/utils";
import { ApiError, openFileLink, type FileLink } from "./http-core";
import type {
  AccountApi,
  Address,
  AddressInput,
  CheckoutPreview,
  MyOrder,
  OrderDetail,
  PaymentProof,
  PaymentResult,
  PaymentSession,
  PlacedOrder,
  Profile,
} from "./account-api";
import {
  FLAT_SHIPPING_PAISE,
  FREE_SHIPPING_THRESHOLD_PAISE,
  computeWireCart,
  okEnvelope,
} from "./mock-web-helpers";

export type MockAccountDeps = {
  wait: () => Promise<void>;
  getProducts: () => Product[];
  setProducts: (next: Product[]) => void;
  getOrders: () => StoreOrder[];
  setOrders: (next: StoreOrder[]) => void;
  getTickets: () => OrderSupportTicket[];
  setTickets: (next: OrderSupportTicket[]) => void;
  getCoupons: () => Promise<Coupon[]>;
  getCartMap: () => Map<number, number>;
  getCartCoupon: () => { code: string; discountType: "percent" | "flat"; value: number; minOrderPaise: number } | null;
  setCartCoupon: (coupon: { code: string; discountType: "percent" | "flat"; value: number; minOrderPaise: number } | null) => void;
  getCustomerIdentity: () => { id: string; name: string; email: string } | null;
};

type PaymentState = {
  paymentId: string;
  orderNumber: string;
  providerOrderId: string;
  amountPaise: number;
};

const toSlugStatus = (status: string) => (status === "Ordered" ? "placed" : status.toLowerCase().replace(/\s+/g, "_"));

function buildSeedWireOrders(products: Product[], addresses: Address[]): OrderDetail[] {
  const shippingAddr = addresses[0] ?? {
    id: "addr-1",
    recipient: "Arjun Mehta",
    phone: "+91 98765 43210",
    line1: "34/2, Indiranagar 2nd Stage",
    line2: "",
    city: "Bengaluru",
    state: "Karnataka",
    stateCode: "29",
    postalCode: "560038",
    type: "home",
    isDefault: true,
  };

  return seedOrders
    .filter((o) => o.customer === "Arjun Mehta")
    .map((o, index) => {
      const matched = products.find((p) => o.item.toLowerCase().includes(p.name.toLowerCase())) ?? products[0];
      const totalPaise = o.total * 100;
      const taxablePaise = Math.round(totalPaise / 1.18);
      const taxPaise = totalPaise - taxablePaise;
      const halfTax = Math.round(taxPaise / 2);
      const status = toSlugStatus(o.status);
      const placedAt = new Date(Date.now() - (index + 2) * 86_400_000).toISOString();
      const hasTracking = Boolean(o.shipment?.awb) || (Boolean(o.track) && !/pending|awaiting|prepared/i.test(o.track));
      const carrierName = o.shipment?.courierCompany ?? "Standard Courier";
      const awb = o.shipment?.awb ?? o.track.replace(/^DTDC\s*·\s*/i, "");

      return {
        id: `ord_mock_${o.id}`,
        orderNumber: o.id,
        kind: "standard",
        status,
        paymentStatus: "paid",
        placedAt,
        totalPaise,
        itemCount: 1,
        b2b: false,
        channel: "web",
        hasPreOrder: false,
        thumbnail: matched ? `/images/${productPhotoFile(matched)}` : null,
        headline: o.item,
        tracking: hasTracking ? { carrier: carrierName.toLowerCase(), carrierName, awb, status, trackingUrl: o.shipment?.trackingUrl ?? null, dispatchDate: o.shipment?.dispatchDate ?? null, expectedDeliveryDate: o.shipment?.expectedDeliveryDate ?? null } : null,
        invoiceNumber: `INV-${o.id}`,
        lines: [
          {
            id: `oline-${o.id}-1`,
            productId: matched ? String(matched.id) : "1",
            sku: matched?.sku ?? "AF-X5-01",
            name: o.item,
            image: matched ? `/images/${productPhotoFile(matched)}` : null,
            quantity: 1,
            unitPaise: totalPaise,
            discountPaise: 0,
            taxablePaise,
            cgstPaise: halfTax,
            sgstPaise: taxPaise - halfTax,
            igstPaise: 0,
            linePaise: totalPaise,
            preOrder: false,
          },
        ],
        supply: "intra_state",
        coupon: null,
        gstin: null,
        shippingAddress: shippingAddr as unknown as Record<string, unknown>,
        billingAddress: shippingAddr as unknown as Record<string, unknown>,
        totals: {
          subtotalPaise: totalPaise,
          discountPaise: 0,
          shippingPaise: 0,
          taxPaise,
          totalPaise,
          taxablePaise,
          cgstPaise: halfTax,
          sgstPaise: taxPaise - halfTax,
          igstPaise: 0,
        },
        paymentDeadline: null,
        payment: {
          id: `pay_${o.id}`,
          status: "paid",
          method: o.payment,
          attempt: 1,
          amountPaise: totalPaise,
          paidAt: placedAt,
        },
        cancelReason: null,
        deliveredAt: status === "delivered" ? placedAt : null,
        replacesOrderNumber: null,
        invoice: { number: `INV-${o.id}`, issuedAt: placedAt, downloadUrl: null },
        shipments: hasTracking
          ? [
              {
                id: `shp-${o.id}`,
                kind: "forward",
                carrier: carrierName.toLowerCase(),
                carrierName,
                awb,
                trackingUrl: o.shipment?.trackingUrl ?? null,
                dispatchDate: o.shipment?.dispatchDate ?? null,
                expectedDeliveryDate: o.shipment?.expectedDeliveryDate ?? null,
                status,
                createdAt: placedAt,
                events: [
                  { status: "placed", location: "Bengaluru Hub", at: placedAt, source: "system", note: "Order confirmed" },
                  { status, location: "Bengaluru Hub", at: placedAt, source: "carrier", note: o.track },
                ],
              },
            ]
          : [],
        replacementRequests: [],
        timeline: [
          { id: `ev-${o.id}-1`, to: "confirmed", at: placedAt, note: "Payment verified" },
          { id: `ev-${o.id}-2`, to: status, at: placedAt, note: hasTracking ? o.track : "Order received" },
        ],
        canCancel: status === "processing" || status === "confirmed",
      };
    });
}

export function createMockAccountApi(deps: MockAccountDeps): AccountApi {
  let profile: Profile = {
    id: "cus_mock_arjun.m@example.in",
    fullName: `${SEED_PROFILE.firstName} ${SEED_PROFILE.lastName}`.trim(),
    email: SEED_PROFILE.email,
    emailVerified: true,
    phone: SEED_PROFILE.mobile,
    alternatePhone: SEED_PROFILE.alternateContact || null,
    accountType: SEED_PROFILE.accountType,
    gstin: null,
    memberSince: "2025-04-12T00:00:00.000Z",
    hasPassword: true,
  };

  let addresses: Address[] = SEED_ADDRESSES.map((a) => ({
    id: `addr-${a.id}`,
    recipient: a.recipient,
    phone: a.phone,
    line1: a.line1,
    line2: a.line2,
    city: a.city,
    state: a.state,
    stateCode: a.state.toLowerCase() === "karnataka" ? "29" : "07",
    postalCode: a.postalCode,
    type: a.type.toLowerCase(),
    isDefault: a.isDefault,
  }));

  let marketingPrefs = { email: true, push: false };
  let wireOrders: OrderDetail[] = buildSeedWireOrders(deps.getProducts(), addresses);
  const idempotencyOrders = new Map<string, PlacedOrder>();
  const payments = new Map<string, PaymentState>();
  const previews = new Map<string, CheckoutPreview>();
  let addrCounter = 10;
  let payCounter = 1;

  const requireSignedIn = () => {
    const id = deps.getCustomerIdentity();
    if (!id) throw new ApiError(401, "UNAUTHORIZED", "Please sign in to continue.");
    if (profile.email !== id.email) {
      profile = { ...profile, id: id.id, fullName: id.name, email: id.email };
    }
    return id;
  };

  const toMyOrder = (d: OrderDetail): MyOrder => ({
    id: d.id,
    orderNumber: d.orderNumber,
    kind: d.kind,
    status: d.status,
    paymentStatus: d.paymentStatus,
    placedAt: String(d.placedAt),
    totalPaise: d.totalPaise,
    itemCount: d.itemCount,
    b2b: d.b2b,
    channel: d.channel ?? "web",
    hasPreOrder: d.hasPreOrder,
    thumbnail: d.thumbnail ?? "",
    headline: d.headline,
    tracking: d.tracking ?? null,
    invoiceNumber: d.invoiceNumber ?? null,
    lines: d.lines.map((l) => ({
      id: l.id,
      productId: l.productId,
      name: l.name,
      quantity: l.quantity,
      unitPaise: l.unitPaise,
      linePaise: l.linePaise,
    })),
  });

  return {
    async getProfile() {
      await deps.wait();
      requireSignedIn();
      return { ...profile };
    },

    async updateProfile(patch) {
      await deps.wait();
      requireSignedIn();
      profile = {
        ...profile,
        fullName: patch.fullName ?? profile.fullName,
        phone: patch.phone !== undefined ? patch.phone : profile.phone,
        alternatePhone: patch.alternatePhone !== undefined ? patch.alternatePhone : profile.alternatePhone,
      };
      return {
        ...profile,
        alternatePhone: profile.alternatePhone ?? "",
      };
    },

    async getNotificationPreferences() {
      await deps.wait();
      requireSignedIn();
      return {
        marketing: { ...marketingPrefs },
        availableChannels: { email: true, push: false },
        history: [],
        note: "Demo notification preferences are stored in memory.",
      };
    },

    async setNotificationPreferences(p) {
      await deps.wait();
      requireSignedIn();
      marketingPrefs = {
        email: p.marketingEmail ?? marketingPrefs.email,
        push: p.marketingPush ?? marketingPrefs.push,
      };
      return {
        marketing: { ...marketingPrefs },
        availableChannels: { email: true, push: false },
        history: [],
        note: "Demo notification preferences updated.",
      };
    },

    async changePassword(_currentPassword, newPassword) {
      await deps.wait();
      requireSignedIn();
      if (newPassword.length < 8) {
        throw new ApiError(422, "WEAK_PASSWORD", "Choose a password of at least 8 characters.");
      }
      return { changed: true };
    },

    async listAddresses() {
      await deps.wait();
      requireSignedIn();
      return addresses.map((a) => ({ ...a }));
    },

    async addAddress(a: AddressInput) {
      await deps.wait();
      requireSignedIn();
      const shouldDefault = a.isDefault || addresses.length === 0;
      if (shouldDefault) addresses = addresses.map((item) => ({ ...item, isDefault: false }));
      const created: Address = {
        id: `addr-${++addrCounter}`,
        recipient: a.recipient,
        phone: a.phone,
        line1: a.line1,
        line2: a.line2 ?? "",
        city: a.city,
        state: a.state,
        stateCode: a.state.toLowerCase() === "karnataka" ? "29" : "07",
        postalCode: a.postalCode,
        type: a.type ?? "home",
        isDefault: shouldDefault,
      };
      addresses = [created, ...addresses];
      return { ...created };
    },

    async updateAddress(id, patch) {
      await deps.wait();
      requireSignedIn();
      const existing = addresses.find((a) => a.id === id);
      if (!existing) throw new ApiError(404, "ADDRESS_NOT_FOUND", "Address not found");
      if (patch.isDefault) addresses = addresses.map((a) => ({ ...a, isDefault: false }));
      const updated: Address = {
        ...existing,
        ...patch,
        line2: patch.line2 ?? existing.line2,
        isDefault: patch.isDefault ?? existing.isDefault,
      };
      addresses = addresses.map((a) => (a.id === id ? updated : a));
      return { ...updated };
    },

    async deleteAddress(id) {
      await deps.wait();
      requireSignedIn();
      addresses = addresses.filter((a) => a.id !== id);
      if (addresses.length > 0 && !addresses.some((a) => a.isDefault)) {
        addresses[0] = { ...addresses[0], isDefault: true };
      }
      return { deleted: true };
    },

    async previewCheckout(input) {
      await deps.wait();
      requireSignedIn();
      const shipping = addresses.find((a) => a.id === input.shippingAddressId);
      if (!shipping) throw new ApiError(404, "ADDRESS_NOT_FOUND", "Shipping address not found.");

      const products = deps.getProducts();
      const cart = computeWireCart(deps.getCartMap(), products, deps.getCartCoupon());
      if (!cart.items.length) throw new ApiError(422, "CART_EMPTY", "Your cart is empty.");

      const serviceable = /^\d{6}$/.test(shipping.postalCode) && shipping.postalCode !== "000000";
      const intraState = shipping.state.trim().toLowerCase() === "karnataka";
      const netGoodsPaise = Math.max(0, cart.totals.subtotalPaise - cart.totals.discountPaise);
      const shippingPaise = netGoodsPaise >= FREE_SHIPPING_THRESHOLD_PAISE ? 0 : FLAT_SHIPPING_PAISE;
      const taxablePaise = Math.round(netGoodsPaise / 1.18);
      const taxPaise = netGoodsPaise - taxablePaise;
      const halfTax = Math.round(taxPaise / 2);
      const totalPaise = netGoodsPaise + shippingPaise;
      const from = new Date(Date.now() + 2 * 86_400_000).toISOString().slice(0, 10);
      const to = new Date(Date.now() + 5 * 86_400_000).toISOString().slice(0, 10);
      const previewToken = `prv_mock_${Date.now().toString(36)}`;

      const lines = cart.items.map((item) => {
        const p = products.find((prod) => String(prod.id) === item.productId);
        const gstRate = item.product?.price.gstRatePercent ?? 18;
        const itemTaxable = Math.round(item.linePaise / (1 + gstRate / 100));
        const itemTax = item.linePaise - itemTaxable;
        const itemHalf = Math.round(itemTax / 2);
        return {
          lineId: item.id,
          productId: item.productId ?? item.product?.id ?? "",
          sku: item.product?.sku ?? "",
          name: item.product?.name ?? "Product",
          image: item.product?.primaryImage ?? { id: "img", url: "/images/aeroparthub-drone-racing.webp", alt: "Product", isPrimary: true, sortOrder: 0 },
          quantity: item.quantity,
          unitPaise: item.unitPaise,
          discountPaise: 0,
          taxablePaise: itemTaxable,
          gstRatePercent: gstRate,
          cgstPaise: intraState ? itemHalf : 0,
          sgstPaise: intraState ? itemTax - itemHalf : 0,
          igstPaise: intraState ? 0 : itemTax,
          linePaise: item.linePaise,
          preOrder: !!p?.preOrder,
          expectedAvailableOn: item.expectedAvailableOn ? String(item.expectedAvailableOn) : null,
          bulkTier: null,
          hsn: p?.type === "drone" ? "8806" : p?.type === "battery" ? "8507" : "8504",
        };
      });

      const preview: CheckoutPreview = {
        lines,
        supply: intraState ? "intra_state" : "inter_state",
        subtotalPaise: cart.totals.subtotalPaise,
        discountPaise: cart.totals.discountPaise,
        shippingPaise,
        taxPaise,
        totalPaise,
        taxInclusive: true,
        gstBreakup: {
          taxablePaise,
          cgstPaise: intraState ? halfTax : 0,
          sgstPaise: intraState ? taxPaise - halfTax : 0,
          igstPaise: intraState ? 0 : taxPaise,
        },
        coupon: cart.coupon ? { code: cart.coupon.code, discountPaise: cart.coupon.discountPaise ?? 0 } : null,
        offer: null,
        shipping: {
          carrier: "Standard Courier",
          serviceable,
          free: shippingPaise === 0,
          etaDays: { min: 2, max: 5 },
          estimatedDelivery: { from, to },
          weightGrams: cart.totals.itemCount * 450,
          single_option: true,
        },
        b2b: Boolean(input.gstin?.trim()),
        hasPreOrder: cart.hasPreOrder,
        warnings: [],
        previewToken,
        expiresAt: new Date(Date.now() + 900_000).toISOString(),
      };
      previews.set(previewToken, preview);
      return preview;
    },

    async checkServiceability(postalCode: string) {
      await deps.wait();
      const clean = postalCode.trim();
      return { serviceable: /^\d{6}$/.test(clean) && clean !== "000000" };
    },

    async placeOrder(input, idempotencyKey) {
      await deps.wait();
      requireSignedIn();
      if (idempotencyKey && idempotencyOrders.has(idempotencyKey)) {
        return { order: idempotencyOrders.get(idempotencyKey)! };
      }

      const preview = previews.get(input.previewToken);
      if (!preview) throw new ApiError(412, "PREVIEW_EXPIRED", "Checkout summary expired. Please review again.");
      const shippingAddr = addresses.find((a) => a.id === input.shippingAddressId);
      const billingAddr = addresses.find((a) => a.id === (input.billingAddressId ?? input.shippingAddressId)) ?? shippingAddr;
      if (!shippingAddr || !billingAddr) throw new ApiError(404, "ADDRESS_NOT_FOUND", "Selected address not found.");

      const orderNumber = `ZP-${String(Date.now()).slice(-6)}`;
      const now = new Date().toISOString();
      const itemCount = preview.lines.reduce((s, l) => s + l.quantity, 0);

      const placed: PlacedOrder = {
        id: `ord_mock_${orderNumber}`,
        orderNumber,
        status: "pending_payment",
        paymentStatus: "pending",
        placedAt: now,
        itemCount,
        hasPreOrder: preview.hasPreOrder,
        b2b: Boolean(input.gstin?.trim()),
        supply: preview.supply,
        totals: {
          subtotalPaise: preview.subtotalPaise,
          discountPaise: preview.discountPaise,
          shippingPaise: preview.shippingPaise,
          taxPaise: preview.taxPaise,
          totalPaise: preview.totalPaise,
          taxablePaise: preview.gstBreakup.taxablePaise,
          cgstPaise: preview.gstBreakup.cgstPaise,
          sgstPaise: preview.gstBreakup.sgstPaise,
          igstPaise: preview.gstBreakup.igstPaise,
        },
        totalPaise: preview.totalPaise,
        coupon: preview.coupon?.code ?? null,
        gstin: input.gstin ?? null,
        shippingAddress: shippingAddr,
        billingAddress: billingAddr,
        paymentDeadline: new Date(Date.now() + 900_000).toISOString(),
        lines: preview.lines.map((l) => ({
          id: l.lineId,
          productId: l.productId,
          sku: l.sku,
          name: l.name,
          image: l.image.url,
          quantity: l.quantity,
          unitPaise: l.unitPaise,
          discountPaise: l.discountPaise,
          taxablePaise: l.taxablePaise,
          cgstPaise: l.cgstPaise,
          sgstPaise: l.sgstPaise,
          igstPaise: l.igstPaise,
          linePaise: l.linePaise,
          preOrder: l.preOrder,
          expectedAvailableOn: l.expectedAvailableOn,
        })),
        payment: null,
      };

      const headline =
        preview.lines.length > 1
          ? `${preview.lines[0].quantity} × ${preview.lines[0].name} + ${preview.lines.length - 1} more`
          : `${preview.lines[0]?.quantity ?? 1} × ${preview.lines[0]?.name ?? "Item"}`;

      const detail: OrderDetail = {
        ...placed,
        kind: "standard",
        channel: "web",
        thumbnail: preview.lines[0]?.image.url ?? null,
        headline,
        tracking: null,
        invoiceNumber: null,
        shippingAddress: shippingAddr as unknown as Record<string, unknown>,
        billingAddress: billingAddr as unknown as Record<string, unknown>,
        payment: { id: `pay_${orderNumber}`, status: "pending", method: "mock", attempt: 1, amountPaise: preview.totalPaise },
        cancelReason: null,
        deliveredAt: null,
        replacesOrderNumber: null,
        invoice: null,
        shipments: [],
        replacementRequests: [],
        timeline: [{ id: `ev-${orderNumber}-1`, to: "pending_payment", at: now, note: "Order created" }],
        canCancel: true,
      };

      wireOrders = [detail, ...wireOrders];
      deps.setOrders([
        {
          id: orderNumber,
          customer: profile.fullName,
          date: new Date().toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }),
          total: Math.round(preview.totalPaise / 100),
          status: "Processing",
          payment: "Mock Razorpay",
          item: headline,
          track: "Label pending",
        },
        ...deps.getOrders(),
      ]);

      // Reduce stock in shared mock catalogue.
      const products = deps.getProducts();
      deps.setProducts(
        products.map((p) => {
          const line = preview.lines.find((l) => l.productId === String(p.id));
          return line ? { ...p, stock: Math.max(0, p.stock - line.quantity) } : p;
        }),
      );

      deps.getCartMap().clear();
      deps.setCartCoupon(null);
      if (idempotencyKey) idempotencyOrders.set(idempotencyKey, placed);
      return { order: placed };
    },

    async startPayment(orderNumber: string): Promise<PaymentSession> {
      await deps.wait();
      requireSignedIn();
      const order = wireOrders.find((o) => o.orderNumber === orderNumber);
      if (!order) throw new ApiError(404, "ORDER_NOT_FOUND", "Order not found");
      const paymentId = `pay_mock_${payCounter++}`;
      const providerOrderId = `order_mock_${orderNumber}`;
      payments.set(paymentId, { paymentId, orderNumber, providerOrderId, amountPaise: order.totalPaise });
      return {
        paymentId,
        provider: "mock",
        keyId: "rzp_test_mock",
        providerOrderId,
        amountPaise: order.totalPaise,
        currency: "INR",
        attempt: 1,
        retryUntil: new Date(Date.now() + 900_000).toISOString(),
        prefill: {
          name: profile.fullName,
          email: profile.email,
          contact: profile.phone ?? "+91 98765 43210",
        },
      };
    },

    async verifyPayment(paymentId: string, proof: PaymentProof): Promise<PaymentResult> {
      await deps.wait();
      requireSignedIn();
      const state = payments.get(paymentId);
      const orderNumber = state?.orderNumber ?? proof.razorpayOrderId.replace(/^order_mock_/, "");
      const now = new Date().toISOString();

      wireOrders = wireOrders.map((o) =>
        o.orderNumber === orderNumber
          ? {
              ...o,
              status: "confirmed",
              paymentStatus: "paid",
              invoiceNumber: `INV-${o.orderNumber}`,
              invoice: { number: `INV-${o.orderNumber}`, issuedAt: now, downloadUrl: null },
              payment: {
                id: paymentId,
                status: "paid",
                method: "upi",
                attempt: 1,
                amountPaise: o.totalPaise,
                paidAt: now,
              },
              timeline: [...o.timeline, { id: `ev-${o.orderNumber}-paid`, to: "confirmed", at: now, note: "Mock payment verified" }],
            }
          : o,
      );

      const order = wireOrders.find((o) => o.orderNumber === orderNumber);
      return {
        id: paymentId,
        orderNumber,
        provider: "mock",
        providerOrderId: proof.razorpayOrderId,
        providerPaymentId: proof.razorpayPaymentId,
        status: "paid",
        method: "upi",
        amountPaise: order?.totalPaise ?? state?.amountPaise ?? 0,
        currency: "INR",
        attempt: 1,
        failureCode: "",
        failureMessage: "",
        retryUntil: null,
        createdAt: now,
        paidAt: now,
        orderStatus: "confirmed",
        orderPaymentStatus: "paid",
        outcome: "paid",
      };
    },

    async cancelPayment(orderNumber: string) {
      await deps.wait();
      requireSignedIn();
      return { orderNumber, cancelled: true };
    },

    async listOrders() {
      await deps.wait();
      requireSignedIn();
      return okEnvelope(wireOrders.map(toMyOrder), {
        pagination: { limit: 20, nextCursor: null, hasMore: false },
      });
    },

    async getOrder(orderNumber: string) {
      await deps.wait();
      requireSignedIn();
      const found = wireOrders.find((o) => o.orderNumber === orderNumber);
      if (!found) throw new ApiError(404, "ORDER_NOT_FOUND", "Order not found");
      return found;
    },

    async cancelOrder(orderNumber: string, reason: string) {
      await deps.wait();
      requireSignedIn();
      const existing = wireOrders.find((o) => o.orderNumber === orderNumber);
      if (!existing) throw new ApiError(404, "ORDER_NOT_FOUND", "Order not found");
      const now = new Date().toISOString();
      const updated: OrderDetail = {
        ...existing,
        status: "cancelled",
        canCancel: false,
        cancelReason: reason,
        timeline: [...existing.timeline, { id: `ev-${orderNumber}-cancel`, to: "cancelled", at: now, note: reason }],
      };
      wireOrders = wireOrders.map((o) => (o.orderNumber === orderNumber ? updated : o));
      deps.setOrders(deps.getOrders().map((o) => (o.id === orderNumber ? { ...o, status: "Cancelled" } : o)));
      return updated;
    },

    async raiseOrderTicket(orderNumber: string, message: string) {
      await deps.wait();
      requireSignedIn();
      const reference = `TKT-${String(Date.now()).slice(-6)}`;
      const ticket: OrderSupportTicket = {
        id: reference,
        orderId: orderNumber,
        customer: profile.fullName,
        email: profile.email,
        issue: message,
        status: "Open",
        time: "Just now",
      };
      deps.setTickets([ticket, ...deps.getTickets()]);
      return { reference };
    },

    async reorder(orderNumber: string) {
      await deps.wait();
      requireSignedIn();
      const found = wireOrders.find((o) => o.orderNumber === orderNumber);
      if (!found) throw new ApiError(404, "ORDER_NOT_FOUND", "Order not found");
      const cart = deps.getCartMap();
      for (const line of found.lines) {
        const pid = Number(line.productId);
        if (Number.isFinite(pid)) cart.set(pid, (cart.get(pid) ?? 0) + line.quantity);
      }
      return { orderNumber };
    },

    async downloadInvoice(orderNumber: string): Promise<FileLink> {
      await deps.wait();
      requireSignedIn();
      const found = wireOrders.find((o) => o.orderNumber === orderNumber);
      if (!found) throw new ApiError(404, "ORDER_NOT_FOUND", "Order not found");
      const text = [
        `AeroPartHub Tax Invoice (Mock)`,
        `Invoice: ${found.invoiceNumber ?? `INV-${found.orderNumber}`}`,
        `Order: ${found.orderNumber}`,
        `Customer: ${profile.fullName} (${profile.email})`,
        `Total: INR ${(found.totalPaise / 100).toFixed(2)}`,
        `Items:`,
        ...found.lines.map((l) => `- ${l.quantity} x ${l.name}: INR ${(l.linePaise / 100).toFixed(2)}`),
      ].join("\n");
      const url = `data:text/plain;charset=utf-8,${encodeURIComponent(text)}`;
      const link: FileLink = {
        url,
        filename: `invoice-${found.orderNumber}.txt`,
        contentType: "text/plain",
        sizeBytes: text.length,
        expiresAt: new Date(Date.now() + 300_000).toISOString(),
      };
      if (typeof document !== "undefined") openFileLink(link);
      return link;
    },
  };
}
