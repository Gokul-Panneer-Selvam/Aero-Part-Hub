import type { AdminRole, AdminSession } from "@aeroparthub/types";
import { createHttp, type HttpOptions, type TokenPair } from "./http-core";
import { createAuthApi } from "./auth-api";
import { createShopApi } from "./shop-api";
import { createAccountApi } from "./account-api";
import type { ApiClient } from "./types";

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
    listOrders: notReady("listOrders"),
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
    updateOrderStatus: notReady("updateOrderStatus"),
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
