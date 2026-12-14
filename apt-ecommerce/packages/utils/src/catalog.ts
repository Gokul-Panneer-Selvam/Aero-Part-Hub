import type { CatalogQuery, DiscoverySource, NumericFilterState, Product, ProductSort } from "@aeroparthub/types";
import { getAvailability, getProductPopularity, getProductPublicationTime, getProductSubcategory, getTopLevelCategory, parseProductMeasurement, rankPopularProducts } from "./product";
import { normalizeProductSearch, productSearchText, searchTerms } from "./search";

export const CATALOG_PAGE_SIZE = 40;
export const ALL_GEAR = "All gear";
export const DEALS_CATEGORY = "Life's Deals";

const SOURCES: DiscoverySource[] = ["search", "category", "subcategory", "popular", "discover", "browse"];
const SORTS: ProductSort[] = ["relevance", "popular", "newest", "price-asc", "price-desc", "rating"];

export function getDefaultSort(source: DiscoverySource): ProductSort {
  if (source === "popular") return "popular";
  if (source === "discover") return "newest";
  return "relevance";
}

export function emptyCatalogQuery(source: DiscoverySource = "browse"): CatalogQuery {
  return {
    source, q: "", category: ALL_GEAR, subcategories: [], sort: getDefaultSort(source), page: 1,
    brands: [], availability: [], minPrice: null, maxPrice: null, specs: {}, specRanges: {},
  };
}

/* ───────────── URL <-> query (same param names as the design) ───────────── */

type ParamReader = { get(name: string): string | null; getAll(name: string): string[] };

const list = (p: ParamReader, name: string) =>
  p.getAll(name).flatMap((v) => v.split(",")).map((v) => v.trim()).filter(Boolean);
const num = (p: ParamReader, name: string) => {
  const raw = p.get(name);
  if (raw === null || raw.trim() === "") return null;
  const n = Number(raw);
  return Number.isFinite(n) ? n : null;
};
function json<T>(p: ParamReader, name: string, fallback: T): T {
  const v = p.get(name);
  if (!v) return fallback;
  try { return JSON.parse(v) as T; } catch { return fallback; }
}

export function parseCatalogQuery(params: ParamReader): CatalogQuery {
  const rawSource = params.get("source") as DiscoverySource | null;
  const source: DiscoverySource = rawSource && SOURCES.includes(rawSource)
    ? rawSource
    : params.get("q") ? "search" : params.get("subcategory") ? "subcategory" : params.get("category") ? "category" : "browse";
  const rawSort = params.get("sort") as ProductSort | null;
  const sort = rawSort && SORTS.includes(rawSort) ? rawSort : getDefaultSort(source);
  const page = Number(params.get("catalogPage"));

  const specsRecord = json<Record<string, unknown>>(params, "specs", {});
  const specs = Object.fromEntries(
    Object.entries(specsRecord).filter((e): e is [string, string[]] => Array.isArray(e[1]) && e[1].every((v) => typeof v === "string")),
  );
  const rangeRecord = json<Record<string, unknown>>(params, "specRanges", {});
  const specRanges: NumericFilterState = Object.fromEntries(
    Object.entries(rangeRecord).flatMap(([label, value]) => {
      if (!value || typeof value !== "object") return [];
      const r = value as Record<string, unknown>;
      const min = r.min === null || r.min === undefined ? null : Number(r.min);
      const max = r.max === null || r.max === undefined ? null : Number(r.max);
      return [[label, { min: min !== null && Number.isFinite(min) ? min : null, max: max !== null && Number.isFinite(max) ? max : null }]];
    }),
  );

  return {
    source,
    q: params.get("q") ?? "",
    category: params.get("category") ?? ALL_GEAR,
    subcategories: params.getAll("subcategory").flatMap((v) => v.split("|")).map((v) => v.trim()).filter(Boolean),
    sort,
    page: Number.isInteger(page) && page > 0 ? page : 1,
    brands: list(params, "brand"),
    availability: list(params, "availability"),
    minPrice: num(params, "minPrice"),
    maxPrice: num(params, "maxPrice"),
    specs,
    specRanges,
  };
}

export function serializeCatalogQuery(query: CatalogQuery): URLSearchParams {
  const p = new URLSearchParams();
  p.set("source", query.source);
  if (query.q.trim()) p.set("q", query.q.trim());
  if (query.category !== ALL_GEAR) p.set("category", query.category);
  query.subcategories.forEach((s) => p.append("subcategory", s));
  if (query.sort !== getDefaultSort(query.source)) p.set("sort", query.sort);
  if (query.page > 1) p.set("catalogPage", String(query.page));
  query.brands.forEach((b) => p.append("brand", b));
  query.availability.forEach((a) => p.append("availability", a));
  if (query.minPrice !== null) p.set("minPrice", String(query.minPrice));
  if (query.maxPrice !== null) p.set("maxPrice", String(query.maxPrice));
  if (Object.keys(query.specs).length) p.set("specs", JSON.stringify(query.specs));
  const activeRanges = Object.fromEntries(Object.entries(query.specRanges).filter(([, r]) => r.min !== null || r.max !== null));
  if (Object.keys(activeRanges).length) p.set("specRanges", JSON.stringify(activeRanges));
  return p;
}

/** Used by category/subcategory links across the storefront. */
export function exploreQuery(ctx: { source: DiscoverySource; q?: string; category?: string; subcategory?: string }): CatalogQuery {
  const base = emptyCatalogQuery(ctx.source);
  return {
    ...base,
    q: ctx.q?.trim() ?? "",
    category: ctx.category === "Brushless Motors" ? "Motors" : ctx.category ?? ALL_GEAR,
    subcategories: ctx.subcategory ? [ctx.subcategory] : [],
  };
}

/* ───────────── Filtering ───────────── */

const matchesCategory = (product: Product, category: string) =>
  category === ALL_GEAR || (category === DEALS_CATEGORY ? !!product.original : getTopLevelCategory(product) === category);

export function getSourceProducts(products: Product[], query: CatalogQuery): Product[] {
  if (query.source === "popular") return rankPopularProducts(products);
  if (query.source !== "search") return products;
  const terms = searchTerms(query.q);
  return products.filter((p) => {
    const text = productSearchText(p);
    return terms.every((t) => text.includes(t));
  });
}

export function getCategoryProducts(products: Product[], sourceProducts: Product[], query: CatalogQuery): Product[] {
  const inSource = new Set(sourceProducts);
  return products.filter((p) =>
    inSource.has(p)
    && matchesCategory(p, query.category)
    && (!query.subcategories.length || query.subcategories.includes(getProductSubcategory(p))));
}

function relevanceScore(product: Product, query: string) {
  const normalized = normalizeProductSearch(query);
  if (!normalized) return 0;
  const terms = normalized.split(/\s+/).filter(Boolean);
  const sku = normalizeProductSearch(product.sku);
  const model = normalizeProductSearch(`${product.modelNumber ?? ""} ${product.mpn ?? ""}`);
  const name = normalizeProductSearch(product.name);
  const brandAndCategory = normalizeProductSearch(`${product.brand} ${product.category} ${product.type}`);
  const technical = normalizeProductSearch(product.specs.flatMap(([l, v]) => [l, v]).join(" "));
  return (sku === normalized || model === normalized ? 1000 : `${sku} ${model}`.includes(normalized) ? 750 : 0)
    + (name === normalized ? 600 : name.includes(normalized) ? 450 : 0)
    + (brandAndCategory.includes(normalized) ? 220 : 0)
    + (technical.includes(normalized) ? 120 : 0)
    + terms.filter((t) => `${sku} ${model} ${name} ${brandAndCategory} ${technical}`.includes(t)).length * 10;
}

export function filterCatalog(categoryProducts: Product[], query: CatalogQuery): Product[] {
  const terms = query.source === "search" ? searchTerms(query.q) : [];
  const items = categoryProducts.filter((p) => {
    const text = productSearchText(p);
    const matchesSearch = terms.every((t) => text.includes(t));
    const matchesBrand = !query.brands.length || query.brands.includes(p.brand);
    const matchesAvail = !query.availability.length || query.availability.includes(getAvailability(p));
    const matchesPrice = (query.minPrice === null || p.price >= query.minPrice) && (query.maxPrice === null || p.price <= query.maxPrice);
    const matchesSpecs = Object.entries(query.specs).every(([label, values]) =>
      !values.length || values.some((v) => p.specs.some(([l, pv]) => l === label && pv === v)));
    const matchesRanges = Object.entries(query.specRanges).every(([label, range]) => {
      if (range.min === null && range.max === null) return true;
      const value = p.specs.find(([l]) => l === label)?.[1];
      const m = value ? parseProductMeasurement(value) : null;
      return !!m && (range.min === null || m.value >= range.min) && (range.max === null || m.value <= range.max);
    });
    return matchesSearch && matchesBrand && matchesAvail && matchesPrice && matchesSpecs && matchesRanges;
  });

  const sorted = [...items];
  switch (query.sort) {
    case "relevance": {
      const q = query.source === "search" ? query.q : "";
      sorted.sort((a, b) => relevanceScore(b, q) - relevanceScore(a, q) || Number(!!b.bestSeller) - Number(!!a.bestSeller) || b.rating - a.rating);
      break;
    }
    case "newest": sorted.sort((a, b) => getProductPublicationTime(b) - getProductPublicationTime(a)); break;
    case "price-asc": sorted.sort((a, b) => a.price - b.price); break;
    case "price-desc": sorted.sort((a, b) => b.price - a.price); break;
    case "rating": sorted.sort((a, b) => b.rating - a.rating); break;
    case "popular":
      sorted.sort((a, b) => getProductPopularity(b) - getProductPopularity(a) || b.reviews - a.reviews || b.rating - a.rating);
      break;
  }
  return sorted;
}

/* ───────────── Facets (filter panel) ───────────── */

export type SpecFacet = { label: string; options: { value: string; count: number }[]; numeric: boolean; unit: string; min: number; max: number };

export function buildFacets(sourceProducts: Product[], categoryProducts: Product[], query: CatalogQuery) {
  const topCategories = [...new Set(sourceProducts.map(getTopLevelCategory))].sort();
  const categoryChoices = [ALL_GEAR, ...topCategories, ...(sourceProducts.some((p) => p.original) ? [DEALS_CATEGORY] : [])];
  const subcategoryChoices = [...new Set(sourceProducts
    .filter((p) => query.category !== ALL_GEAR && query.category !== DEALS_CATEGORY && getTopLevelCategory(p) === query.category)
    .map(getProductSubcategory).filter(Boolean))].sort((a, b) => a.localeCompare(b));

  const categoryCount = (option: string) =>
    option === ALL_GEAR ? sourceProducts.length
      : option === DEALS_CATEGORY ? sourceProducts.filter((p) => p.original).length
        : sourceProducts.filter((p) => getTopLevelCategory(p) === option).length;
  const subcategoryCount = (sub: string) =>
    sourceProducts.filter((p) => getTopLevelCategory(p) === query.category && getProductSubcategory(p) === sub).length;

  const brandOptions = [...new Set(categoryProducts.map((p) => p.brand))].sort((a, b) => a.localeCompare(b))
    .map((brand) => ({ brand, count: categoryProducts.filter((p) => p.brand === brand).length }));
  const availabilityOptions = (["In stock", "Out of stock", "Pre-order"] as const)
    .map((label) => ({ label, count: categoryProducts.filter((p) => getAvailability(p) === label).length }))
    .filter((o) => o.count > 0);

  const valueMaps = new Map<string, Map<string, number>>();
  categoryProducts.forEach((p) => p.specs.forEach(([label, value]) => {
    if (!valueMaps.has(label)) valueMaps.set(label, new Map());
    const values = valueMaps.get(label)!;
    values.set(value, (values.get(value) ?? 0) + 1);
  }));
  const specFilters: SpecFacet[] = [...valueMaps.entries()].map(([label, counts]) => {
    const options = [...counts.entries()].map(([value, count]) => ({ value, count }));
    const measurements = options.map((o) => parseProductMeasurement(o.value));
    const numericMeasurements = measurements.filter((m): m is NonNullable<typeof m> => !!m);
    const first = numericMeasurements[0];
    const numeric = !!first && numericMeasurements.length === options.length && options.length > 1
      && numericMeasurements.every((m) => m.unit.toLowerCase() === first.unit.toLowerCase());
    return {
      label, options, numeric, unit: numeric ? first.unit : "",
      min: numeric ? Math.min(...numericMeasurements.map((m) => m.value)) : 0,
      max: numeric ? Math.max(...numericMeasurements.map((m) => m.value)) : 0,
    };
  }).sort((a, b) => a.label.localeCompare(b.label));

  const priceSource = categoryProducts.length ? categoryProducts : sourceProducts;
  const priceBounds = {
    min: priceSource.length ? Math.min(...priceSource.map((p) => p.price)) : 0,
    max: priceSource.length ? Math.max(...priceSource.map((p) => p.price)) : 0,
  };

  return { categoryChoices, subcategoryChoices, categoryCount, subcategoryCount, brandOptions, availabilityOptions, specFilters, priceBounds };
}

export function countActiveFilters(q: CatalogQuery) {
  return q.brands.length + q.availability.length + Number(q.minPrice !== null) + Number(q.maxPrice !== null)
    + Object.values(q.specs).reduce((n, v) => n + v.length, 0)
    + Object.values(q.specRanges).filter((r) => r.min !== null || r.max !== null).length
    + Number(q.category !== ALL_GEAR) + q.subcategories.length;
}

export function countClearableFilters(q: CatalogQuery) {
  return q.brands.length + q.availability.length + Number(q.minPrice !== null) + Number(q.maxPrice !== null)
    + Object.values(q.specs).reduce((n, v) => n + v.length, 0)
    + Object.values(q.specRanges).filter((r) => r.min !== null || r.max !== null).length
    + Number(q.category !== ALL_GEAR && q.source !== "category" && q.source !== "subcategory")
    + (q.source !== "subcategory" ? q.subcategories.length : 0);
}

/** What `clearCatalogFilters` does in the design, as a pure function. */
export function clearFilters(q: CatalogQuery): CatalogQuery {
  const cleared: CatalogQuery = { ...q, brands: [], availability: [], minPrice: null, maxPrice: null, specs: {}, specRanges: {}, page: 1 };
  if (q.source === "category") return { ...cleared, subcategories: [] };
  if (q.source !== "subcategory") return { ...cleared, category: ALL_GEAR, subcategories: [] };
  return cleared;
}

export function getCatalogTitle(q: CatalogQuery) {
  if (q.source === "search") return "Search Results";
  if (q.source === "popular") return "Popular Products";
  if (q.source === "discover") return "Discover More Products";
  if (q.subcategories.length === 1) return q.subcategories[0];
  if (q.subcategories.length > 1) return `${q.subcategories.length} subcategories`;
  return q.category !== ALL_GEAR ? q.category : "All Products";
}

export function getCatalogBreadcrumb(q: CatalogQuery): string[] {
  if (q.source === "search") return ["Search Results", ...(q.category !== ALL_GEAR ? [q.category] : []), ...q.subcategories];
  if (q.source === "popular") return ["Popular Products"];
  if (q.source === "discover") return ["Discover More Products"];
  if (q.subcategories.length) return [q.category, ...q.subcategories];
  return q.category === ALL_GEAR ? ["All Products"] : [q.category];
}
