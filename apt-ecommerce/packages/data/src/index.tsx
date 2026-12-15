import { createContext, useContext, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { ApiClient, PlaceOrderInput, SubmitReviewInput } from "@aeroparthub/api-client";
import type { AdminRole, ManualShipmentInput, Product, QuoteRequestInput, ReplacementDraft, ReplacementRequest } from "@aeroparthub/types";

export { QueryClient, QueryClientProvider } from "@tanstack/react-query";

/* ───────────── Provider ───────────── */

const ApiContext = createContext<ApiClient | null>(null);

export function ApiProvider({ client, children }: { client: ApiClient; children: ReactNode }) {
  return <ApiContext.Provider value={client}>{children}</ApiContext.Provider>;
}

export function useApi(): ApiClient {
  const client = useContext(ApiContext);
  if (!client) throw new Error("useApi must be used inside <ApiProvider>");
  return client;
}

/* ───────────── Query keys ───────────── */

export const queryKeys = {
  products: ["products"] as const,
  product: (id: number) => ["products", id] as const,
  orders: ["orders"] as const,
  tickets: ["support-tickets"] as const,
  replacements: ["replacements"] as const,
  reviews: ["submitted-reviews"] as const,
  quotes: ["quotes"] as const,
  hero: ["hero"] as const,
  homeCategories: ["home-categories"] as const,
};

/* ───────────── Queries ───────────── */

const STALE = 60_000;

export function useProducts() {
  const api = useApi();
  return useQuery({ queryKey: queryKeys.products, queryFn: () => api.listProducts(), staleTime: STALE });
}

export function useProduct(id: number) {
  const api = useApi();
  return useQuery({ queryKey: queryKeys.product(id), queryFn: () => api.getProduct(id), staleTime: STALE });
}

export function useOrders() {
  const api = useApi();
  return useQuery({ queryKey: queryKeys.orders, queryFn: () => api.listOrders(), staleTime: STALE });
}

export function useSupportTickets() {
  const api = useApi();
  return useQuery({ queryKey: queryKeys.tickets, queryFn: () => api.listSupportTickets(), staleTime: STALE });
}

export function useReplacements() {
  const api = useApi();
  return useQuery({ queryKey: queryKeys.replacements, queryFn: () => api.listReplacements(), staleTime: STALE });
}

export function useSubmittedReviews() {
  const api = useApi();
  return useQuery({ queryKey: queryKeys.reviews, queryFn: () => api.listSubmittedReviews(), staleTime: STALE });
}

export function useQuotes() {
  const api = useApi();
  return useQuery({ queryKey: queryKeys.quotes, queryFn: () => api.listQuotes(), staleTime: STALE });
}

export function useHero() {
  const api = useApi();
  return useQuery({ queryKey: queryKeys.hero, queryFn: () => api.getHero(), staleTime: Infinity });
}

export function useHomeCategories() {
  const api = useApi();
  return useQuery({ queryKey: queryKeys.homeCategories, queryFn: () => api.getHomeCategories(), staleTime: Infinity });
}

/* ───────────── Mutations ───────────── */

export function usePlaceOrder() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: PlaceOrderInput) => api.placeOrder(input),
    onSuccess: () => qc.invalidateQueries({ queryKey: queryKeys.orders }),
  });
}

export function useRaiseSupportTicket() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (orderId: string) => api.raiseSupportTicket(orderId),
    onSuccess: () => qc.invalidateQueries({ queryKey: queryKeys.tickets }),
  });
}

export function useCreateReplacement() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (vars: { orderId: string; draft: ReplacementDraft }) => api.createReplacement(vars.orderId, vars.draft),
    onSuccess: () => qc.invalidateQueries({ queryKey: queryKeys.replacements }),
  });
}

export function useSubmitReview() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: SubmitReviewInput) => api.submitReview(input),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: queryKeys.reviews });
      qc.invalidateQueries({ queryKey: queryKeys.products });
    },
  });
}

export function useSubmitQuote() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: QuoteRequestInput) => api.submitQuote(input),
    onSuccess: () => qc.invalidateQueries({ queryKey: queryKeys.quotes }),
  });
}

export { useStoreCatalog, orderedBlueprints } from "./catalog";

/* ───────────── Admin ───────────── */

export function useCustomers() {
  const api = useApi();
  return useQuery({ queryKey: ["customers"], queryFn: () => api.listCustomers(), staleTime: STALE });
}

export function useAdminSignIn() {
  const api = useApi();
  return useMutation({ mutationFn: (v: { email: string; password: string; role: AdminRole }) => api.adminSignIn(v.email, v.password, v.role) });
}

export function useSaveProduct() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (product: Product) => api.saveProduct(product),
    onSuccess: () => qc.invalidateQueries({ queryKey: queryKeys.products }),
  });
}

export function useUpdateStock() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (v: { productId: number; stock: number; threshold?: number }) => api.updateStock(v.productId, v.stock, v.threshold),
    onSuccess: () => qc.invalidateQueries({ queryKey: queryKeys.products }),
  });
}

export function useUpdateOrderStatus() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (v: { orderId: string; status: string }) => api.updateOrderStatus(v.orderId, v.status),
    onSuccess: () => qc.invalidateQueries({ queryKey: queryKeys.orders }),
  });
}

export function useBookManualShipment() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (v: { orderId: string; input: ManualShipmentInput }) => api.bookManualShipment(v.orderId, v.input),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: queryKeys.orders });
      qc.invalidateQueries({ queryKey: ["admin", "audit"] });
    },
  });
}

export function useResendShipmentNotification() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (v: { orderId: string; shipmentId?: string }) => api.resendShipmentNotification(v.orderId, v.shipmentId),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: queryKeys.orders });
      qc.invalidateQueries({ queryKey: ["admin", "audit"] });
    },
  });
}

export function useRespondToQuote() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (quoteId: string) => api.respondToQuote(quoteId),
    onSuccess: () => qc.invalidateQueries({ queryKey: queryKeys.quotes }),
  });
}

export function useUpdateReplacementStatus() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (v: { id: string; status: ReplacementRequest["status"] }) => api.updateReplacementStatus(v.id, v.status),
    onSuccess: () => qc.invalidateQueries({ queryKey: queryKeys.replacements }),
  });
}

export function useResolveTicket() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (ticketId: string) => api.resolveTicket(ticketId),
    onSuccess: () => qc.invalidateQueries({ queryKey: queryKeys.tickets }),
  });
}

/* ───────────── Admin: marketing, staff, stock receipts, settings ───────────── */

import type {
  BroadcastInput, CategoryEntry, Coupon, Deal, HeroConfig, HomeCategory, PolicyPage, StaffMember,
} from "@aeroparthub/types";

const adminKeys = {
  coupons: ["admin", "coupons"] as const,
  deals: ["admin", "deals"] as const,
  carts: ["admin", "abandoned-carts"] as const,
  broadcasts: ["admin", "broadcasts"] as const,
  staff: ["admin", "staff"] as const,
  audit: ["admin", "audit"] as const,
  incoming: ["admin", "incoming-stock"] as const,
  policies: ["admin", "policies"] as const,
  categoryEntries: ["admin", "category-entries"] as const,
};

/** Every admin mutation writes an audit entry, so refresh the activity log with it. */
function useAdminMutation<TVars, TData>(fn: (api: ApiClient, vars: TVars) => Promise<TData>, invalidate: readonly (readonly unknown[])[]) {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (vars: TVars) => fn(api, vars),
    onSuccess: () => { [...invalidate, adminKeys.audit].forEach((key) => qc.invalidateQueries({ queryKey: key as unknown[] })); },
  });
}

export function useCoupons() { const api = useApi(); return useQuery({ queryKey: adminKeys.coupons, queryFn: () => api.listCoupons(), staleTime: STALE }); }
export const useSaveCoupon = () => useAdminMutation((api, c: Omit<Coupon, "id" | "used"> & { id?: string }) => api.saveCoupon(c), [adminKeys.coupons]);

export function useDeals() { const api = useApi(); return useQuery({ queryKey: adminKeys.deals, queryFn: () => api.listDeals(), staleTime: STALE }); }
export const useSaveDeal = () => useAdminMutation((api, d: Omit<Deal, "id"> & { id?: string }) => api.saveDeal(d), [adminKeys.deals]);

export function useAbandonedCarts() { const api = useApi(); return useQuery({ queryKey: adminKeys.carts, queryFn: () => api.listAbandonedCarts(), staleTime: STALE }); }
export const useRemindCart = () => useAdminMutation((api, id: string) => api.remindAbandonedCart(id), [adminKeys.carts]);

export function useBroadcasts() { const api = useApi(); return useQuery({ queryKey: adminKeys.broadcasts, queryFn: () => api.listBroadcasts(), staleTime: STALE }); }
export const useSendBroadcast = () => useAdminMutation((api, b: BroadcastInput) => api.sendBroadcast(b), [adminKeys.broadcasts]);

export function useStaff() { const api = useApi(); return useQuery({ queryKey: adminKeys.staff, queryFn: () => api.listStaff(), staleTime: STALE }); }
export const useSaveStaff = () => useAdminMutation((api, m: Omit<StaffMember, "id"> & { id?: string }) => api.saveStaff(m), [adminKeys.staff]);

export function useAudit() { const api = useApi(); return useQuery({ queryKey: adminKeys.audit, queryFn: () => api.listAudit(), staleTime: 0 }); }

export function useIncomingStock() { const api = useApi(); return useQuery({ queryKey: adminKeys.incoming, queryFn: () => api.listIncomingStock(), staleTime: STALE }); }
export const useRecordIncomingStock = () => useAdminMutation((api, v: { productId: number; quantity: number; supplier: string }) => api.recordIncomingStock(v), [adminKeys.incoming, queryKeys.products]);
export const useImportProducts = () => useAdminMutation((api, rows: Product[]) => api.importProducts(rows), [queryKeys.products]);

export const useSaveHero = () => useAdminMutation((api, c: HeroConfig) => api.saveHero(c), [queryKeys.hero]);
export const useSaveHomeCategories = () => useAdminMutation((api, l: HomeCategory[]) => api.saveHomeCategories(l), [queryKeys.homeCategories]);

export function useCategoryEntries() { const api = useApi(); return useQuery({ queryKey: adminKeys.categoryEntries, queryFn: () => api.listCategoryEntries(), staleTime: STALE }); }
export const useSaveCategoryEntry = () => useAdminMutation((api, e: Omit<CategoryEntry, "id"> & { id?: string }) => api.saveCategoryEntry(e), [adminKeys.categoryEntries]);

export function usePolicies() { const api = useApi(); return useQuery({ queryKey: adminKeys.policies, queryFn: () => api.getPolicies(), staleTime: STALE }); }
export const useSavePolicy = () => useAdminMutation((api, v: { key: string; policy: PolicyPage }) => api.savePolicy(v.key, v.policy), [adminKeys.policies]);
export * from "./shop";
export * from "./account";
export * from "./assistant";
