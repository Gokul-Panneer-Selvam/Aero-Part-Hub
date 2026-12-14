import { ApiError } from "./http-core";
import { POLICIES, seedAbandonedCarts, seedCoupons, seedDeals, seedIncomingStock, seedStaff } from "@aeroparthub/mock-data";
import type { AbandonedCart, BroadcastRecord, CategoryEntry, Coupon, Deal, HeroConfig, HomeCategory, IncomingStock, PolicyMap, Product, StaffMember } from "@aeroparthub/types";
import type { ApiClient } from "./types";

const clone = <T,>(value: T): T => JSON.parse(JSON.stringify(value)) as T;
const nowLabel = () => `${new Date().toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })}`;

export type AdminDeps = {
  wait: () => Promise<void>;
  getProducts: () => Product[];
  setProducts: (products: Product[]) => void;
  log: (action: string, detail: string) => void;
  getHero: () => HeroConfig;
  setHero: (hero: HeroConfig) => void;
  getHomeCategories: () => HomeCategory[];
  setHomeCategories: (list: HomeCategory[]) => void;
};

type AdminMethods = Pick<ApiClient,
  | "listCoupons" | "saveCoupon" | "listDeals" | "saveDeal" | "listAbandonedCarts" | "remindAbandonedCart" | "listBroadcasts" | "sendBroadcast"
  | "listStaff" | "saveStaff" | "listIncomingStock" | "recordIncomingStock" | "importProducts" | "saveHero" | "saveHomeCategories" | "listCategoryEntries" | "saveCategoryEntry" | "getPolicies" | "savePolicy">;

/** In-memory marketing / staff / stock-receipt / settings operations for the admin console. */
export function createAdminApi(deps: AdminDeps): AdminMethods {
  let coupons: Coupon[] = clone(seedCoupons);
  let deals: Deal[] = clone(seedDeals);
  let carts: AbandonedCart[] = clone(seedAbandonedCarts);
  let broadcasts: BroadcastRecord[] = [];
  let staff: StaffMember[] = clone(seedStaff);
  let incoming: IncomingStock[] = clone(seedIncomingStock);
  let policies: PolicyMap = clone(POLICIES);
  let categoryEntries: CategoryEntry[] = [];
  let counter = 100;
  const id = (prefix: string) => `${prefix}-${++counter}`;
  const { wait, log } = deps;

  return {
    async listCoupons() { await wait(); return clone(coupons); },
    async saveCoupon(input) {
      await wait();
      const code = input.code.trim().toUpperCase();
      const existing = input.id ? coupons.find((c) => c.id === input.id) : undefined;
      if (!existing && coupons.some((c) => c.code === code)) throw new ApiError(409, "COUPON_EXISTS", `Coupon ${code} already exists`);
      const saved: Coupon = { ...input, code, id: existing?.id ?? id("cp"), used: existing?.used ?? 0 };
      coupons = existing ? coupons.map((c) => (c.id === saved.id ? saved : c)) : [saved, ...coupons];
      log(existing ? "Updated coupon" : "Created coupon", `${saved.code} · ${saved.kind === "percent" ? `${saved.value}%` : `₹${saved.value}`} off`);
      return clone(saved);
    },

    async listDeals() { await wait(); return clone(deals); },
    async saveDeal(input) {
      await wait();
      const existing = input.id ? deals.find((d) => d.id === input.id) : undefined;
      const saved: Deal = { ...input, id: existing?.id ?? id("dl") };
      deals = existing ? deals.map((d) => (d.id === saved.id ? saved : d)) : [saved, ...deals];
      log(existing ? "Updated deal" : "Created deal", saved.name);
      return clone(saved);
    },

    async listAbandonedCarts() { await wait(); return clone(carts); },
    async remindAbandonedCart(cartId) {
      await wait();
      const cart = carts.find((c) => c.id === cartId);
      if (!cart) throw new ApiError(404, "CART_NOT_FOUND", "Cart not found");
      const next = { ...cart, reminded: true };
      carts = carts.map((c) => (c.id === cartId ? next : c));
      log("Sent cart reminder", `${cart.customer} · ₹${cart.value}`);
      return clone(next);
    },

    async listBroadcasts() { await wait(); return clone(broadcasts); },
    async sendBroadcast(input) {
      await wait();
      const recipients = input.audience === "All customers" ? 4 : input.audience === "Business buyers" ? 2 : 1;
      const record: BroadcastRecord = { ...input, id: id("bc"), at: nowLabel(), recipients };
      broadcasts = [record, ...broadcasts];
      log("Sent offer broadcast", `${input.channel} · ${input.audience} · ${input.subject}`);
      return clone(record);
    },

    async listStaff() { await wait(); return clone(staff); },
    async saveStaff(input) {
      await wait();
      const existing = input.id ? staff.find((s) => s.id === input.id) : undefined;
      if (!existing && staff.some((s) => s.email.toLowerCase() === input.email.toLowerCase())) throw new ApiError(409, "STAFF_EMAIL_TAKEN", "A teammate with this email already exists");
      const saved: StaffMember = { ...input, id: existing?.id ?? id("st") };
      staff = existing ? staff.map((s) => (s.id === saved.id ? saved : s)) : [...staff, saved];
      log(existing ? "Updated staff" : "Invited staff", `${saved.name} · ${saved.roles.join(", ")}${saved.active ? "" : " · deactivated"}`);
      return clone(saved);
    },

    async listIncomingStock() { await wait(); return clone(incoming); },
    async recordIncomingStock(input) {
      await wait();
      const products = deps.getProducts();
      const product = products.find((p) => p.id === input.productId);
      if (!product) throw new ApiError(404, "PRODUCT_NOT_FOUND", "Product not found");
      if (!(input.quantity > 0)) throw new ApiError(422, "VALIDATION_FAILED", "Quantity must be greater than zero");
      deps.setProducts(products.map((p) => (p.id === product.id ? { ...p, stock: p.stock + input.quantity } : p)));
      const record: IncomingStock = { id: id("in"), productId: product.id, productName: product.name, quantity: input.quantity, supplier: input.supplier, at: nowLabel() };
      incoming = [record, ...incoming];
      log("Recorded incoming stock", `${input.quantity} units of ${product.name}`);
      return clone(record);
    },
    async importProducts(rows) {
      await wait();
      const products = deps.getProducts();
      let nextId = Math.max(0, ...products.map((p) => p.id));
      deps.setProducts([...products, ...rows.map((r) => ({ ...r, id: ++nextId }))]);
      log("Bulk imported products", `${rows.length} products`);
      return rows.length;
    },

    async saveHero(config) { await wait(); deps.setHero(clone(config)); log("Published hero content", config.cards[0]?.headline ?? "Hero"); },
    async saveHomeCategories(list) { await wait(); deps.setHomeCategories(clone(list)); log("Updated homepage categories", `${list.filter((c) => c.visible).length} visible`); },

    async listCategoryEntries() { await wait(); return clone(categoryEntries); },
    async saveCategoryEntry(input) {
      await wait();
      const name = input.name.trim();
      if (!name) throw new ApiError(422, "VALIDATION_FAILED", "Enter a name.");
      if (input.description.length > 500) throw new ApiError(422, "VALIDATION_FAILED", "Keep the description under 500 characters.");
      const entry: CategoryEntry = { ...input, name, description: input.description.trim(), id: input.id ?? `custom:${++counter}` };
      const clash = categoryEntries.some((e) => e.id !== entry.id && e.parent === entry.parent && e.name.toLowerCase() === name.toLowerCase());
      if (clash) throw new ApiError(409, "CATEGORY_EXISTS", "A category with this name already exists here.");
      categoryEntries = categoryEntries.some((e) => e.id === entry.id) ? categoryEntries.map((e) => (e.id === entry.id ? entry : e)) : [...categoryEntries, entry];
      log(input.id ? "Updated category" : "Added category", entry.parent ? `${entry.parent} › ${name}` : name);
      return clone(categoryEntries);
    },

    async getPolicies() { await wait(); return clone(policies); },
    async savePolicy(key, policy) { await wait(); policies = { ...policies, [key]: clone(policy) }; log("Updated policy page", policy.title); return clone(policies); },
  };
}
