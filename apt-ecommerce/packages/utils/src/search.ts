import type { Product } from "@aeroparthub/types";

/** "4s1500mah" → "4 s 1500 mah" so model numbers and units match loosely. */
export function normalizeProductSearch(value: string) {
  return value
    .toLowerCase()
    .replace(/([a-z])(\d)/g, "$1 $2")
    .replace(/(\d)([a-z])/g, "$1 $2")
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

export function productSearchText(product: Product) {
  return normalizeProductSearch(
    [
      product.name, product.modelNumber, product.mpn, product.sku, product.brand,
      product.category, product.type, ...product.specs.flatMap(([label, value]) => [label, value]),
    ].filter(Boolean).join(" "),
  );
}

export function searchTerms(query: string) {
  return normalizeProductSearch(query).split(/\s+/).filter(Boolean);
}
