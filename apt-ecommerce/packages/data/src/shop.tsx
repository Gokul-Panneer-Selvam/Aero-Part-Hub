import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { Cart, ProductCard, ProductQuery, Pagination } from "@aeroparthub/types";
import { useApi } from "./index";

/** Server-backed storefront hooks (catalogue, homepage, cart). */
export const shopKeys = {
  products: (q: ProductQuery) => ["shop", "products", q] as const,
  product: (id: string) => ["shop", "product", id] as const,
  reviews: (id: string) => ["shop", "reviews", id] as const,
  related: (id: string) => ["shop", "related", id] as const,
  categories: ["shop", "categories"] as const,
  navigation: ["shop", "navigation"] as const,
  home: ["shop", "home"] as const,
  config: ["shop", "config"] as const,
  suggestions: (q: string) => ["shop", "suggestions", q] as const,
  cart: ["shop", "cart"] as const,
};

const MINUTE = 60_000;

/** One page of products per `fetchNextPage()`: the backend's cursor pagination, filters and facets come back with the first page. */
export function useProductList(query: ProductQuery) {
  const { shop } = useApi();
  return useInfiniteQuery({
    queryKey: shopKeys.products(query),
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }) => {
      const env = await shop.listProducts({ ...query, cursor: pageParam, include: pageParam ? [] : ["facets", "total"] });
      return {
        items: (env.data ?? []) as ProductCard[],
        pagination: env.meta.pagination as Pagination | undefined,
        facets: env.meta["facets"] as import("@aeroparthub/types").Facets | undefined,
        noResults: env.meta["noResults"] as { query: string; suggestedProducts: ProductCard[] } | undefined,
      };
    },
    getNextPageParam: (last) => (last.pagination?.hasMore ? (last.pagination.nextCursor ?? undefined) : undefined),
    staleTime: MINUTE,
  });
}

export function useProductDetail(idOrSlug: string | undefined) {
  const { shop } = useApi();
  return useQuery({ queryKey: shopKeys.product(idOrSlug ?? ""), queryFn: () => shop.getProduct(idOrSlug!), enabled: !!idOrSlug, staleTime: MINUTE });
}

export function useProductReviews(idOrSlug: string | undefined) {
  const { shop } = useApi();
  return useQuery({ queryKey: shopKeys.reviews(idOrSlug ?? ""), queryFn: () => shop.getReviews(idOrSlug!), enabled: !!idOrSlug, staleTime: MINUTE });
}

export function useUploadReviewMedia() {
  const { shop } = useApi();
  return useMutation({ mutationFn: (file: Blob) => shop.uploadReviewMedia(file) });
}

export function usePostReview(idOrSlug: string) {
  const { shop } = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: Parameters<typeof shop.postReview>[1]) => shop.postReview(idOrSlug, input),
    onSuccess: () => { qc.invalidateQueries({ queryKey: shopKeys.reviews(idOrSlug) }); qc.invalidateQueries({ queryKey: ["shop", "product"] }); },
  });
}

export function useRelatedProducts(idOrSlug: string | undefined) {
  const { shop } = useApi();
  return useQuery({ queryKey: shopKeys.related(idOrSlug ?? ""), queryFn: () => shop.getRelated(idOrSlug!), enabled: !!idOrSlug, staleTime: MINUTE });
}

export const useCategories = () => { const { shop } = useApi(); return useQuery({ queryKey: shopKeys.categories, queryFn: () => shop.getCategories(), staleTime: 5 * MINUTE }); };
export const useNavigation = () => { const { shop } = useApi(); return useQuery({ queryKey: shopKeys.navigation, queryFn: () => shop.getNavigation(), staleTime: 5 * MINUTE }); };
export const useHome = () => { const { shop } = useApi(); return useQuery({ queryKey: shopKeys.home, queryFn: () => shop.getHome(), staleTime: MINUTE }); };
export const useStoreConfig = () => { const { shop } = useApi(); return useQuery({ queryKey: shopKeys.config, queryFn: () => shop.getConfig(), staleTime: 10 * MINUTE }); };
export const useSuggestions = (q: string) => {
  const { shop } = useApi();
  return useQuery({ queryKey: shopKeys.suggestions(q), queryFn: () => shop.suggestions(q), enabled: q.trim().length >= 2, staleTime: 15_000 });
};

/* ───────────── Cart (server cart: guest cookie or account) ───────────── */

export const useCart = () => { const { shop } = useApi(); return useQuery({ queryKey: shopKeys.cart, queryFn: () => shop.getCart(), staleTime: 0 }); };

function useCartMutation<V>(fn: (shop: ReturnType<typeof useApi>["shop"], v: V) => Promise<Cart>) {
  const { shop } = useApi();
  const qc = useQueryClient();
  return useMutation({ mutationFn: (v: V) => fn(shop, v), onSuccess: (cart) => qc.setQueryData(shopKeys.cart, cart) });
}
export const useAddToCart = () => useCartMutation((s, v: { productId: string; quantity?: number }) => s.addToCart(v.productId, v.quantity ?? 1));
export const useSetCartQuantity = () => useCartMutation((s, v: { lineId: string; quantity: number }) => s.setCartQuantity(v.lineId, v.quantity));
export const useRemoveCartLine = () => useCartMutation((s, lineId: string) => s.removeCartLine(lineId));
export const useClearCart = () => useCartMutation((s, _: void) => s.clearCart());
export const useApplyCoupon = () => useCartMutation((s, code: string) => s.applyCoupon(code));
export const useRemoveCoupon = () => useCartMutation((s, _: void) => s.removeCoupon());
export const useMergeCart = () => useCartMutation((s, _: void) => s.mergeCart());

/** The storefront API itself, for one-off calls (delivery checks, coupon forms). */
export const useShop = () => useApi().shop;

export const usePublicPolicies = () => { const { shop } = useApi(); return useQuery({ queryKey: ["shop", "policies"], queryFn: () => shop.listPolicies(), staleTime: 10 * MINUTE }); };
export const usePublicPolicy = (slug: string | undefined) => { const { shop } = useApi(); return useQuery({ queryKey: ["shop", "policy", slug], queryFn: () => shop.getPolicy(slug!), enabled: !!slug, staleTime: 10 * MINUTE }); };
export const useQuoteInfo = () => { const { shop } = useApi(); return useQuery({ queryKey: ["shop", "quote-info"], queryFn: () => shop.quoteInfo(), staleTime: 10 * MINUTE }); };
export const useSubmitStoreQuote = () => { const { shop } = useApi(); return useMutation({ mutationFn: (q: Parameters<typeof shop.submitQuote>[0]) => shop.submitQuote(q) }); };
