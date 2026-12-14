import { ApiError } from "./http-core";
import { z } from "zod";
import {
  productSchema,
  type OrderSupportTicket, type Product, type Quote, type ReplacementRequest, type StoreOrder, type SubmittedOrderReview,
} from "@aeroparthub/types";
import { allProducts, customers, HERO_CONFIG, HOME_CATEGORIES, seedOrders, seedAudit, seedQuotes, seedTickets } from "@aeroparthub/mock-data";
import { createMockAuthApi } from "./auth-api";
import type { ShopApi } from "./shop-api";
import type { AccountApi } from "./account-api";
import type { ApiClient } from "./types";
import { createAdminApi } from "./mock-admin";
import type { AuditEntry } from "@aeroparthub/types";

const delay = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));
const clone = <T,>(value: T): T => JSON.parse(JSON.stringify(value)) as T;
const todayLabel = () => new Date().toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });

/**
 * In-memory implementation of the API. State lives for the lifetime of the JS runtime
 * (a page load on web, an app session on native) so flows feel real: place an order and it shows up in Orders.
 * Every product payload is validated with the shared Zod schema — the real API must honour the same contract.
 */
export function createMockApi(latencyMs = 80): ApiClient {
  let products: Product[] = z.array(productSchema).parse(clone(allProducts));
  let orders: StoreOrder[] = clone(seedOrders);
  let tickets: OrderSupportTicket[] = clone(seedTickets);
  let replacements: ReplacementRequest[] = [];
  let reviews: SubmittedOrderReview[] = [];
  let quotes: Quote[] = clone(seedQuotes);
  let quoteCounter = 1051;

  const wait = () => delay(latencyMs);
  let hero = clone(HERO_CONFIG);
  let homeCategories = clone(HOME_CATEGORIES);
  let audit: AuditEntry[] = clone(seedAudit);
  let actor = "Admin";
  let auditCounter = 0;
  const log = (action: string, detail: string) => {
    const at = `${new Date().toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })} · ${new Date().toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" })}`;
    audit = [{ id: `au-live-${++auditCounter}`, at, actor, action, detail }, ...audit];
  };
  const adminApi = createAdminApi({
    wait,
    getProducts: () => products,
    setProducts: (next) => { products = next; },
    log,
    getHero: () => hero,
    setHero: (next) => { hero = next; },
    getHomeCategories: () => homeCategories,
    setHomeCategories: (next) => { homeCategories = next; },
  });

  return {
    auth: createMockAuthApi(),
    account: new Proxy({} as AccountApi, { get: (_t, name) => () => { throw new Error(`account.${String(name)} needs the real backend: set NEXT_PUBLIC_API_URL / EXPO_PUBLIC_API_URL.`); } }),
    shop: new Proxy({} as ShopApi, { get: (_t, name) => () => { throw new Error(`shop.${String(name)} needs the real backend: set NEXT_PUBLIC_API_URL / EXPO_PUBLIC_API_URL.`); } }),
    ...adminApi,
    async listAudit() { await wait(); return clone(audit); },
    async listProducts() { await wait(); return clone(products); },
    async getProduct(id) { await wait(); const found = products.find((p) => p.id === id); return found ? clone(found) : null; },

    async listOrders() { await wait(); return clone(orders); },
    async placeOrder(input) {
      await wait();
      const reference = `ZP-${String(Date.now()).slice(-6)}`;
      const order: StoreOrder = {
        id: reference,
        customer: input.customerName,
        date: todayLabel(),
        total: input.total,
        status: "Processing",
        payment: input.paymentMethod,
        item: input.lines
          .map((line) => `${line.quantity} × ${products.find((p) => p.id === line.productId)?.name ?? "Product"}`)
          .join(", "),
        track: "Label pending",
      };
      orders = [order, ...orders];
      return clone(order);
    },

    async listSupportTickets() { await wait(); return clone(tickets); },
    async raiseSupportTicket(orderId) {
      await wait();
      const order = orders.find((o) => o.id === orderId);
      const ticket: OrderSupportTicket = {
        id: `TKT-${String(Date.now()).slice(-6)}`,
        orderId,
        customer: order?.customer ?? "Customer",
        email: customers.find((c) => c.name === order?.customer)?.email ?? "arjun.m@example.in",
        issue: `Order support · ${orderId}`,
        status: "Open",
        time: "Just now",
      };
      tickets = [ticket, ...tickets];
      return clone(ticket);
    },

    async listReplacements() { await wait(); return clone(replacements); },
    async createReplacement(orderId, draft) {
      await wait();
      const order = orders.find((o) => o.id === orderId);
      const reference = String(Date.now()).slice(-6);
      const request: ReplacementRequest = {
        ...draft,
        id: `RR-${reference}`,
        replacementOrderId: `ZP-R-${reference}`,
        orderId,
        customer: order?.customer ?? "Customer",
        product: order?.item ?? "",
        status: "Request raised",
        submittedAt: todayLabel(),
      };
      replacements = [request, ...replacements];
      return clone(request);
    },

    async listSubmittedReviews() { await wait(); return clone(reviews); },
    async submitReview(input) {
      await wait();
      const product = input.productId === null ? null : products.find((p) => p.id === input.productId) ?? null;
      if (product) {
        const count = product.reviews + 1;
        products = products.map((p) => (p.id === product.id
          ? { ...p, reviews: count, rating: Number(((p.rating * p.reviews + input.rating) / count).toFixed(1)) }
          : p));
      }
      const review: SubmittedOrderReview = { orderId: input.orderId, itemKey: input.itemKey, productName: input.productName, rating: input.rating, comment: input.comment, product };
      reviews = [...reviews, review];
      return clone(review);
    },

    async listQuotes() { await wait(); return clone(quotes); },
    async submitQuote(input) {
      await wait();
      const quote: Quote = { ...input, id: `BQ-${quoteCounter++}`, date: "Today", status: "Needs review" };
      quotes = [quote, ...quotes];
      return clone(quote);
    },

    async adminSignIn(email, password, role) {
      await wait();
      // Demo credentials: any @aeroparthub.co address with password "admin123".
      if (!email.toLowerCase().endsWith("@aeroparthub.co") || password !== "admin123") throw new ApiError(401, "INVALID_CREDENTIALS", "Invalid staff email or password. Demo: admin@aeroparthub.co / admin123");
      const name = email.split("@")[0].replace(/[._-]+/g, " ").replace(/w/g, (c) => c.toUpperCase());
      actor = name;
      return { name, email, role };
    },
    async saveProduct(input) {
      await wait();
      const isNew = !input.id || !products.some((p) => p.id === input.id);
      const saved: Product = productSchema.parse({ ...input, id: isNew ? Math.max(0, ...products.map((p) => p.id)) + 1 : input.id });
      products = isNew ? [...products, saved] : products.map((p) => (p.id === saved.id ? saved : p));
      log(isNew ? "Added product" : "Updated product", saved.sku + " · " + saved.name);
      return clone(saved);
    },
    async updateStock(productId, stock, threshold) {
      await wait();
      const current = products.find((p) => p.id === productId);
      if (!current) throw new ApiError(404, "PRODUCT_NOT_FOUND", "Product not found");
      const next = { ...current, stock: Math.max(0, stock), ...(threshold !== undefined ? { threshold } : {}) };
      products = products.map((p) => (p.id === productId ? next : p));
      log("Updated stock", current.sku + ": " + current.stock + " → " + next.stock);
      return clone(next);
    },
    async updateOrderStatus(orderId, status) {
      await wait();
      const order = orders.find((o) => o.id === orderId);
      if (!order) throw new ApiError(404, "ORDER_NOT_FOUND", "Order not found");
      const next = { ...order, status };
      orders = orders.map((o) => (o.id === orderId ? next : o));
      log("Updated order status", orderId + " → " + status);
      return clone(next);
    },
    async respondToQuote(quoteId) {
      await wait();
      const quote = quotes.find((q) => q.id === quoteId);
      if (!quote) throw new ApiError(404, "QUOTE_NOT_FOUND", "Quote not found");
      const next = { ...quote, status: "Quote sent" };
      quotes = quotes.map((q) => (q.id === quoteId ? next : q));
      log("Sent quote", quote.id + " · " + quote.company);
      return clone(next);
    },
    async updateReplacementStatus(id, status) {
      await wait();
      const request = replacements.find((r) => r.id === id);
      if (!request) throw new ApiError(404, "REQUEST_NOT_FOUND", "Request not found");
      const next = { ...request, status };
      replacements = replacements.map((r) => (r.id === id ? next : r));
      log("Reviewed replacement", id + " → " + status);
      return clone(next);
    },
    async resolveTicket(ticketId) {
      await wait();
      const ticket = tickets.find((t) => t.id === ticketId);
      if (!ticket) throw new ApiError(404, "TICKET_NOT_FOUND", "Ticket not found");
      const next: OrderSupportTicket = { ...ticket, status: "Resolved" };
      tickets = tickets.map((t) => (t.id === ticketId ? next : t));
      log("Resolved ticket", ticketId + " · " + ticket.issue);
      return clone(next);
    },
    async listCustomers() { await wait(); return clone(customers); },

    async getHero() { await wait(); return clone(hero); },
    async getHomeCategories() { await wait(); return clone(homeCategories); },
  };
}
