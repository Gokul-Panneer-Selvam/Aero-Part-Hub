import type {
  AbandonedCart, AuditEntry, BroadcastInput, BroadcastRecord, Coupon, Deal, IncomingStock, ManualShipmentInput, PolicyMap, PolicyPage, StaffMember,
  AdminRole, AdminSession, CategoryEntry, Customer, Address, HeroConfig, HomeCategory, OrderSupportTicket, Product, Quote, QuoteRequestInput,
  ReplacementDraft, ReplacementRequest, StoreOrder, SubmittedOrderReview,
} from "@aeroparthub/types";

import type { AuthApi } from "./auth-api";
import type { ShopApi } from "./shop-api";
import type { AccountApi } from "./account-api";

export type PlaceOrderInput = {
  lines: { productId: number; quantity: number }[];
  total: number;
  paymentMethod: string;
  customerName: string;
  email: string;
  shippingAddress: Address;
  billingAddress: Address;
};

export type SubmitReviewInput = Omit<SubmittedOrderReview, "product"> & { productId: number | null };

/**
 * The only surface the UI talks to. `mockApi` implements it in memory today;
 * `httpApi` will implement it against the real backend.
 */
export interface ApiClient {
  /** Customer and staff sign-in, session restore and sign-out. */
  auth: AuthApi;
  /** The public storefront on the real backend: catalogue, home content, cart. */
  shop: ShopApi;
  /** The signed-in customer's profile, addresses, checkout, payments and orders on the real backend. */
  account: AccountApi;

  listProducts(): Promise<Product[]>;
  getProduct(id: number): Promise<Product | null>;

  listOrders(): Promise<StoreOrder[]>;
  placeOrder(input: PlaceOrderInput): Promise<StoreOrder>;

  listSupportTickets(): Promise<OrderSupportTicket[]>;
  raiseSupportTicket(orderId: string): Promise<OrderSupportTicket>;

  listReplacements(): Promise<ReplacementRequest[]>;
  createReplacement(orderId: string, draft: ReplacementDraft): Promise<ReplacementRequest>;

  listSubmittedReviews(): Promise<SubmittedOrderReview[]>;
  submitReview(input: SubmitReviewInput): Promise<SubmittedOrderReview>;

  listQuotes(): Promise<Quote[]>;
  submitQuote(input: QuoteRequestInput): Promise<Quote>;

  /* ── Admin ── */
  adminSignIn(email: string, password: string, role: AdminRole): Promise<AdminSession>;
  saveProduct(product: Product): Promise<Product>;
  updateStock(productId: number, stock: number, threshold?: number): Promise<Product>;
  updateOrderStatus(orderId: string, status: string): Promise<StoreOrder>;
  bookManualShipment(orderId: string, input: ManualShipmentInput): Promise<StoreOrder>;
  resendShipmentNotification(orderId: string, shipmentId?: string): Promise<StoreOrder>;
  respondToQuote(quoteId: string): Promise<Quote>;
  updateReplacementStatus(id: string, status: ReplacementRequest["status"]): Promise<ReplacementRequest>;
  resolveTicket(ticketId: string): Promise<OrderSupportTicket>;
  listCustomers(): Promise<Customer[]>;

  /* ── Admin: marketing ── */
  listCoupons(): Promise<Coupon[]>;
  saveCoupon(coupon: Omit<Coupon, "id" | "used"> & { id?: string }): Promise<Coupon>;
  listDeals(): Promise<Deal[]>;
  saveDeal(deal: Omit<Deal, "id"> & { id?: string }): Promise<Deal>;
  listAbandonedCarts(): Promise<AbandonedCart[]>;
  remindAbandonedCart(cartId: string): Promise<AbandonedCart>;
  listBroadcasts(): Promise<BroadcastRecord[]>;
  sendBroadcast(input: BroadcastInput): Promise<BroadcastRecord>;
  /* ── Admin: staff, audit, stock, settings ── */
  listStaff(): Promise<StaffMember[]>;
  saveStaff(member: Omit<StaffMember, "id"> & { id?: string }): Promise<StaffMember>;
  listAudit(): Promise<AuditEntry[]>;
  listIncomingStock(): Promise<IncomingStock[]>;
  recordIncomingStock(input: { productId: number; quantity: number; supplier: string }): Promise<IncomingStock>;
  importProducts(products: Product[]): Promise<number>;
  saveHero(config: HeroConfig): Promise<void>;
  saveHomeCategories(list: HomeCategory[]): Promise<void>;
  /** Category and sub-category descriptions (and categories added by staff). */
  listCategoryEntries(): Promise<CategoryEntry[]>;
  saveCategoryEntry(entry: Omit<CategoryEntry, "id"> & { id?: string }): Promise<CategoryEntry[]>;
  getPolicies(): Promise<PolicyMap>;
  savePolicy(key: string, policy: PolicyPage): Promise<PolicyMap>;

  getHero(): Promise<HeroConfig>;
  getHomeCategories(): Promise<HomeCategory[]>;
}

export type ApiMode = "mock" | "http";
