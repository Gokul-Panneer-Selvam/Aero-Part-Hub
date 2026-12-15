import type { AdminRole, Customer, Product, StoreOrder } from "@aeroparthub/types";
import { getOrderLines } from "./orders";
import { getTopLevelCategory } from "./product";

/* ───────────── Navigation (mirrors the design's admin console groups) ───────────── */

export type AdminPageId =
  | "dashboard" | "sales-insights" | "gst-reports"
  | "hero-content" | "homepage-categories"
  | "products" | "categories" | "brands"
  | "inventory" | "add-product" | "bulk-upload" | "incoming-stock" | "alerts" | "demand"
  | "orders" | "returns"
  | "customers"
  | "quotes" | "b2b-orders"
  | "deals" | "coupons" | "abandoned-carts" | "offer-broadcast"
  | "support"
  | "staff" | "staff-activity" | "policy-pages";

/** Icon names follow Feather/Lucide naming; each platform maps them to its icon set. */
export type AdminNavItem = { id: AdminPageId; label: string; icon: string };
export type AdminNavGroup = { name: string; roles: AdminRole[]; items: AdminNavItem[] };

const OWNER: AdminRole = "Owner/Admin";
const INV: AdminRole = "Inventory Manager";
const ORD: AdminRole = "Order Manager";
const SUP: AdminRole = "Support";

export const ADMIN_GROUPS: AdminNavGroup[] = [
  { name: "Storefront", roles: [OWNER, INV], items: [{ id: "hero-content", label: "Hero content", icon: "image" }, { id: "homepage-categories", label: "Homepage categories", icon: "grid" }] },
  { name: "Dashboard", roles: [OWNER], items: [{ id: "dashboard", label: "Overview", icon: "home" }, { id: "sales-insights", label: "Sales insights", icon: "trending-up" }, { id: "gst-reports", label: "GST reports", icon: "percent" }] },
  { name: "Catalogue", roles: [OWNER], items: [{ id: "products", label: "Products", icon: "layers" }, { id: "categories", label: "Categories & sub-categories", icon: "folder" }, { id: "brands", label: "Brands", icon: "tag" }] },
  { name: "Inventory", roles: [OWNER, INV], items: [{ id: "inventory", label: "Stock levels", icon: "box" }, { id: "add-product", label: "Add product", icon: "plus-circle" }, { id: "bulk-upload", label: "Bulk upload", icon: "upload" }, { id: "incoming-stock", label: "Incoming stock", icon: "download" }, { id: "alerts", label: "Alerts", icon: "bell" }, { id: "demand", label: "Demand", icon: "bar-chart-2" }] },
  { name: "Orders", roles: [OWNER, ORD], items: [{ id: "orders", label: "Order queue", icon: "package" }, { id: "returns", label: "Replacements", icon: "rotate-ccw" }] },
  { name: "Customers", roles: [OWNER], items: [{ id: "customers", label: "Customer list", icon: "users" }] },
  { name: "B2B", roles: [OWNER, INV], items: [{ id: "quotes", label: "Bulk quote requests", icon: "file-text" }, { id: "b2b-orders", label: "B2B orders", icon: "briefcase" }] },
  { name: "Marketing", roles: [OWNER], items: [{ id: "deals", label: "Deals", icon: "zap" }, { id: "coupons", label: "Coupons", icon: "scissors" }, { id: "abandoned-carts", label: "Abandoned carts", icon: "shopping-cart" }, { id: "offer-broadcast", label: "Offer broadcast", icon: "send" }] },
  { name: "Support", roles: [OWNER, SUP], items: [{ id: "support", label: "Tickets", icon: "life-buoy" }] },
  { name: "Staff and settings", roles: [OWNER], items: [{ id: "staff", label: "Staff", icon: "shield" }, { id: "staff-activity", label: "Staff activity", icon: "activity" }, { id: "policy-pages", label: "Store settings · Policy pages", icon: "settings" }] },
];

export const adminNavGroupsFor = (role: AdminRole): AdminNavGroup[] => ADMIN_GROUPS.filter((g) => g.roles.includes(role));
export const adminNavFor = (role: AdminRole): AdminNavItem[] => adminNavGroupsFor(role).flatMap((g) => g.items);
export const canOpen = (role: AdminRole, page: AdminPageId) => adminNavFor(role).some((i) => i.id === page);

const HOME: Record<AdminRole, AdminPageId> = { "Owner/Admin": "dashboard", "Inventory Manager": "inventory", "Order Manager": "orders", Support: "support" };
export const adminHomeFor = (role: AdminRole): AdminPageId => HOME[role];

/** Route segment for a page ("dashboard" is the index). */
export const adminSegment = (id: AdminPageId) => (id === "dashboard" ? "" : id);

/* ───────────── Orders & stock helpers (existing) ───────────── */

export const ORDER_STATUSES = [
  "Ordered",
  "Processing",
  "Packed",
  "Shipped",
  "Delivered",
  "Cancelled",
  "Replaced",
] as const;

export const COURIER_OPTIONS = [
  "DTDC",
  "Delhivery",
  "Blue Dart",
  "ST Courier",
  "Professional Couriers",
  "India Post",
  "Other Courier",
] as const;

export const nextOrderStatus = (status: string) =>
  status === "Ordered"
    ? "Processing"
    : status === "Processing"
      ? "Packed"
      : status === "Shipped"
        ? "Delivered"
        : "";

export function formatShipmentDateLabel(value?: string | null): string {
  if (!value) return "";
  const parsed = /^\d{4}-\d{2}-\d{2}$/.test(value) ? new Date(`${value}T00:00:00`) : new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
}

export function formatShipmentNotificationText(params: {
  customerName: string;
  orderNumber: string;
  courierName: string;
  awb: string;
  trackingUrl?: string | null;
  expectedDeliveryDate?: string | null;
}): string {
  const lines = [
    `Dear ${params.customerName},`,
    `Your AeroPartHub order #${params.orderNumber} has been shipped through ${params.courierName}.`,
    `Tracking Number: ${params.awb}`,
  ];
  const tracking = params.trackingUrl?.trim();
  if (tracking) lines.push(`Track Your Order: ${tracking}`);
  const expected = formatShipmentDateLabel(params.expectedDeliveryDate);
  if (expected) lines.push(`Expected Delivery: ${expected}`);
  lines.push("Thank you for shopping with AeroPartHub.", "Powering Every Flight Forward");
  return lines.join("\n");
}

export function stockState(stock: number, threshold: number) {
  return stock === 0 ? "Out of stock" : stock <= threshold ? "Low stock" : "Available";
}

/* ───────────── Reports ───────────── */

const round2 = (n: number) => Math.round((n + Number.EPSILON) * 100) / 100;

export function salesInsights(orders: StoreOrder[], products: Product[]) {
  const live = orders.filter((o) => o.status !== "Cancelled");
  const revenue = live.reduce((s, o) => s + o.total, 0);
  const byCategory = new Map<string, number>();
  const byProduct = new Map<string, { name: string; units: number; revenue: number }>();
  live.forEach((order) => getOrderLines(order, products).forEach((line) => {
    if (!line.product) return;
    const amount = line.product.price * line.quantity;
    const cat = getTopLevelCategory(line.product);
    byCategory.set(cat, (byCategory.get(cat) ?? 0) + amount);
    const row = byProduct.get(line.name) ?? { name: line.name, units: 0, revenue: 0 };
    byProduct.set(line.name, { ...row, units: row.units + line.quantity, revenue: row.revenue + amount });
  }));
  return {
    revenue,
    orders: live.length,
    averageOrder: live.length ? Math.round(revenue / live.length) : 0,
    byStatus: ORDER_STATUSES.map((s) => ({ label: s, value: orders.filter((o) => o.status === s).length })),
    byCategory: [...byCategory.entries()].map(([label, value]) => ({ label, value })).sort((a, b) => b.value - a.value),
    topProducts: [...byProduct.values()].sort((a, b) => b.revenue - a.revenue).slice(0, 6),
  };
}

/** Order totals are GST-inclusive; split into taxable value, CGST/SGST (intra-state) and IGST (inter-state alternative). */
export function gstReport(orders: StoreOrder[], rate = 18) {
  const rows = orders.filter((o) => o.status !== "Cancelled").map((o) => {
    const taxable = round2(o.total / (1 + rate / 100));
    const gst = round2(o.total - taxable);
    const cgst = round2(gst / 2);
    return { id: o.id, customer: o.customer, date: o.date, total: o.total, taxable, gst, cgst, sgst: round2(gst - cgst), igst: gst };
  });
  const sum = (key: "total" | "taxable" | "gst" | "cgst" | "sgst" | "igst") => round2(rows.reduce((s, r) => s + r[key], 0));
  return { rate, rows, totals: { total: sum("total"), taxable: sum("taxable"), gst: sum("gst"), cgst: sum("cgst"), sgst: sum("sgst"), igst: sum("igst") } };
}

export function demandReport(products: Product[]) {
  return products.map((p) => {
    const velocity = Math.max(0.2, Math.round((((p.popularityScore ?? p.reviews * 100) / 4000) + (p.bestSeller ? 3 : 0)) * 10) / 10);
    const daysOfCover = Math.round(p.stock / velocity);
    const reorder = daysOfCover < 14 ? Math.ceil(velocity * 30 - p.stock) : 0;
    return { product: p, velocity, daysOfCover, reorder: Math.max(0, reorder) };
  }).sort((a, b) => a.daysOfCover - b.daysOfCover);
}

export function brandSummary(products: Product[]) {
  const map = new Map<string, { brand: string; products: number; stock: number; ratingSum: number; categories: Set<string> }>();
  products.forEach((p) => {
    const row = map.get(p.brand) ?? { brand: p.brand, products: 0, stock: 0, ratingSum: 0, categories: new Set<string>() };
    row.products += 1; row.stock += p.stock; row.ratingSum += p.rating; row.categories.add(getTopLevelCategory(p));
    map.set(p.brand, row);
  });
  return [...map.values()].map((r) => ({ brand: r.brand, products: r.products, stock: r.stock, rating: Number((r.ratingSum / r.products).toFixed(1)), categories: [...r.categories] })).sort((a, b) => b.products - a.products);
}

export const isB2bOrder = (order: StoreOrder, customers: Customer[]) =>
  customers.find((c) => c.name === order.customer)?.type === "B2B" || /LLP|Academy|Studio|Pvt|Ltd/i.test(order.customer);

/* ───────────── Bulk product CSV ───────────── */

export const BULK_CSV_HEADER = "name,sku,category,basePrice,gstRate,stock,description,specs";
export const BULK_CSV_SAMPLE = `${BULK_CSV_HEADER}\nAeroForge X6 Freestyle Drone,AF-X6-01,Drones,19000,18,12,A 6-inch freestyle build,Frame: 6-inch carbon fibre|Motor KV: 1550KV`;

const CATEGORY_TYPE: Record<string, Product["type"]> = { Drones: "drone", Batteries: "battery", Motors: "motor", Chargers: "charger", "Power Modules": "module", "Technical Toys": "toy" };

/** Minimal CSV (no quoted commas): validates each row and returns products ready to import plus row errors. */
export function parseProductCsv(text: string, existingSkus: string[] = []) {
  const lines = text.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  const errors: string[] = [];
  const rows: Product[] = [];
  if (!lines.length) return { rows, errors: ["Paste a CSV with a header row and at least one product."] };
  const header = lines[0].split(",").map((h) => h.trim());
  const idx = (name: string) => header.indexOf(name);
  for (const name of ["name", "sku", "category", "basePrice", "stock"]) if (idx(name) < 0) errors.push(`Missing column: ${name}`);
  if (errors.length) return { rows, errors };
  const seen = new Set(existingSkus.map((s) => s.toUpperCase()));
  lines.slice(1).forEach((line, i) => {
    const cells = line.split(",").map((c) => c.trim());
    const get = (name: string) => cells[idx(name)] ?? "";
    const n = i + 2;
    const sku = get("sku").toUpperCase();
    const base = Number(get("basePrice"));
    const gst = get("gstRate") === "" ? 18 : Number(get("gstRate"));
    const stock = Number(get("stock"));
    if (!get("name")) return void errors.push(`Row ${n}: name is required`);
    if (!sku) return void errors.push(`Row ${n}: sku is required`);
    if (seen.has(sku)) return void errors.push(`Row ${n}: SKU ${sku} already exists`);
    if (!(base > 0)) return void errors.push(`Row ${n}: basePrice must be a positive number`);
    if (!Number.isFinite(gst) || gst < 0 || gst > 100) return void errors.push(`Row ${n}: gstRate must be 0–100`);
    if (!Number.isInteger(stock) || stock < 0) return void errors.push(`Row ${n}: stock must be a whole number`);
    const specs = get("specs").split("|").map((s) => s.trim()).filter(Boolean).map((s): [string, string] => { const k = s.indexOf(":"); return k > 0 ? [s.slice(0, k).trim(), s.slice(k + 1).trim()] : ["Specification", s]; });
    seen.add(sku);
    const category = get("category");
    rows.push({ id: 0, name: get("name"), brand: "AeroPartHub Select", category, basePrice: base, gstRate: gst, price: round2(base * (1 + gst / 100)), description: get("description") || get("name"), rating: 0, reviews: 0, stock, threshold: 5, sku, type: CATEGORY_TYPE[category] ?? "module", specs: specs.length ? specs : [["Specification", "To be added"]] });
  });
  return { rows, errors };
}
