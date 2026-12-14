import type { Wire } from "@aeroparthub/types";
import { newIdempotencyKey, type Http } from "./http-core";

export type Address = Wire.ListAddressesOutDataItem;
export type AddressInput = Wire.AddressIn;
export type Profile = Wire.GetMeOut;
export type MyOrder = Wire.MyOrdersOutDataItem;
export type OrderDetail = Wire.OrderDetailOut;
export type CheckoutPreview = Wire.CheckoutPreviewOut;
export type PlacedOrder = Wire.PlaceOrderOutOrder;
export type PaymentSession = Wire.CreateSessionOut;
export type PaymentResult = Wire.VerifyOut;
export type PaymentProof = Wire.VerifyIn;

/** Signed-in customer: profile, addresses, checkout, payments and orders. Every call is a real backend call. */
export function createAccountApi(http: Http) {
  const e = encodeURIComponent;
  return {
    getProfile: () => http.get<Profile>("/me"),
    updateProfile: (patch: Wire.ProfileUpdate) => http.patch<Wire.UpdateMeOut>("/me", patch),
    getNotificationPreferences: () => http.get<Wire.GetPreferencesOut>("/me/notification-preferences"),
    setNotificationPreferences: (p: Wire.PreferencesIn) => http.request<Wire.PutPreferencesOut>("/me/notification-preferences", { method: "PUT", json: p }).then((r) => r.data as Wire.PutPreferencesOut),
    changePassword: (currentPassword: string | null, newPassword: string) => http.post<unknown>("/auth/password/change", { currentPassword, newPassword }),

    listAddresses: () => http.get<Address[]>("/me/addresses"),
    addAddress: (a: AddressInput) => http.post<Address>("/me/addresses", a),
    updateAddress: (id: string, a: Partial<AddressInput>) => http.patch<Address>(`/me/addresses/${e(id)}`, a),
    deleteAddress: (id: string) => http.delete<unknown>(`/me/addresses/${e(id)}`),

    /** Prices the cart for a delivery address (totals, GST split, shipping). The `previewToken` it returns is what `placeOrder` needs. */
    previewCheckout: (input: { shippingAddressId: string; billingAddressId?: string; gstin?: string; couponCode?: string }) => http.post<CheckoutPreview>("/checkout/preview", input),
    checkServiceability: (postalCode: string) => http.post<{ serviceable: boolean }>("/checkout/serviceability", { postalCode }),
    /** One idempotency key per checkout attempt: pass the same key when retrying so a double click or a flaky network cannot make two orders. */
    placeOrder: (input: { shippingAddressId: string; billingAddressId?: string; gstin?: string; couponCode?: string; previewToken: string; notes?: string }, idempotencyKey: string = newIdempotencyKey()) =>
      http.post<{ order: PlacedOrder }>("/orders", input, { idempotencyKey }),
    startPayment: (orderNumber: string) => http.post<PaymentSession>(`/orders/${e(orderNumber)}/payments`),
    verifyPayment: (paymentId: string, proof: PaymentProof) => http.post<PaymentResult>(`/payments/${e(paymentId)}/verify`, proof),
    cancelPayment: (orderNumber: string) => http.post<unknown>(`/orders/${e(orderNumber)}/payments/cancel`),

    listOrders: (cursor?: string) => http.request<MyOrder[]>(`/me/orders${cursor ? `?cursor=${e(cursor)}` : ""}`),
    getOrder: (orderNumber: string) => http.get<OrderDetail>(`/me/orders/${e(orderNumber)}`),
    cancelOrder: (orderNumber: string, reason: string) => http.post<OrderDetail>(`/me/orders/${e(orderNumber)}/cancel`, { reason }),
    raiseOrderTicket: (orderNumber: string, message: string, category: "order_help" | "payment" | "shipping" | "replacement" | "other" = "order_help") =>
      http.post<{ reference: string }>(`/me/orders/${e(orderNumber)}/support-ticket`, { category, message }),
    reorder: (orderNumber: string) => http.post<unknown>(`/me/orders/${e(orderNumber)}/reorder`),
    /** Starts the invoice download (a signed link, valid for a few minutes). */
    downloadInvoice: (orderNumber: string) => http.download(`/me/orders/${e(orderNumber)}/invoice`),
  };
}
export type AccountApi = ReturnType<typeof createAccountApi>;
