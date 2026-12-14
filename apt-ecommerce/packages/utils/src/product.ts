import type { Product, ProductType } from "@aeroparthub/types";

export type Availability = "In stock" | "Pre-order" | "Out of stock";

export function getAvailability(product: Product): Availability {
  return product.stock > 0 ? "In stock" : product.preOrder ? "Pre-order" : "Out of stock";
}

export function getDiscountPercent(price: number, original?: number) {
  return original ? Math.round((1 - price / original) * 100) : 0;
}

export function getProductCategoryPath(product: Product) {
  const path = product.category.split(/\s*(?:>|\/|›)\s*/).map((part) => part.trim()).filter(Boolean);
  if (product.subcategory && !path.slice(1).includes(product.subcategory)) path.push(product.subcategory);
  return path;
}

export function getTopLevelCategory(product: Product) {
  return getProductCategoryPath(product)[0] ?? product.category;
}

export function getProductSubcategory(product: Product) {
  const explicit = getProductCategoryPath(product).slice(1).join(" / ");
  if (explicit) return explicit;
  const text = `${product.name} ${product.specs.flatMap(([l, v]) => [l, v]).join(" ")}`.toLowerCase();
  const top = getTopLevelCategory(product);
  if (top === "Drones") {
    if (text.includes("survey") || text.includes("mapping")) return "Survey & Mapping";
    if (text.includes("freestyle")) return "FPV Freestyle";
    if (text.includes("camera") || text.includes("4k") || text.includes("249g")) return "Camera Drones";
    if (text.includes("racing") || text.includes("fpv")) return "FPV Racing";
    return "General-purpose Drones";
  }
  if (top === "Batteries") return text.includes("li-ion") ? "Li-ion Batteries" : "LiPo Batteries";
  if (top === "Motors") return "Brushless Motors";
  if (top === "Chargers") return "Battery Chargers";
  if (top === "Power Modules") return "Flight Stack Modules";
  if (top === "Technical Toys") return "Rover & Robotics Kits";
  return "";
}

export function getProductPopularity(product: Product) {
  return product.popularityScore ?? (product.bestSeller ? 1_000_000 : 0) + product.reviews * 100 + product.rating;
}

export function getProductPublicationTime(product: Product) {
  const t = product.publishedAt ? Date.parse(product.publishedAt) : Number.NaN;
  return Number.isFinite(t) ? t : product.id;
}

export function rankPopularProducts(products: Product[]) {
  const ranked = products.filter((p) => p.bestSeller || p.popularityScore !== undefined);
  return [...(ranked.length ? ranked : products)].sort(
    (a, b) => getProductPopularity(b) - getProductPopularity(a) || b.reviews - a.reviews || b.id - a.id,
  );
}

/** "1750KV" → { value: 1750, unit: "KV" } — powers numeric range facets. */
export function parseProductMeasurement(value: string) {
  const match = value.match(/^\s*([\d.]+)\s*(mAh|Ah|KV|kg|g|V|A|W|C|km|minutes?|mm|inch|in|S|MHz|GHz|N|kgf|gf)\b/i);
  return match ? { value: Number(match[1]), unit: match[2] } : null;
}

/** Filename inside the shared image set — each platform maps it to its own asset. */
export function productPhotoFile(product: Product): string {
  const byType: Record<ProductType, string> = {
    drone: "aeroparthub-drone-racing.webp",
    battery: "aeroparthub-battery-4s.webp",
    motor: "aeroparthub-brushless-motor.webp",
    charger: "aeroparthub-balance-charger.webp",
    module: "aeroparthub-power-module.webp",
    toy: "aeroparthub-rover-kit.webp",
  };
  if (product.sku === "SS-MINI-CAM") return "aeroparthub-mini-camera-drone.webp";
  if (product.sku === "VE-6S-2200") return "aeroparthub-battery-6s.webp";
  return byType[product.type];
}

export function categoryImageFile(type: ProductType): string {
  return `aeroparthub-categories-${type}.png`;
}

export function getCategoryDescription(type: ProductType) {
  switch (type) {
    case "drone": return "Multirotors, fixed-wing and more.";
    case "battery": return "Power for every flight and build.";
    case "motor": return "Brushless and brushed motors.";
    case "charger": return "Charging gear for reliable turnarounds.";
    case "module": return "Control and power for a cleaner build.";
    case "toy": return "Hands-on builds for curious makers.";
  }
}

export function getProductBadge(product: Product) {
  return product.bestSeller ? "Best Seller" : product.preOrder ? "Pre-order" : product.original ? "Deal" : "Field favourite";
}
