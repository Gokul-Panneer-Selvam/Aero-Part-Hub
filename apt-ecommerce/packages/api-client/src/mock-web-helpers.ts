import type {
  Cart,
  Home,
  NavItem,
  Product,
  ProductCard,
  ProductDetail,
  ProductQuery,
  ProductSortKey,
  ReviewsPage,
  StoreOrder,
} from "@aeroparthub/types";
import type { ApiEnvelope } from "./http-core";
import {
  getAvailability,
  getDiscountPercent,
  getProductCategoryPath,
  getProductPopularity,
  getProductPriceBreakdown,
  getProductPublicationTime,
  getProductSubcategory,
  getTopLevelCategory,
  parseProductMeasurement,
  productPhotoFile,
} from "@aeroparthub/utils";

export const FREE_SHIPPING_THRESHOLD_PAISE = 249900;
export const FLAT_SHIPPING_PAISE = 12000;

export function slugify(value: string): string {
  return value
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

export function okEnvelope<T>(data: T, extraMeta: Record<string, unknown> = {}): ApiEnvelope<T> {
  return {
    success: true,
    message: "",
    data,
    meta: {
      timestamp: new Date().toISOString(),
      requestId: `req_mock_${Date.now().toString(36)}`,
      ...extraMeta,
    },
    error: null,
  };
}

export function toProductSlug(product: Product): string {
  return `${slugify(product.name)}-${product.id}`;
}

export function findProductByIdOrSlug(products: Product[], idOrSlug: string): Product | undefined {
  const normalized = idOrSlug.trim().toLowerCase();
  return products.find(
    (p) =>
      String(p.id) === idOrSlug ||
      p.sku.toLowerCase() === normalized ||
      toProductSlug(p) === normalized,
  );
}

export function toAvailabilityState(product: Product): "in_stock" | "low_stock" | "out_of_stock" | "pre_order" {
  if (product.stock <= 0) return product.preOrder ? "pre_order" : "out_of_stock";
  if (product.stock <= product.threshold) return "low_stock";
  return "in_stock";
}

export function toProductCard(
  product: Product,
  activeDeal?: { dealId: string; name: string; endsAt: string } | null,
) {
  const top = getTopLevelCategory(product);
  const sub = getProductSubcategory(product);
  const path = sub ? [top, sub] : [top];
  const mrpPaise = product.original && product.original > product.price ? product.original * 100 : null;
  const discountPercent = mrpPaise ? getDiscountPercent(product.price, product.original) : null;
  const state = toAvailabilityState(product);
  const badges: string[] = [];
  if (product.bestSeller) badges.push("Best Seller");
  if (product.preOrder) badges.push("Pre-order");
  if (mrpPaise) badges.push("Deal");

  return {
    id: String(product.id),
    slug: toProductSlug(product),
    sku: product.sku,
    name: product.name,
    brand: { id: slugify(product.brand), name: product.brand },
    category: { id: slugify(top), name: top, slug: slugify(top), path },
    primaryImage: {
      id: `img-${product.id}`,
      url: `/images/${productPhotoFile(product)}`,
      alt: product.name,
      isPrimary: true,
      sortOrder: 0,
    },
    price: {
      sellingPaise: product.price * 100,
      mrpPaise,
      discountPercent,
      taxInclusive: true,
      gstRatePercent: product.gstRate ?? 18,
      activeDeal: activeDeal ?? null,
    },
    rating: { average: product.rating, count: product.reviews },
    availability: {
      state,
      available: product.stock,
      expectedAvailableOn: product.preOrder ? new Date(Date.now() + 14 * 86_400_000).toISOString().slice(0, 10) : null,
    },
    badges,
    specHighlights: product.specs.map(([label, value]) => {
      const m = parseProductMeasurement(value);
      return {
        key: slugify(label),
        label,
        value,
        numeric: m ? m.value : null,
        unit: m ? m.unit : null,
      };
    }),
  };
}

export function toProductDetail(product: Product, allProducts: Product[]): ProductDetail {
  const card = toProductCard(product);
  const breakdown = getProductPriceBreakdown(product);
  const related = allProducts
    .filter((p) => p.id !== product.id && (getTopLevelCategory(p) === getTopLevelCategory(product) || p.type === product.type))
    .slice(0, 4)
    .map((p) => String(p.id));
  const dgcaApplies = product.type === "drone" || product.type === "module";

  return {
    ...card,
    description: product.description ?? `${product.name} engineered for reliable RC and UAV builds.`,
    useCase: `Designed for ${getProductSubcategory(product) || getTopLevelCategory(product)} applications and field builds.`,
    modelNumber: product.modelNumber ?? product.sku,
    mpn: product.mpn ?? product.sku,
    images: [card.primaryImage],
    specs: card.specHighlights,
    complianceNotes: dgcaApplies
      ? "Verify local airspace permissions, NPNT/Digital Sky registration, and operating guidelines before flight."
      : "Follow manufacturer voltage, polarity, and thermal limits during assembly and charging.",
    dgca: {
      applies: dgcaApplies,
      prominent: product.type === "drone",
      notes: dgcaApplies
        ? "Check current DGCA Digital Sky classification, UIN registration, and green/yellow/red airspace rules before flying."
        : "",
      source: dgcaApplies ? "DGCA Digital Sky" : null,
    },
    hsn: product.type === "drone" ? "8806" : product.type === "battery" ? "8507" : "8504",
    replacementWindowDays: 7,
    taxBreakdown: {
      basePaise: Math.round(breakdown.basePrice * 100),
      gstTotalPaise: Math.round(breakdown.totalGst * 100),
      intraState: {
        cgstPaise: Math.round(breakdown.cgst * 100),
        sgstPaise: Math.round(breakdown.sgst * 100),
      },
      interState: {
        igstPaise: Math.round(breakdown.igst * 100),
      },
    },
    relatedProductIds: related,
    canonicalUrl: `/products/${card.slug}`,
  };
}

export function matchesProductQuery(product: Product, q: ProductQuery, navItems: NavItem[]): boolean {
  if (q.q?.trim()) {
    const terms = q.q.trim().toLowerCase().split(/\s+/).filter(Boolean);
    const haystack = [
      product.name,
      product.brand,
      product.category,
      product.subcategory ?? "",
      product.sku,
      product.modelNumber ?? "",
      product.description ?? "",
      ...product.specs.flat(),
    ]
      .join(" ")
      .toLowerCase();
    if (!terms.every((t) => haystack.includes(t))) return false;
  }

  if (q.deal && !(product.original && product.original > product.price)) return false;

  if (q.category && q.category !== "all" && q.category !== "deals" && q.category !== "life-s-deals") {
    const topSlug = slugify(getTopLevelCategory(product));
    const navMatch = navItems.find((n) => n.slug === q.category);
    const matchesTop = topSlug === q.category || (q.category === "brushless-motors" && topSlug === "motors");
    const matchesSub = navMatch ? true : slugify(getProductSubcategory(product)) === q.category;
    if (!matchesTop && (!navMatch || topSlug !== navMatch.slug) && !matchesSub) {
      // Also allow matching blueprint names whose products live under legacy category names.
      if (!(q.category === "motors" && topSlug === "motors")) return false;
    }
  }

  if (q.subcategory) {
    const subSlug = slugify(getProductSubcategory(product));
    const pathSlugs = getProductCategoryPath(product).map(slugify);
    if (subSlug !== q.subcategory && !pathSlugs.includes(q.subcategory)) return false;
  }

  if (q.brand?.length && !q.brand.includes(slugify(product.brand))) return false;
  if (q.availability?.length && !q.availability.includes(toAvailabilityState(product))) return false;

  const pricePaise = product.price * 100;
  if (q.minPricePaise !== undefined && pricePaise < q.minPricePaise) return false;
  if (q.maxPricePaise !== undefined && pricePaise > q.maxPricePaise) return false;

  if (q.spec) {
    for (const [key, values] of Object.entries(q.spec)) {
      if (!values.length) continue;
      const hit = product.specs.some(([l, v]) => slugify(l) === key && values.includes(v));
      if (!hit) return false;
    }
  }

  if (q.specRange) {
    for (const [key, range] of Object.entries(q.specRange)) {
      const [loRaw, hiRaw] = range.split("..");
      const lo = loRaw !== "" && loRaw !== undefined ? Number(loRaw) : null;
      const hi = hiRaw !== "" && hiRaw !== undefined ? Number(hiRaw) : null;
      if (lo === null && hi === null) continue;
      const specPair = product.specs.find(([l]) => slugify(l) === key);
      const parsed = specPair ? parseProductMeasurement(specPair[1]) : null;
      if (!parsed) return false;
      if (lo !== null && Number.isFinite(lo) && parsed.value < lo) return false;
      if (hi !== null && Number.isFinite(hi) && parsed.value > hi) return false;
    }
  }

  return true;
}

export function sortProductList(products: Product[], sort: ProductSortKey = "relevance", searchQuery = ""): Product[] {
  const list = [...products];
  const q = searchQuery.trim().toLowerCase();
  if (sort === "price_asc") return list.sort((a, b) => a.price - b.price || a.id - b.id);
  if (sort === "price_desc") return list.sort((a, b) => b.price - a.price || a.id - b.id);
  if (sort === "rating") return list.sort((a, b) => b.rating - a.rating || b.reviews - a.reviews);
  if (sort === "newest") return list.sort((a, b) => getProductPublicationTime(b) - getProductPublicationTime(a) || b.id - a.id);
  if (sort === "popularity") return list.sort((a, b) => getProductPopularity(b) - getProductPopularity(a) || b.reviews - a.reviews);
  if (q) {
    const score = (p: Product) =>
      (p.sku.toLowerCase().includes(q) ? 50 : 0) +
      (p.name.toLowerCase().includes(q) ? 30 : 0) +
      (p.brand.toLowerCase().includes(q) ? 10 : 0);
    return list.sort((a, b) => score(b) - score(a) || getProductPopularity(b) - getProductPopularity(a));
  }
  return list.sort((a, b) => getProductPopularity(b) - getProductPopularity(a) || a.id - b.id);
}

export function buildMockFacets(products: Product[]) {
  const catMap = new Map<string, { id: string; value: string; slug: string; count: number }>();
  const brandMap = new Map<string, { id: string; name: string; count: number }>();
  const availMap = new Map<string, number>();
  const specMap = new Map<
    string,
    { key: string; label: string; units: Set<string>; numerics: number[]; options: Map<string, number> }
  >();

  let minPaise = Number.POSITIVE_INFINITY;
  let maxPaise = 0;

  for (const p of products) {
    const top = getTopLevelCategory(p);
    const catSlug = slugify(top);
    const cat = catMap.get(catSlug) ?? { id: catSlug, value: top, slug: catSlug, count: 0 };
    cat.count += 1;
    catMap.set(catSlug, cat);

    const bId = slugify(p.brand);
    const br = brandMap.get(bId) ?? { id: bId, name: p.brand, count: 0 };
    br.count += 1;
    brandMap.set(bId, br);

    const st = toAvailabilityState(p);
    availMap.set(st, (availMap.get(st) ?? 0) + 1);

    const paise = p.price * 100;
    if (paise < minPaise) minPaise = paise;
    if (paise > maxPaise) maxPaise = paise;

    for (const [label, value] of p.specs) {
      const key = slugify(label);
      const entry = specMap.get(key) ?? { key, label, units: new Set<string>(), numerics: [] as number[], options: new Map<string, number>() };
      entry.options.set(value, (entry.options.get(value) ?? 0) + 1);
      const parsed = parseProductMeasurement(value);
      if (parsed) {
        entry.numerics.push(parsed.value);
        if (parsed.unit) entry.units.add(parsed.unit);
      }
      specMap.set(key, entry);
    }
  }

  return {
    categories: [...catMap.values()].sort((a, b) => b.count - a.count),
    brands: [...brandMap.values()].sort((a, b) => a.name.localeCompare(b.name)),
    availability: (["in_stock", "low_stock", "pre_order", "out_of_stock"] as const)
      .filter((v) => availMap.has(v))
      .map((value) => ({ value, count: availMap.get(value)! })),
    price: {
      minPaise: Number.isFinite(minPaise) ? minPaise : 0,
      maxPaise,
    },
    specs: [...specMap.values()]
      .filter((s) => s.options.size >= 2 || s.numerics.length >= 2)
      .slice(0, 6)
      .map((s) => {
        const isNumeric = s.numerics.length === [...s.options.values()].reduce((a, b) => a + b, 0) && s.numerics.length >= 2;
        if (isNumeric) {
          return {
            key: s.key,
            label: s.label,
            type: "numeric",
            unit: [...s.units][0] ?? null,
            min: Math.min(...s.numerics),
            max: Math.max(...s.numerics),
            options: null,
          };
        }
        return {
          key: s.key,
          label: s.label,
          type: "enum",
          unit: null,
          min: null,
          max: null,
          options: [...s.options.entries()].map(([value, count]) => ({ value, count })),
        };
      }),
  };
}

export function buildDealCard(product: Product, dealId: string, name: string, endsAt: string) {
  const baseCard = toProductCard(product, { dealId, name, endsAt });
  const mrpPaise = baseCard.price.mrpPaise ?? Math.round(baseCard.price.sellingPaise * 1.15);
  const discountPercent = baseCard.price.discountPercent ?? Math.max(5, Math.round((1 - baseCard.price.sellingPaise / mrpPaise) * 100));
  return {
    ...baseCard,
    price: {
      ...baseCard.price,
      mrpPaise,
      discountPercent,
      activeDeal: { dealId, name, endsAt },
    },
  };
}

export function computeWireCart(
  itemsMap: Map<number, number>,
  products: Product[],
  coupon: { code: string; discountType: "percent" | "flat"; value: number; minOrderPaise: number } | null,
): Cart {
  const items = [...itemsMap.entries()]
    .map(([productId, quantity]) => {
      const product = products.find((p) => p.id === productId);
      if (!product) return null;
      const card = toProductCard(product);
      const unitPaise = card.price.sellingPaise;
      const maxQuantity = product.stock > 0 ? product.stock : product.preOrder ? 10 : 0;
      const unavailable = getAvailability(product) === "Out of stock";
      return {
        id: `line-${product.id}`,
        productId: String(product.id),
        quantity,
        unitPaise,
        linePaise: unitPaise * quantity,
        maxQuantity,
        unavailable,
        preOrder: !!product.preOrder,
        expectedAvailableOn: card.availability.expectedAvailableOn ?? null,
        bulkTier: null,
        product: card,
      };
    })
    .filter((item): item is NonNullable<typeof item> => item !== null);

  const itemCount = items.reduce((sum, l) => sum + l.quantity, 0);
  const subtotalPaise = items.reduce((sum, l) => sum + l.linePaise, 0);
  let discountPaise = 0;
  let activeCoupon: Cart["coupon"] = null;
  if (coupon && subtotalPaise >= coupon.minOrderPaise) {
    discountPaise =
      coupon.discountType === "percent"
        ? Math.round((subtotalPaise * coupon.value) / 100)
        : Math.min(subtotalPaise, coupon.value * 100);
    activeCoupon = { code: coupon.code, applied: true, discountPaise };
  }
  const totalPaise = Math.max(0, subtotalPaise - discountPaise);
  const freeShippingRemainingPaise =
    totalPaise > 0 && totalPaise < FREE_SHIPPING_THRESHOLD_PAISE
      ? FREE_SHIPPING_THRESHOLD_PAISE - totalPaise
      : 0;

  return {
    id: "cart_mock_1",
    items,
    coupon: activeCoupon,
    offer: null,
    totals: {
      itemCount,
      subtotalPaise,
      discountPaise,
      totalPaise,
      freeShippingRemainingPaise,
      taxInclusive: true,
    },
    hasPreOrder: items.some((i) => i.preOrder),
    warnings: [],
    updatedAt: new Date().toISOString(),
    cartToken: "mock_cart_token",
  };
}

export function buildWireHeroDestination(destination: string): Home["hero"]["cards"][number]["destination"] {
  const trimmed = destination.trim();
  if (!trimmed || trimmed.toLowerCase() === "all products") return { type: "explore", value: "" };
  if (trimmed.toLowerCase().includes("deal")) return { type: "deals", value: "true" };
  return { type: "category", value: slugify(trimmed) };
}

export function seedOrderSummaryText(order: StoreOrder): string {
  return order.item;
}
