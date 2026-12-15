import type {
  Cart,
  CategoryNode,
  Coupon,
  Deal,
  HeroConfig,
  Home,
  HomeCategory,
  NavItem,
  OrderSupportTicket,
  Product,
  ProductCard,
  ProductQuery,
  Quote,
  ReviewsPage,
  StoreConfig,
  Suggestions,
  Wire,
} from "@aeroparthub/types";
import {
  CATEGORY_BLUEPRINTS,
  CUSTOMER_CATEGORY_BLUEPRINT_NAMES,
  LEGACY_CATEGORY_ORDER,
  SALES_EMAIL,
  SEED_CHAT,
  SUPPORT_EMAIL,
  SUPPORT_PHONE,
} from "@aeroparthub/mock-data";
import type { Policy } from "@aeroparthub/mock-data";
import {
  buildProductReviews,
  getTopLevelCategory,
  mockChatResponse,
  productPhotoFile,
  rankPopularProducts,
} from "@aeroparthub/utils";
import { ApiError } from "./http-core";
import type { ShopApi } from "./shop-api";
import {
  FLAT_SHIPPING_PAISE,
  FREE_SHIPPING_THRESHOLD_PAISE,
  buildDealCard,
  buildMockFacets,
  buildWireHeroDestination,
  computeWireCart,
  findProductByIdOrSlug,
  matchesProductQuery,
  okEnvelope,
  slugify,
  sortProductList,
  toAvailabilityState,
  toProductCard,
  toProductDetail,
} from "./mock-web-helpers";

export type MockShopDeps = {
  wait: () => Promise<void>;
  getProducts: () => Product[];
  setProducts: (next: Product[]) => void;
  getHero: () => HeroConfig;
  getHomeCategories: () => HomeCategory[];
  getPolicies: () => Promise<Record<string, Policy>>;
  getCoupons: () => Promise<Coupon[]>;
  getDeals: () => Promise<Deal[]>;
  getQuotes: () => Quote[];
  setQuotes: (next: Quote[]) => void;
  getTickets: () => OrderSupportTicket[];
  setTickets: (next: OrderSupportTicket[]) => void;
  getCartMap: () => Map<number, number>;
  getCartCoupon: () => { code: string; discountType: "percent" | "flat"; value: number; minOrderPaise: number } | null;
  setCartCoupon: (coupon: { code: string; discountType: "percent" | "flat"; value: number; minOrderPaise: number } | null) => void;
  getCustomerIdentity: () => { name: string; email: string } | null;
};

type StoredReview = ReviewsPage["data"][number];
type StoredMedia = Wire.UploadReviewMediaOut;
type ChatSession = {
  id: string;
  status: string;
  messages: Wire.StartOutMessagesItem[];
};

const POLICY_META: Record<string, { slug: string; linkedFrom: string[] }> = {
  DGCA: { slug: "dgca", linkedFrom: ["product", "footer"] },
  Privacy: { slug: "privacy", linkedFrom: ["auth", "footer"] },
  Returns: { slug: "returns", linkedFrom: ["product", "orders", "footer"] },
  Shipping: { slug: "shipping", linkedFrom: ["cart", "checkout", "footer"] },
};

function buildCategoryTree(products: Product[]): CategoryNode[] {
  const counts = new Map<string, number>();
  for (const p of products) {
    const top = getTopLevelCategory(p);
    counts.set(top, (counts.get(top) ?? 0) + 1);
  }

  const orderedNames = [...new Set([...LEGACY_CATEGORY_ORDER.filter((c) => c !== "Life's Deals"), ...CUSTOMER_CATEGORY_BLUEPRINT_NAMES, ...counts.keys()])];
  return orderedNames.map((name, index) => {
    const bp = CATEGORY_BLUEPRINTS.find((b) => b.name === name || (name === "Motors" && b.name === "Brushless Motors"));
    const slug = slugify(name);
    const matching = products.filter((p) => {
      const top = getTopLevelCategory(p);
      return top === name || (name === "Brushless Motors" && top === "Motors");
    });
    const imgFile = bp ? `aeroparthub-categories-${bp.visualType}.png` : matching[0] ? productPhotoFile(matching[0]) : "aeroparthub-categories-module.png";
    const children = (bp?.children ?? []).map((child, childIdx) => ({
      id: `${slug}-${slugify(child.label)}`,
      name: child.label,
      slug: slugify(`${child.group}-${child.label}`),
      description: `${child.group} · ${child.label}`,
      image: null,
      sortOrder: childIdx,
      enabled: true,
      showOnHome: true,
      parentId: slug,
      children: [],
      specFields: [],
      productCount: matching.length,
      version: 1,
    }));

    return {
      id: slug,
      name,
      slug,
      description: bp?.description ?? `Browse ${name.toLowerCase()} components and systems.`,
      image: { id: `cat-img-${slug}`, url: `/images/${imgFile}`, alt: name, isPrimary: true, sortOrder: 0 },
      sortOrder: index,
      enabled: true,
      showOnHome: index < 6,
      parentId: null,
      children,
      specFields: [],
      productCount: matching.length,
      version: 1,
    };
  });
}

function buildNavigationList(products: Product[]): NavItem[] {
  const tree = buildCategoryTree(products);
  return tree
    .filter((c) => c.productCount > 0 || CUSTOMER_CATEGORY_BLUEPRINT_NAMES.includes(c.name as (typeof CUSTOMER_CATEGORY_BLUEPRINT_NAMES)[number]))
    .slice(0, 12)
    .map((c) => {
      const bp = CATEGORY_BLUEPRINTS.find((b) => b.name === c.name || (c.name === "Motors" && b.name === "Brushless Motors"));
      return {
        name: c.name,
        slug: c.slug,
        image: c.image ?? null,
        subcategories: (bp?.children ?? []).map((child) => ({
          group: child.group,
          label: child.label,
          slug: slugify(`${child.group}-${child.label}`),
        })),
      };
    });
}

export function createMockShopApi(deps: MockShopDeps): ShopApi {
  const customReviews = new Map<number, StoredReview[]>();
  const uploadedMedia = new Map<string, StoredMedia>();
  const conversations = new Map<string, ChatSession>();
  let mediaCounter = 1;
  let reviewCounter = 1;
  let chatCounter = 1;
  let quoteCounter = 1051;

  const currentCart = (): Cart => computeWireCart(deps.getCartMap(), deps.getProducts(), deps.getCartCoupon());

  return {
    async listProducts(q: ProductQuery = {}) {
      await deps.wait();
      const products = deps.getProducts();
      const navItems = buildNavigationList(products);
      const filtered = sortProductList(
        products.filter((p) => matchesProductQuery(p, q, navItems)),
        q.sort ?? "relevance",
        q.q ?? "",
      );

      const limit = Math.min(Math.max(q.limit ?? 24, 1), 100);
      const offset = q.cursor ? Math.max(0, Number.parseInt(q.cursor, 10) || 0) : 0;
      const slice = filtered.slice(offset, offset + limit);
      const nextOffset = offset + slice.length;
      const hasMore = nextOffset < filtered.length;

      const cards = slice.map((p) => toProductCard(p));
      const extraMeta: Record<string, unknown> = {
        pagination: {
          limit,
          nextCursor: hasMore ? String(nextOffset) : null,
          hasMore,
          total: filtered.length,
          totalIsEstimate: false,
        },
      };

      if (q.include?.includes("facets")) {
        extraMeta.facets = buildMockFacets(filtered.length ? filtered : products);
      }
      if (filtered.length === 0) {
        extraMeta.noResults = {
          query: q.q ?? "",
          suggestedProducts: rankPopularProducts(products).slice(0, 4).map((p) => toProductCard(p)),
        };
      }

      return okEnvelope(cards, extraMeta);
    },

    async suggestions(q: string): Promise<Suggestions> {
      await deps.wait();
      const term = q.trim().toLowerCase();
      if (!term) return { products: [], categories: [], brands: [] };
      const products = deps.getProducts();
      const matchedProducts = products
        .filter((p) => `${p.name} ${p.sku} ${p.brand} ${p.category}`.toLowerCase().includes(term))
        .slice(0, 5)
        .map((p) => {
          const card = toProductCard(p);
          return {
            id: card.id,
            slug: card.slug,
            name: card.name,
            brand: card.brand.name,
            category: card.category.name,
            pricePaise: card.price.sellingPaise,
            availability: card.availability.state,
            image: card.primaryImage,
          };
        });
      const categories = [...new Set(products.map(getTopLevelCategory))]
        .filter((name) => name.toLowerCase().includes(term))
        .slice(0, 4)
        .map((name) => ({ name, slug: slugify(name) }));
      const brands = [...new Set(products.map((p) => p.brand))]
        .filter((name) => name.toLowerCase().includes(term))
        .slice(0, 4)
        .map((name) => ({ id: slugify(name), name, slug: slugify(name) }));

      return { products: matchedProducts, categories, brands };
    },

    async getProduct(idOrSlug: string) {
      await deps.wait();
      const products = deps.getProducts();
      const found = findProductByIdOrSlug(products, idOrSlug);
      if (!found) throw new ApiError(404, "PRODUCT_NOT_FOUND", "Product not found");
      return toProductDetail(found, products);
    },

    async getReviews(idOrSlug: string) {
      await deps.wait();
      const found = findProductByIdOrSlug(deps.getProducts(), idOrSlug);
      if (!found) throw new ApiError(404, "PRODUCT_NOT_FOUND", "Product not found");

      const baseReviews: StoredReview[] = buildProductReviews(found).map((r) => ({
        id: `${found.id}-${r.id}`,
        author: { displayName: r.author, initials: r.initials },
        rating: r.rating,
        title: r.title,
        body: r.body,
        verifiedPurchase: r.verified,
        createdAt: new Date(r.date).toISOString(),
        media: r.photos.map((ph, idx) => ({
          id: `${r.id}-ph-${idx}`,
          kind: "image" as const,
          contentType: "image/jpeg",
          url: `/images/${ph.src}`,
        })),
      }));

      const added = customReviews.get(found.id) ?? [];
      const all = [...added, ...baseReviews];
      const distribution: Record<string, number> = { "1": 0, "2": 0, "3": 0, "4": 0, "5": 0 };
      let sum = 0;
      for (const r of all) {
        const bucket = String(Math.min(5, Math.max(1, Math.round(r.rating))));
        distribution[bucket] = (distribution[bucket] ?? 0) + 1;
        sum += r.rating;
      }

      return okEnvelope(all, {
        pagination: { limit: 20, nextCursor: null, hasMore: false },
        summary: {
          average: all.length ? Number((sum / all.length).toFixed(1)) : found.rating,
          count: Math.max(found.reviews, all.length),
          distribution,
        },
      });
    },

    async uploadReviewMedia(file: Blob) {
      await deps.wait();
      const id = `media_mock_${mediaCounter++}`;
      const contentType = (file as File).type || "image/png";
      const kind: "image" | "video" = contentType.startsWith("video/") ? "video" : "image";
      const url = typeof URL !== "undefined" && "createObjectURL" in URL ? URL.createObjectURL(file) : "/images/aeroparthub-complete-review-workbench.jpg";
      const media: StoredMedia = { id, kind, contentType, url };
      uploadedMedia.set(id, media);
      return media;
    },

    async postReview(idOrSlug: string, input: Wire.PostReviewIn) {
      await deps.wait();
      const products = deps.getProducts();
      const found = findProductByIdOrSlug(products, idOrSlug);
      if (!found) throw new ApiError(404, "PRODUCT_NOT_FOUND", "Product not found");

      const identity = deps.getCustomerIdentity();
      if (!identity) throw new ApiError(401, "UNAUTHORIZED", "Please sign in to post a review.");

      const initials = identity.name
        .split(/\s+/)
        .map((w) => w.charAt(0))
        .slice(0, 2)
        .join("")
        .toUpperCase();
      const media = (input.mediaIds ?? []).map((id) => uploadedMedia.get(id)).filter((m): m is StoredMedia => !!m);
      const id = `rev_mock_${reviewCounter++}`;
      const item: StoredReview = {
        id,
        author: { displayName: identity.name, initials: initials || "CU" },
        rating: input.rating,
        title: input.title ?? "",
        body: input.body,
        verifiedPurchase: true,
        createdAt: new Date().toISOString(),
        media,
      };
      customReviews.set(found.id, [item, ...(customReviews.get(found.id) ?? [])]);

      const nextCount = found.reviews + 1;
      const nextRating = Number(((found.rating * found.reviews + input.rating) / nextCount).toFixed(1));
      deps.setProducts(products.map((p) => (p.id === found.id ? { ...p, reviews: nextCount, rating: nextRating } : p)));

      return {
        id,
        rating: input.rating,
        title: input.title ?? "",
        body: input.body,
        verifiedPurchase: true,
        status: "published",
        media,
      };
    },

    async getRelated(idOrSlug: string) {
      await deps.wait();
      const products = deps.getProducts();
      const found = findProductByIdOrSlug(products, idOrSlug);
      if (!found) return [];
      const top = getTopLevelCategory(found);
      const sameCategory = products.filter((p) => p.id !== found.id && getTopLevelCategory(p) === top);
      const fallback = products.filter((p) => p.id !== found.id && getTopLevelCategory(p) !== top);
      return [...sameCategory, ...fallback].slice(0, 4).map((p) => toProductCard(p));
    },

    async getCategories() {
      await deps.wait();
      return buildCategoryTree(deps.getProducts());
    },

    async getNavigation() {
      await deps.wait();
      return buildNavigationList(deps.getProducts());
    },

    async getHome(): Promise<Home> {
      await deps.wait();
      const products = deps.getProducts();
      const heroCfg = deps.getHero();
      const homeCats = deps.getHomeCategories();
      const deals = await deps.getDeals();

      const futureIso = (hoursAhead: number) => new Date(Date.now() + hoursAhead * 3_600_000).toISOString();
      const activeDeals = deals.filter((d) => d.active);
      const todayDealMeta = activeDeals[0];
      const todayProduct =
        (todayDealMeta ? products.find((p) => p.id === todayDealMeta.productId) : undefined) ??
        products.find((p) => p.original && p.original > p.price) ??
        products[0];
      const todayEndsAt = futureIso(14);

      const weekDealProducts = activeDeals
        .slice(1)
        .map((d) => ({ deal: d, product: products.find((p) => p.id === d.productId) }))
        .filter((x): x is { deal: Deal; product: Product } => !!x.product);
      const extraDiscounted = products
        .filter((p) => p.id !== todayProduct?.id && p.original && p.original > p.price && !weekDealProducts.some((w) => w.product.id === p.id))
        .slice(0, Math.max(0, 4 - weekDealProducts.length));

      const weekDeals = [
        ...weekDealProducts.map(({ deal, product }) => ({
          deal: {
            id: deal.id,
            name: deal.name,
            placement: "week_deal",
            discountType: deal.kind === "percent" ? "percentage" : "amount",
            value: deal.value,
            endsAt: futureIso(72),
          },
          product: buildDealCard(product, deal.id, deal.name, futureIso(72)),
        })),
        ...extraDiscounted.map((product, idx) => ({
          deal: {
            id: `dl-auto-${idx + 1}`,
            name: "Weekly pick",
            placement: "week_deal",
            discountType: "percentage",
            value: 15,
            endsAt: futureIso(72),
          },
          product: buildDealCard(product, `dl-auto-${idx + 1}`, "Weekly pick", futureIso(72)),
        })),
      ];

      return {
        version: 1,
        serverTime: new Date().toISOString(),
        hero: {
          sectionTemplate: heroCfg.sectionTemplate,
          cards: heroCfg.cards.map((c, idx) => ({
            id: `hero-card-${idx + 1}`,
            eyebrow: c.eyebrow,
            headline: c.headline,
            accent: c.accent,
            description: c.description,
            ctaLabel: c.cta,
            cardTemplate: c.cardTemplate,
            enabled: true,
            sortOrder: idx,
            destination: buildWireHeroDestination(c.destination),
            image: {
              id: `hero-img-${idx + 1}`,
              url: c.image.startsWith("/") ? c.image : `/images/${c.image}`,
              alt: c.headline,
            },
          })),
        },
        categories: homeCats.map((c, idx) => ({
          id: c.id,
          categoryId: c.id,
          label: c.label,
          enabled: c.visible,
          sortOrder: idx,
          destination: { type: "category", value: slugify(c.name) },
          image: {
            id: `home-cat-img-${c.id}`,
            url: c.image.startsWith("/") ? c.image : `/images/${c.image}`,
            alt: c.label,
          },
        })),
        todaysDeal: todayProduct
          ? {
              deal: {
                id: todayDealMeta?.id ?? "dl-today",
                name: todayDealMeta?.name ?? "Today’s Deal",
                placement: "todays_deal",
                discountType: todayDealMeta?.kind === "flat" ? "amount" : "percentage",
                value: todayDealMeta?.value ?? 15,
                endsAt: todayEndsAt,
              },
              product: buildDealCard(todayProduct, todayDealMeta?.id ?? "dl-today", todayDealMeta?.name ?? "Today’s Deal", todayEndsAt),
            }
          : null,
        weekDeals,
        popularProducts: rankPopularProducts(products).slice(0, 8).map((p) => toProductCard(p)),
        benefits: [
          { icon: "truck", title: "Fast Dispatch", text: "Tracked delivery options at checkout" },
          { icon: "shield", title: "Secure Payments", text: "Safe checkout, every time" },
          { icon: "lifebuoy", title: "Expert Support", text: "Help when you need it" },
          { icon: "rotate", title: "Easy Replacements", text: "Helpful, clear support" },
        ],
      };
    },

    async getConfig(): Promise<StoreConfig> {
      await deps.wait();
      return {
        freeShippingThresholdPaise: FREE_SHIPPING_THRESHOLD_PAISE,
        replacementWindowDays: 7,
        supportEmail: SUPPORT_EMAIL,
        salesEmail: SALES_EMAIL,
        supportPhone: SUPPORT_PHONE,
        taxInclusivePrices: true,
        paymentMethods: ["UPI", "Card", "Netbanking"],
        currency: "INR",
      };
    },

    async checkDelivery(idOrSlug: string, postalCode: string, quantity = 1) {
      await deps.wait();
      const found = findProductByIdOrSlug(deps.getProducts(), idOrSlug);
      if (!found) throw new ApiError(404, "PRODUCT_NOT_FOUND", "Product not found");
      const clean = postalCode.trim();
      const serviceable = /^\d{6}$/.test(clean) && clean !== "000000";
      const linePaise = found.price * 100 * Math.max(1, quantity);
      const freeShipping = linePaise >= FREE_SHIPPING_THRESHOLD_PAISE;
      const from = new Date(Date.now() + 2 * 86_400_000).toISOString().slice(0, 10);
      const to = new Date(Date.now() + 5 * 86_400_000).toISOString().slice(0, 10);
      return {
        productId: String(found.id),
        quantity,
        postalCode: clean,
        serviceable,
        etaDays: serviceable ? { min: 2, max: 5 } : null,
        estimatedDelivery: serviceable ? { from, to } : null,
        reason: serviceable ? null : "Delivery is currently unavailable for this pincode.",
        shippingPaise: serviceable ? (freeShipping ? 0 : FLAT_SHIPPING_PAISE) : null,
        freeShipping,
        weightGrams: 450 * quantity,
        freeShippingThresholdPaise: FREE_SHIPPING_THRESHOLD_PAISE,
        singleOption: true,
      };
    },

    async startConversation() {
      await deps.wait();
      const products = deps.getProducts();
      const id = `conv_mock_${chatCounter++}`;
      const messages: Wire.StartOutMessagesItem[] = SEED_CHAT.map((m, idx) => ({
        id: `msg_seed_${idx + 1}`,
        seq: idx + 1,
        role: m.role,
        kind: "text",
        text: m.text,
        products: (m.productIds ?? [])
          .map((pid) => products.find((p) => p.id === pid))
          .filter((p): p is Product => !!p)
          .map((p) => toProductCard(p)),
        createdAt: new Date().toISOString(),
      }));
      const session: ChatSession = { id, status: "active", messages };
      conversations.set(id, session);
      return { id, status: session.status, messages, chatToken: `tok_${id}` };
    },

    async sendMessage(conversationId: string, text: string) {
      await deps.wait();
      const products = deps.getProducts();
      const session = conversations.get(conversationId);
      const reply = mockChatResponse(text, products);
      const cards = (reply.productIds ?? [])
        .map((pid) => products.find((p) => p.id === pid))
        .filter((p): p is Product => !!p)
        .map((p) => ({ ...toProductCard(p), canonicalUrl: `/products/${toProductCard(p).slug}` }));
      const nextSeq = (session?.messages.length ?? 0) + 1;
      const msg: Wire.SendOutMessage = {
        id: `msg_mock_${Date.now().toString(36)}`,
        seq: nextSeq,
        role: "assistant",
        kind: "text",
        text: reply.text,
        products: cards,
        createdAt: new Date().toISOString(),
      };
      if (session) session.messages.push(msg);
      return {
        message: msg,
        handoff: null,
        signInRequired: false,
        conversationStatus: session?.status ?? "active",
      };
    },

    async streamMessage(conversationId: string, text: string, onDelta: (deltaText: string) => void) {
      const res = await this.sendMessage(conversationId, text);
      if (res.message.text) onDelta(res.message.text);
      return res;
    },

    async handoff(conversationId: string, summary?: string) {
      await deps.wait();
      const session = conversations.get(conversationId);
      if (session) session.status = "handed_off";
      const identity = deps.getCustomerIdentity();
      const ticketReference = `TKT-${String(Date.now()).slice(-6)}`;
      const ticket: OrderSupportTicket = {
        id: ticketReference,
        orderId: "CHAT-ASSIST",
        customer: identity?.name ?? "Guest builder",
        email: identity?.email ?? "guest@aeroparthub.co",
        issue: summary?.trim() || "Product guide handoff",
        status: "Open",
        time: "Just now",
      };
      deps.setTickets([ticket, ...deps.getTickets()]);
      return {
        ticketReference,
        contactPhone: SUPPORT_PHONE,
        conversationStatus: "handed_off",
      };
    },

    async listPolicies() {
      await deps.wait();
      const policies = await deps.getPolicies();
      const today = new Date().toISOString().slice(0, 10);
      return Object.entries(policies).map(([key, p]) => {
        const meta = POLICY_META[key] ?? { slug: slugify(key), linkedFrom: ["footer"] };
        return {
          slug: meta.slug,
          title: p.title,
          lastUpdated: today,
          url: `/policies#${meta.slug}`,
          linkedFrom: meta.linkedFrom,
        };
      });
    },

    async getPolicy(slug: string) {
      await deps.wait();
      const policies = await deps.getPolicies();
      const entry = Object.entries(policies).find(([key]) => (POLICY_META[key]?.slug ?? slugify(key)) === slug);
      if (!entry) throw new ApiError(404, "POLICY_NOT_FOUND", "Policy not found");
      const [key, p] = entry;
      const meta = POLICY_META[key] ?? { slug: slugify(key), linkedFrom: ["footer"] };
      const today = new Date().toISOString().slice(0, 10);
      return {
        slug: meta.slug,
        title: p.title,
        body: [p.summary, ...p.details].join("\n\n"),
        version: 1,
        lastUpdated: today,
        effectiveOn: today,
        facts: [],
        url: `/policies#${meta.slug}`,
        linkedFrom: meta.linkedFrom,
      };
    },

    async quoteInfo() {
      await deps.wait();
      return {
        slaHours: 24,
        slaText: "Usually replies within 1 business day",
        message: "Tell our builders what you need for bulk or custom-build pricing.",
        timelines: ["within_2_weeks", "within_1_month", "within_3_months", "flexible"],
        fields: [
          { name: "company", required: true },
          { name: "contactName", required: true },
          { name: "phone", required: true },
          { name: "email", required: true },
        ],
        customBuildNote: "Describe frame size, payload, flight time, or voltage targets.",
      };
    },

    async submitQuote(q: Wire.QuoteIn) {
      await deps.wait();
      const products = deps.getProducts();
      const items = q.items ?? [];
      const first = items[0];
      const matched = first?.productId ? findProductByIdOrSlug(products, first.productId) : undefined;
      const totalQty = items.reduce((sum, i) => sum + (i.quantity || 0), 0) || q.quantity || 1;
      const productLabel = matched?.name ?? first?.description ?? "Custom build";
      const reference = `BQ-${quoteCounter++}`;
      const quote: Quote = {
        id: reference,
        company: q.company,
        contact: q.contactName,
        product: items.length > 1 ? `${productLabel} (+${items.length - 1} more)` : productLabel,
        quantity: totalQty,
        timeline: (q.timeline ?? "flexible").replace(/_/g, " "),
        date: "Today",
        status: "Needs review",
        gstin: q.gstin ?? "",
        email: q.email,
        phone: q.phone,
        notes: q.notes ?? "",
        deliveryLocation: q.deliveryLocation ?? "India",
      };
      deps.setQuotes([quote, ...deps.getQuotes()]);
      return { reference, status: quote.status };
    },

    async getCart() {
      await deps.wait();
      return currentCart();
    },

    async addToCart(productId: string, quantity = 1) {
      await deps.wait();
      const found = findProductByIdOrSlug(deps.getProducts(), productId);
      if (!found) throw new ApiError(404, "PRODUCT_NOT_FOUND", "Product not found");
      if (found.stock <= 0 && !found.preOrder) {
        throw new ApiError(409, "STOCK_UNAVAILABLE", `${found.name} is currently out of stock.`);
      }
      const cart = deps.getCartMap();
      const next = (cart.get(found.id) ?? 0) + Math.max(1, quantity);
      const maxQty = found.stock > 0 ? found.stock : 10;
      if (next > maxQty) throw new ApiError(409, "STOCK_UNAVAILABLE", `Only ${maxQty} left in stock.`);
      cart.set(found.id, next);
      return currentCart();
    },

    async setCartQuantity(lineId: string, quantity: number) {
      await deps.wait();
      const pid = Number(lineId.replace(/^line-/, ""));
      const found = deps.getProducts().find((p) => p.id === pid);
      if (!found) throw new ApiError(404, "LINE_NOT_FOUND", "Cart item not found");
      const cart = deps.getCartMap();
      if (quantity <= 0) {
        cart.delete(pid);
      } else {
        const maxQty = found.stock > 0 ? found.stock : 10;
        if (quantity > maxQty) throw new ApiError(409, "STOCK_UNAVAILABLE", `Only ${maxQty} left in stock.`);
        cart.set(pid, quantity);
      }
      return currentCart();
    },

    async removeCartLine(lineId: string) {
      await deps.wait();
      const pid = Number(lineId.replace(/^line-/, ""));
      deps.getCartMap().delete(pid);
      return currentCart();
    },

    async clearCart() {
      await deps.wait();
      deps.getCartMap().clear();
      deps.setCartCoupon(null);
      return currentCart();
    },

    async applyCoupon(code: string) {
      await deps.wait();
      const normalized = code.trim().toUpperCase();
      const coupons = await deps.getCoupons();
      const matched = coupons.find((c) => c.code.toUpperCase() === normalized && c.active);
      if (!matched) {
        throw new ApiError(422, "COUPON_INVALID", "That coupon code is invalid or expired. Try BUILD10 or ZEP10.");
      }
      const cart = currentCart();
      const minOrderPaise = matched.minOrder * 100;
      if (cart.totals.subtotalPaise < minOrderPaise) {
        throw new ApiError(
          422,
          "COUPON_MIN_ORDER",
          `Add ₹${Math.ceil((minOrderPaise - cart.totals.subtotalPaise) / 100)} more to apply ${matched.code}.`,
        );
      }
      deps.setCartCoupon({
        code: matched.code,
        discountType: matched.kind,
        value: matched.value,
        minOrderPaise,
      });
      return currentCart();
    },

    async removeCoupon() {
      await deps.wait();
      deps.setCartCoupon(null);
      return currentCart();
    },

    async mergeCart() {
      await deps.wait();
      return currentCart();
    },
  };
}
