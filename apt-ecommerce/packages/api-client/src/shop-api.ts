import type { Cart, CategoryNode, Home, NavItem, ProductCard, ProductDetail, ProductPage, ProductQuery, ReviewsPage, StoreConfig, Suggestions } from "@aeroparthub/types";
import type { Http } from "./http-core";

/** Query string for GET /products from a ProductQuery (the backend's own parameter names). */
export function productQueryString(q: ProductQuery): string {
  const s = new URLSearchParams();
  if (q.q) s.set("q", q.q);
  if (q.category) s.set("category", q.category);
  if (q.subcategory) s.set("subcategory", q.subcategory);
  if (q.brand?.length) s.set("brand", q.brand.join(","));
  if (q.availability?.length) s.set("availability", q.availability.join(","));
  if (q.minPricePaise !== undefined) s.set("minPricePaise", String(q.minPricePaise));
  if (q.maxPricePaise !== undefined) s.set("maxPricePaise", String(q.maxPricePaise));
  if (q.deal) s.set("deal", "true");
  for (const [k, values] of Object.entries(q.spec ?? {})) values.forEach((v) => s.append(`spec.${k}`, v));
  for (const [k, range] of Object.entries(q.specRange ?? {})) if (range) s.set(`specRange.${k}`, range);
  if (q.sort) s.set("sort", q.sort);
  if (q.limit) s.set("limit", String(q.limit));
  if (q.cursor) s.set("cursor", q.cursor);
  if (q.include?.length) s.set("include", q.include.join(","));
  const out = s.toString();
  return out ? `?${out}` : "";
}

/** The inverse of `productQueryString`, for URL state (limit/cursor/include are not part of the page URL). */
export function parseProductQuery(params: URLSearchParams): ProductQuery {
  const q: ProductQuery = {};
  const list = (k: string) => (params.get(k) ?? "").split(",").map((v) => v.trim()).filter(Boolean);
  if (params.get("q")) q.q = params.get("q")!;
  if (params.get("category")) q.category = params.get("category")!;
  if (params.get("subcategory")) q.subcategory = params.get("subcategory")!;
  if (list("brand").length) q.brand = list("brand");
  if (list("availability").length) q.availability = list("availability");
  const min = Number(params.get("minPricePaise")), max = Number(params.get("maxPricePaise"));
  if (params.get("minPricePaise") && Number.isFinite(min)) q.minPricePaise = min;
  if (params.get("maxPricePaise") && Number.isFinite(max)) q.maxPricePaise = max;
  if (params.get("deal") === "true") q.deal = true;
  const sort = params.get("sort");
  if (sort) q.sort = sort as ProductQuery["sort"];
  params.forEach((value, key) => {
    if (key.startsWith("spec.")) (q.spec ??= {})[key.slice(5)] = [...((q.spec ?? {})[key.slice(5)] ?? []), value];
    else if (key.startsWith("specRange.")) (q.specRange ??= {})[key.slice(10)] = value;
  });
  return q;
}

/** The public storefront: catalogue, homepage content and the cart. Every call is a real backend call. */
export function createShopApi(http: Http) {
  return {
    listProducts: (q: ProductQuery = {}) => http.request<ProductCard[]>(`/products${productQueryString(q)}`),
    suggestions: (q: string) => http.get<Suggestions>(`/products/suggestions?q=${encodeURIComponent(q)}`),
    getProduct: (idOrSlug: string) => http.get<ProductDetail>(`/products/${encodeURIComponent(idOrSlug)}`),
    getReviews: (idOrSlug: string, cursor?: string) => http.request<ReviewsPage["data"]>(`/products/${encodeURIComponent(idOrSlug)}/reviews${cursor ? `?cursor=${encodeURIComponent(cursor)}` : ""}`),
    /** Photos (JPEG/PNG/WebP, 5 MB) or one short video (MP4/WebM, 25 MB): upload first, then pass the ids to `postReview`. */
    uploadReviewMedia: (file: Blob) => http.postRaw<import("@aeroparthub/types").Wire.UploadReviewMediaOut>("/me/review-media", file, (file as File).type || "application/octet-stream"),
    postReview: (idOrSlug: string, input: import("@aeroparthub/types").Wire.PostReviewIn) => http.post<import("@aeroparthub/types").Wire.PostReviewOut>(`/products/${encodeURIComponent(idOrSlug)}/reviews`, input),
    getRelated: (idOrSlug: string) => http.get<ProductCard[]>(`/products/${encodeURIComponent(idOrSlug)}/related`),
    getCategories: () => http.get<CategoryNode[]>("/categories"),
    getNavigation: () => http.get<NavItem[]>("/storefront/navigation"),
    getHome: () => http.get<Home>("/storefront/home"),
    getConfig: () => http.get<StoreConfig>("/storefront/config"),

    checkDelivery: (idOrSlug: string, postalCode: string, quantity = 1) =>
      http.get<import("@aeroparthub/types").Wire.ProductDeliveryCheckOut>(`/products/${encodeURIComponent(idOrSlug)}/delivery?postalCode=${encodeURIComponent(postalCode)}&quantity=${quantity}`),

    startConversation: () => http.post<import("@aeroparthub/types").Wire.StartOut>("/assistant/conversations"),
    sendMessage: (conversationId: string, text: string) => http.post<import("@aeroparthub/types").Wire.SendOut>(`/assistant/conversations/${encodeURIComponent(conversationId)}/messages`, { text }),
    async streamMessage(
      conversationId: string,
      text: string,
      onDelta: (deltaText: string) => void,
    ): Promise<import("@aeroparthub/types").Wire.SendOut> {
      let finalPayload: import("@aeroparthub/types").Wire.SendOut | null = null;
      await http.streamSse(
        `/assistant/conversations/${encodeURIComponent(conversationId)}/messages/stream`,
        { method: "POST", json: { text } },
        (event, data) => {
          if (event === "delta" && data && typeof data === "object" && typeof (data as { text?: unknown }).text === "string") {
            onDelta((data as { text: string }).text);
          } else if (event === "done" && data && typeof data === "object") {
            finalPayload = data as import("@aeroparthub/types").Wire.SendOut;
          }
        },
      );
      if (!finalPayload) throw new Error("Assistant stream ended before sending the final response.");
      return finalPayload;
    },
    handoff: (conversationId: string, summary?: string) => http.post<import("@aeroparthub/types").Wire.HandoffOut>(`/assistant/conversations/${encodeURIComponent(conversationId)}/handoff`, { summary }),

    listPolicies: () => http.get<import("@aeroparthub/types").Wire.PoliciesOutDataItem[]>("/policies"),
    getPolicy: (slug: string) => http.get<import("@aeroparthub/types").Wire.PolicyOut>(`/policies/${encodeURIComponent(slug)}`),
    quoteInfo: () => http.get<import("@aeroparthub/types").Wire.QuoteInfoOut>("/quotes/info"),
    submitQuote: (q: import("@aeroparthub/types").Wire.QuoteIn) => http.post<import("@aeroparthub/types").Wire.SubmitQuoteOut>("/quotes", q),

    getCart: () => http.get<Cart>("/cart"),
    addToCart: (productId: string, quantity = 1) => http.post<Cart>("/cart/items", { productId, quantity }),
    setCartQuantity: (lineId: string, quantity: number) => http.patch<Cart>(`/cart/items/${lineId}`, { quantity }),
    removeCartLine: (lineId: string) => http.delete<Cart>(`/cart/items/${lineId}`),
    clearCart: () => http.delete<Cart>("/cart"),
    applyCoupon: (code: string) => http.post<Cart>("/cart/coupon", { code }),
    removeCoupon: () => http.delete<Cart>("/cart/coupon"),
    mergeCart: () => http.post<Cart>("/cart/merge"),
  };
}
export type ShopApi = ReturnType<typeof createShopApi>;
