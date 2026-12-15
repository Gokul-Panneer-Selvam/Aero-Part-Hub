import { z } from "zod";

/* ───────────── Catalog ───────────── */

export const productTypeSchema = z.enum(["drone", "battery", "motor", "charger", "module", "toy"]);
export type ProductType = z.infer<typeof productTypeSchema>;

export const productSchema = z.object({
  id: z.number(),
  name: z.string(),
  brand: z.string(),
  category: z.string(),
  subcategory: z.string().optional(),
  modelNumber: z.string().optional(),
  mpn: z.string().optional(),
  publishedAt: z.string().optional(),
  popularityScore: z.number().optional(),
  basePrice: z.number().optional(),
  gstRate: z.number().optional(),
  description: z.string().optional(),
  price: z.number(),
  original: z.number().optional(),
  rating: z.number(),
  reviews: z.number(),
  stock: z.number(),
  threshold: z.number(),
  sku: z.string(),
  type: productTypeSchema,
  specs: z.array(z.tuple([z.string(), z.string()])),
  bestSeller: z.boolean().optional(),
  preOrder: z.boolean().optional(),
});
export type Product = z.infer<typeof productSchema>;

export type CategoryChildSeed = { group: string; label: string };
export type CategoryBlueprint = {
  name: string;
  visualType: ProductType;
  description: string;
  children: CategoryChildSeed[];
  specifications: string[];
  units: string;
  filters: string[];
};

export type CategoryItem = {
  key: string;
  group: string;
  label: string;
  subcategory: string;
  product?: Product;
};
export type CategorySection = {
  name: string;
  type: ProductType;
  visualType: ProductType;
  description: string;
  products: Product[];
  specifications: string[];
  units: string;
  filters: string[];
  items: CategoryItem[];
};
export type NavigationCategory = { name: string; categoryName: string; subcategories: string[] };

/** An admin edit of the category tree: a new category/sub-category, or a changed description on a built-in one. `parent` is the category name for a sub-category. */
export type CategoryEntry = { id: string; parent: string | null; name: string; description: string; custom: boolean };

export type HomeCategory = { id: string; name: string; label: string; image: string; visible: boolean };

export type Review = {
  id: string;
  author: string;
  initials: string;
  title: string;
  body: string;
  rating: number;
  date: string;
  verified: boolean;
  photos: { src: string; alt: string }[];
};

/* ───────────── Catalog query (URL-driven) ───────────── */

export type DiscoverySource = "search" | "category" | "subcategory" | "popular" | "discover" | "browse";
export type ProductSort = "relevance" | "popular" | "newest" | "price-asc" | "price-desc" | "rating";
export type NumericRange = { min: number | null; max: number | null };
export type NumericFilterState = Record<string, NumericRange>;

export type CatalogQuery = {
  source: DiscoverySource;
  q: string;
  category: string; // "All gear" when unset
  subcategories: string[];
  sort: ProductSort;
  page: number;
  brands: string[];
  availability: string[];
  minPrice: number | null;
  maxPrice: number | null;
  specs: Record<string, string[]>;
  specRanges: NumericFilterState;
};

/* ───────────── Account ───────────── */

export type AddressType = "Home" | "Office" | "Warehouse" | "Other";
export type Address = {
  id: number;
  recipient: string;
  phone: string;
  line1: string;
  line2: string;
  city: string;
  state: string;
  postalCode: string;
  type: AddressType;
  isDefault: boolean;
};
export type UserProfile = {
  firstName: string;
  lastName: string;
  email: string;
  mobile: string;
  alternateContact: string;
  accountType: "B2C" | "B2B";
};

/* ───────────── Orders ───────────── */

export type ManualCourierOption =
  | "DTDC"
  | "Delhivery"
  | "Blue Dart"
  | "ST Courier"
  | "Professional Couriers"
  | "India Post"
  | "Other Courier";

export type ManualShipmentRecord = {
  id?: string;
  courierCompany: string;
  awb: string;
  trackingUrl?: string;
  dispatchDate?: string;
  expectedDeliveryDate?: string;
  remarks?: string;
  notifiedAt?: string;
  notificationEmailPreview?: string;
};

export type ManualShipmentInput = {
  courierCompany: ManualCourierOption | string;
  customCourierName?: string;
  awb: string;
  trackingUrl?: string;
  dispatchDate: string;
  expectedDeliveryDate: string;
  remarks?: string;
};

export type PaymentAttempt = { method: string; status: string; reference: string; amount: number; at: string };
export type StoreOrder = {
  id: string;
  customer: string;
  customerEmail?: string;
  date: string;
  total: number;
  status: string;
  payment: string;
  item: string;
  track: string;
  shipment?: ManualShipmentRecord | null;
  paymentAttempts?: PaymentAttempt[];
};
export type OrderLine = { key: string; quantity: number; name: string; product: Product | null };
export type PlacedOrder = {
  reference: string;
  total: number;
  method: string;
  email: string;
  shippingAddress: Address;
  billingAddress: Address;
};
export type OrderSupportTicket = {
  id: string;
  orderId: string;
  customer: string;
  email: string;
  issue: string;
  status: "Open" | "Waiting" | "Resolved";
  time: string;
};
export type ReplacementDraft = { reason: string; description: string; mediaFiles: string[] };
export type ReplacementRequest = ReplacementDraft & {
  id: string;
  replacementOrderId: string;
  orderId: string;
  customer: string;
  product: string;
  status: "Request raised" | "Replacement approved" | "Information needed";
  submittedAt: string;
};
export type SubmittedOrderReview = {
  orderId: string;
  itemKey: string;
  product: Product | null;
  productName: string;
  rating: number;
  comment: string;
};

/* ───────────── Quotes, chat, policies ───────────── */

export type Quote = {
  id: string;
  company: string;
  contact: string;
  product: string;
  quantity: number;
  timeline: string;
  date: string;
  status: string;
  gstin: string;
  email: string;
  phone: string;
  notes: string;
  deliveryLocation: string;
};
export type QuoteRequestInput = Omit<Quote, "id" | "date" | "status">;

export type ChatMessage = { role: "assistant" | "user"; text: string; productIds?: number[] };

export type HeroCardTemplate = "overlay" | "split" | "centered" | "minimal";
export type HeroSectionTemplate = "classic" | "framed" | "wide" | "showcase";
export type HeroContent = {
  eyebrow: string;
  headline: string;
  accent: string;
  description: string;
  cta: string;
  destination: string;
  image: string;
  cardTemplate: HeroCardTemplate;
};
export type HeroConfig = { cards: HeroContent[]; sectionTemplate: HeroSectionTemplate };

/* ───────────── Auth (mock) ───────────── */

export const loginInputSchema = z.object({ identifier: z.string().min(3), password: z.string().min(6) });
export type LoginInput = z.infer<typeof loginInputSchema>;

/* ───────────── Admin ───────────── */

export type AdminRole = "Owner/Admin" | "Inventory Manager" | "Order Manager" | "Support";
export const ADMIN_ROLES: AdminRole[] = ["Owner/Admin", "Inventory Manager", "Order Manager", "Support"];
export type AdminSession = { name: string; email: string; role: AdminRole };
export type Customer = { name: string; email: string; orders: number; value: number; type: "B2C" | "B2B"; initials: string };
export const adminLoginSchema = z.object({ email: z.string().email(), password: z.string().min(6) });

export * from "./admin";
/** The backend's camelCase request/response shapes (generated: apt-backend/scripts/gen_ts_types.py). */
export * as Wire from "./wire";
export * from "./domain";
