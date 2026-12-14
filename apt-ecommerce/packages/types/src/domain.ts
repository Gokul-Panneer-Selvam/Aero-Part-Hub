/**
 * The shapes the apps work with: the backend's own response shapes (see ./wire.ts, generated), under shorter names.
 * Money is always integer paise; ids are strings; images are objects with a CDN `url`.
 */
import type * as W from "./wire";

export type Image = { id: string; url: string; alt: string; isPrimary?: boolean; sortOrder?: number };
export type Price = {
  sellingPaise: number;
  mrpPaise?: number | null;
  discountPercent?: number | null;
  taxInclusive: boolean;
  gstRatePercent: number;
  activeDeal?: { dealId: string; name: string; endsAt: string } | null;
};
export type AvailabilityState = "in_stock" | "low_stock" | "out_of_stock" | "pre_order";
export type Availability = { state: string; available: number; expectedAvailableOn?: string | null | unknown };
export type SpecValue = { key: string; label: string; value: string; numeric?: number | null; unit?: string | null };

/** One product as listed (catalogue, home, cart lines, related, deals). */
export type ProductCard = {
  id: string;
  slug: string;
  sku: string;
  name: string;
  brand: { id: string; name: string };
  category: { id: string; name: string; slug: string; path: string[] };
  primaryImage: Image;
  price: Price;
  rating: { average: number; count: number };
  availability: Availability;
  badges: string[];
  specHighlights: SpecValue[];
};
export type ProductDetail = W.CatalogueProductDetailOut;
export type ProductPage = W.CatalogueListProductsOut;
export type Facets = W.CatalogueListProductsOutFacets;
export type Pagination = { limit: number; nextCursor?: string | null; hasMore: boolean; total?: number | null; totalIsEstimate?: boolean | null };
export type ReviewsPage = W.ProductReviewsOut;
export type CategoryNode = W.CategoriesOutDataItem;
export type NavItem = W.StorefrontNavigationOutDataItem;
export type Home = W.StorefrontHomeOut;
export type StoreConfig = W.StorefrontConfigOut;
export type Suggestions = W.SuggestionsOut;
export type Cart = W.CartOut;
export type CartLine = W.CartOutItemsItem;

/** Catalogue filters; the names are the backend's own query parameters (prices in paise). */
export type ProductSortKey = "relevance" | "popularity" | "newest" | "price_asc" | "price_desc" | "rating";
export type ProductQuery = {
  q?: string;
  category?: string;
  subcategory?: string;
  brand?: string[];
  availability?: string[];
  minPricePaise?: number;
  maxPricePaise?: number;
  deal?: boolean;
  /** enum spec filters (`{ connector: ["XT60"] }`) */
  spec?: Record<string, string[]>;
  /** numeric spec ranges (`{ capacity: "1500..3000" }`) */
  specRange?: Record<string, string>;
  sort?: ProductSortKey;
  limit?: number;
  cursor?: string;
  include?: ("facets" | "total")[];
};

export const formatPaise = (paise: number): string =>
  new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: paise % 100 === 0 ? 0 : 2 }).format(paise / 100);
