# AeroPartHub E-commerce — Front-end Architecture

> Single source of truth for **how this repo is organised, why, and the rules every contributor (human or AI) must follow.**
> Update this file in the same PR as any structural change.

---

## 1. Goal & scope

Build the **customer-facing** AeroPartHub storefront for **web (Next.js)** and **mobile (React Native / Expo)**, starting with **mock data** and swapping in a real backend later without touching UI code.

| In scope | Out of scope (for now) |
|---|---|
| **Admin console** (web `apps/admin` + mobile `src/app/admin`): all 27 pages of the design's console in 10 groups, role-based menus, audit log |
| Storefront home, categories, catalog/search/filters, product detail | Real backend integrations (email/WhatsApp sending, payments, staff auth), image uploads, category/brand editing |
| Cart, checkout (mock payment), order success | Real payments, real auth, real backend |
| Orders & tracking, replacement / support request | Role switcher (Owner/Admin, Inventory, Order Manager, Support) |
| Wishlist, account (profile, addresses, notifications, password) | |
| Auth flows (login, signup, OTP, forgot / reset password) — mocked | |
| Product guide assistant (floating + page), bulk quote form, contact, policies | |

**Design source of truth:** the Replit export in `../apt-project-source`
(`artifacts/aeroparthub-admin-app/src/components/customer/Application.tsx|css`, `components/auth/AuthExperience.tsx|css`, `public/images/*`).
The web app reuses the design's CSS class system (`za-*`) so the UI is pixel-faithful; mobile re-implements the same screens natively with the shared design tokens.

> "Business Buyer" in the design is the same shell as "Customer" — it is **not** a separate app. It only changes the copy of a few menu labels, so we treat it as a customer attribute (`accountType: "B2C" | "B2B"`).

---

## 2. Tech stack & decisions

| Concern | Choice | Why |
|---|---|---|
| Monorepo | **npm workspaces** (hoisted `node_modules`) | No global tool needed; hoisted layout is what Metro (Expo) expects; Turborepo can be added later without restructuring. (We first proposed pnpm; npm was chosen because pnpm isn't installed here and Expo prefers hoisting.) |
| Web | **Next.js 16 (App Router, Turbopack) + React 19.3 + TypeScript** | SEO + SSR/ISR for product & category pages, file-based routing, image optimisation. |
| Mobile | **Expo SDK 58 + Expo Router + React Native 0.88 + TypeScript** | Same file-based routing mental model as Next; OTA updates; one toolchain. |
| Server state | **TanStack Query** | Identical on web & native → the whole `data` package is shared. |
| Client state | **Zustand** (+ `persist`) | Tiny; storage adapter is injected (`localStorage` on web, `AsyncStorage` on native). |
| Validation | **Zod** | One schema validates mock API responses, forms and (later) real API responses. |
| Styling – web | **Plain CSS from the design (`za-*` classes) + CSS variables** | Keeps the design exact; no re-interpretation risk. New components follow the same `za-` BEM-ish naming. |
| Styling – mobile | **`StyleSheet` + `@aeroparthub/design-tokens`** | No extra runtime; tokens guarantee colour/spacing parity with web. |
| Icons | `lucide-react` (web) / `lucide-react-native` (mobile) | Same icon names as the design. |
| Data source | **Mock API behind an interface** (`ApiClient`) | UI never knows whether data is mock or real. |

### Key design decisions

1. **Don't port the god-component.** The design is one 2,300-line `Application()` closure with 150+ `useState`s. We split it by **feature**, move *pure logic* to `packages/utils`, *shared state* to `packages/store`, *data access* to `packages/data`, and keep only *UI state* local to the component that needs it.
2. **URL is the source of truth for navigation & catalog state.** The design hand-rolls `window.history` + `?page=` routing. We replace that with real routes (`/products/[id]`) and `searchParams` for catalog filters (`q`, `category`, `subcategory`, `sort`, `page`, `brand`, `availability`, `minPrice`, `maxPrice`, `specs`, `specRanges`, `source`) — same param names as the design, so deep links match.
3. **Mock → real swap is one line.** `packages/api-client` exports an `ApiClient` interface, a `mockApi` (in-memory, simulated latency) and an `httpApi` stub. `createApiClient()` picks based on `NEXT_PUBLIC_API_MODE` / `EXPO_PUBLIC_API_MODE`.
4. **Catalog filtering lives in `packages/utils` as pure functions** (`filterCatalog`, `buildFacets`, `sortProducts`, `getProductPriceBreakdown`…) lifted from the design. Today they run on the client over the mock list; later the same signature can be satisfied by the server.
5. **Shared packages ship TypeScript source, no build step.** Next uses `transpilePackages`; Metro compiles workspace TS natively. Packages must not import `react-dom`, `react-native`, `next/*` or `expo-*`.
6. **One React version across the repo** (pinned with root `overrides`) to avoid duplicate-React "invalid hook call" errors between Next and Expo. Shared packages declare `react` as a `peerDependency`.
7. **Money is stored as integer rupees** (as in the design) and formatted only in `utils/money`. GST breakdown (CGST/SGST/IGST) is computed, never stored.
8. **Persisted client state** (cart, wishlist, notification channel, recently viewed) uses Zustand `persist`; everything else is server state or ephemeral UI state.

---

## 3. Repository layout

```
apt-ecommerce/
├── ARCHITECTURE.md              ← this file
├── README.md                    ← how to run
├── package.json                 ← workspaces + scripts + react overrides
├── tsconfig.base.json           ← shared TS config + path aliases
├── .gitignore  .npmrc  .env.example
│
├── apps/
│   ├── web/                     ← Next.js storefront
│   │   ├── public/images/       ← product, category, hero, logo assets (from design)
│   │   ├── next.config.mjs
│   │   └── src/
│   │       ├── app/             ← ROUTES ONLY (thin: fetch/compose, no business logic)
│   │       │   ├── layout.tsx            fonts, <Providers>, <StoreShell>
│   │       │   ├── page.tsx              Home
│   │       │   ├── products/page.tsx           Catalog / search / popular / discover
│   │       │   ├── products/[id]/page.tsx      Product detail
│   │       │   ├── categories/page.tsx         Explore categories
│   │       │   ├── cart/page.tsx
│   │       │   ├── checkout/page.tsx
│   │       │   ├── order-success/page.tsx
│   │       │   ├── wishlist/page.tsx
│   │       │   ├── account/page.tsx            Profile & addresses
│   │       │   ├── account/orders/page.tsx     Orders & tracking
│   │       │   ├── assistant/page.tsx          Product guide (full page)
│   │       │   ├── quotes/page.tsx             Bulk & custom quote
│   │       │   ├── contact/page.tsx
│   │       │   ├── policies/page.tsx           Policies & compliance
│   │       │   └── (auth)/                     login, signup/*, forgot/reset-password
│   │       ├── components/
│   │       │   ├── layout/       Header, CategoryNav, Footer, StoreShell, FloatingAssistant, Toaster
│   │       │   └── common/       PageButton, Status, Heading, ProductVisual, ProductCard
│   │       ├── features/         ← one folder per domain; UI + feature-local hooks
│   │       │   ├── home/  catalog/  categories/  product/  cart/  checkout/
│   │       │   ├── orders/  account/  auth/  assistant/  quotes/  policies/
│   │       ├── hooks/            web-only hooks (useCatalogParams, useScrollTop…)
│   │       ├── lib/              web-only helpers (routes.ts, providers, storage adapter)
│   │       └── styles/           reset.css (Tailwind-preflight equivalent), storefront.css + storefront-extras.css + hero.css + auth.css (from the design), overrides.css (documented deviations)
│   │
│   ├── admin/                   ← Next.js admin console (port 3100): src/app/(console)/* routes, src/features/*, shared design CSS, auth guard in components/AdminShell.tsx
│   │
│   └── mobile/                  ← Expo (Expo Router, SDK 58 template layout: code lives in src/)
│       ├── src/app/              ← ROUTES ONLY. No bottom tabs: the layout mirrors the web app's phone view
│       │   ├── _layout.tsx             fonts (DM Sans / Space Grotesk), providers, Stack, floating assistant, toast
│       │   ├── index.tsx               Home (hero, category tiles, deals, popular, discover, benefits)
│       │   ├── products/index.tsx      catalog (2-column cards, Filters sheet, Sort sheet)   product/[id].tsx
│       │   ├── categories  cart  wishlist  account  checkout (3 steps)  order-success  orders/{index,[id]}
│       │   ├── quotes  help  policies  assistant (modal)  login (modal, has Admin login button)
│       │   ├── about.tsx               ALL web-footer content (no footer in the app); opened from the profile menu
│       │   └── admin/                  login, index (overview), products, inventory, orders (+[id]), returns, quotes (+[id]), customers, support, product/[id] - each screen draws the web-style admin header + role-aware nav
│       ├── src/components/       chrome.tsx (store utility bar, header + profile menu, search, category nav, StoreScroll, Crumbs), admin-chrome.tsx (admin header, nav, AdminScroll, AdminCard, KpiCard, PillTabs, ListRow), ui.tsx, text.tsx (brand fonts), FloatingAssistant.tsx
│       ├── src/lib/              providers (QueryClient + ApiProvider + AsyncStorage), images.ts (asset map)
│       └── assets/aeroparthub/       product, category, hero and logo images (same files as web)
│
└── packages/                    ← platform-agnostic, TS source only
    ├── types/          domain types + Zod schemas (Product, Cart, Order, Address, Quote, ChatMessage…)
    ├── mock-data/      products (8 seed + 40 generated), 18 category blueprints, orders, quotes, policies, hero, home categories, seed profile/addresses/chat (mock reviews are generated in utils/reviews.ts)
    ├── api-client/     ApiClient interface · mockApi · httpApi stub · createApiClient()
    ├── data/           TanStack Query hooks (useProducts, useOrders, usePlaceOrder…) + ApiProvider + useStoreCatalog (nav/sections/popular derived from products)
    ├── store/          Zustand stores: cart, wishlist, account (profile/addresses), preferences, assistant
    ├── utils/          money, gst, catalog (filter/sort/facets), search, product helpers, mock chat
    ├── design-tokens/  colours, spacing, radii, typography (plain TS) + css variable export
    └── config/         shared tsconfig / eslint presets
```

### Package dependency rules (enforced by review)

```
types  ←  utils  ←  mock-data  ←  api-client  ←  data  ←  apps/*
types  ←  store  ←  apps/*
design-tokens  ←  apps/*
```

* Arrows read "may be imported by". **Never the reverse. Apps never import from each other.**
* `types` has no dependencies except `zod`.
* `utils` is pure (no React, no I/O).
* `data` and `store` may import `react` only.

---

## 4. Design → route map

| Design page key | Web route | Mobile screen | Feature folder |
|---|---|---|---|
| `home` | `/` | `(tabs)/index` | `features/home` |
| `catalog` / `search` | `/products?...` | `products/index` | `features/catalog` |
| `categories` | `/categories` | `(tabs)/categories` | `features/categories` |
| `product` | `/products/[id]` | `product/[id]` | `features/product` |
| `cart` | `/cart` | `(tabs)/cart` | `features/cart` |
| `checkout` | `/checkout` | `checkout` | `features/checkout` |
| `success` | `/order-success` | `order-success` | `features/checkout` |
| `orders` | `/account/orders` | `orders` | `features/orders` |
| `wishlist` | `/wishlist` | `(tabs)/wishlist` | `features/catalog` (reuses ProductCard) |
| `account` | `/account` | `(tabs)/account` | `features/account` |
| `auth` | `/login`, `/signup`, `/signup/email`, `/signup/mobile`, `/signup/verify`, `/signup/complete-profile`, `/login/otp`, `/login/otp/verify`, `/forgot-password`, `/reset-password` | `(auth)/*` | `features/auth` |
| `assistant` | `/assistant` + floating widget | `assistant` | `features/assistant` |
| `quotes` | `/quotes` | `quotes` | `features/quotes` |
| `contact` | `/contact` | (inside account) | `features/policies` |
| `compliance` | `/policies` | (inside account) | `features/policies` |

Admin-only page keys (`dashboard`, `adminCatalog`, `inventory`, `adminOrders`, `returns`, `customers`, `promotions`, `reports`, `staff`, `settings`, `mobile`, `support`) are **not built**.

---

## 5. State ownership

| State | Where | Notes |
|---|---|---|
| Product list, categories, orders, quotes, reviews | `packages/data` (TanStack Query) | Fetched through `ApiClient` |
| Cart (`Record<productId, qty>`), coupon | `store/cart` (persisted) | Totals derived via `utils/cart` (free shipping ≥ ₹2,499, 18 % GST, `ZEP10`-style 10 % coupon — as in design) |
| Wishlist | `store/wishlist` (persisted) | |
| Profile, addresses, avatar, notification channel | `store/account` (persisted) | Mock "logged-in user": Arjun Mehta |
| Assistant chat history | `store/assistant` | Mock responder lives in `utils/assistant` |
| Catalog filters / sort / page | **URL search params** | Hook `useCatalogParams` (web) / local state (mobile) |
| Toasts | `components/layout/Toaster` + `store/ui` | |
| Modal / drawer / tab / hover state | Component-local `useState` | Never lift without a reason |

---

## 6. Mock-data strategy

* `packages/mock-data` is the **only** place fixtures live. Seed data is lifted verbatim from the design (8 hand-written products + 40 generated variants, 18 category blueprints, 3 orders, 3 quotes, 5 reviews, policies) so screens look identical.
* `mockApi` wraps fixtures with `await delay(150–400ms)` and mutates an in-memory copy (placing an order, adding an address, submitting a quote) so flows feel real within a session.
* Responses are parsed with Zod schemas from `packages/types` — this guarantees the future real API honours the same contract.
* To go live: implement `httpApi` against the backend, set `NEXT_PUBLIC_API_MODE=http`. No UI change.

---

## 7. Conventions

**Files & naming**
* Components `PascalCase.tsx`, hooks `useThing.ts`, utils `camelCase.ts`, folders `kebab-case`.
* One exported component per file (small private helpers may share the file).
* Feature barrel: each `features/<x>/index.ts` exports only what routes need.
* CSS classes keep the design's `za-` prefix (web). New classes: `za-<feature>-<element>`.

**Code**
* TypeScript `strict`. No `any` — use `unknown` + Zod.
* Routes in `app/` stay thin: compose feature components, no business logic.
* Client components are marked `"use client"` at the lowest possible level; pages that don't need interactivity stay server components (product/category pages get `generateMetadata`).
* No hard-coded colours/spacing in mobile — import from `@aeroparthub/design-tokens`.
* Accessibility: keep the design's `aria-*`, `role`, and keyboard handling (Escape closes dialogs, etc.).
* Currency always through `formatMoney()`; never `toLocaleString` inline.

**Imports**
* Web: `@/…` → `apps/web/src/…`. Packages: `@aeroparthub/<name>`.
* No deep imports into another package's `src/` — only its `index.ts`.

**Git**
* Conventional commits (`feat(web): …`, `fix(utils): …`). Structural change ⇒ update this doc.

---

## 8. Build order (roadmap)

1. **Foundation** — monorepo, tsconfig, `types`, `design-tokens`, `utils`, `mock-data`, `api-client`, `data`, `store`.
2. **Web shell** — fonts, global CSS, Header (search, category mega-menu, account menu, cart badge), Footer, Toaster, Floating assistant.
3. **Web pages** — Home → Catalog (+ filters/drawer/pagination) → Product → Categories → Cart → Checkout → Success → Orders → Wishlist → Account → Auth → Assistant → Quotes → Contact/Policies.
4. **Mobile** — shell + tabs, Home, Catalog, Product, Cart, Checkout, Orders, Account, Auth (mock).
5. **Hardening** — typecheck, lint, responsive QA vs. the design, SEO metadata, a11y pass.
6. **Backend swap** — implement `httpApi`, auth tokens, real payments.

---

## 9. Implementation status (as of first build)

Verified: `tsc` passes for every package and both apps · `next build` succeeds (26 routes) · `expo export --platform android` bundles (4.2 MB) · purchase flow tested end to end in the browser (add to cart → checkout → pay → success → order detail → orders list).

| Area | Web | Mobile |
|---|---|---|
| Home, categories, catalog (filters, sort), product detail (gallery, GST breakdown, reviews, tabs) | ✅ full design | ✅ matches web phone view (Filters + Sort sheets, infinite list instead of pages; no zoom/lightbox) |
| Cart, coupon, checkout (address pick/add, mock payment), success | ✅ | ✅ 3-step checkout (address pick only; no add-address form) |
| Orders list + detail (tracking, support ticket, replacement request, review) | ✅ | ✅ list/detail/support ticket (no replacement or review dialogs) |
| Wishlist, account (profile, avatar, addresses, notifications, password) | ✅ | ✅ profile edit, address delete/default, notifications, password (no avatar upload / address add-edit) |
| Auth (login, signup, OTP, forgot/reset) | ✅ design's `AuthExperience` ported, **demo mode** | ✅ single mock sign-in screen |
| Product-guide assistant (floating button + chat), bulk quote, contact, support, policies | ✅ | ✅ (chat is a modal; contact/support share `help`) |
| Footer content (app links, Shop/Support/Company, payments, sales email, social) | ✅ footer | ✅ **About** screen via the profile menu (no footer in the app) |

### Deviations from the design (intentional)
* `apps/web/src/styles/overrides.css` — fixes the design's storefront grid collapsing between ~850–1100 px (a later media query re-added a hidden sidebar column).
* Social brand icons are inline SVG — `lucide-react` v1 no longer ships brand icons.
* The design's `usePublishedHero` / `readAppliedHomeCategories` (localStorage written by the admin console) are replaced by `useHero()` / `useHomeCategories()` against the API client.
* Account menu "Sign in" and "Logout" both route to `/login` (there is no real session yet).

### Known gaps / next steps
1. **SSR data**: the storefront is `force-dynamic` and fetches client-side. Prefetch with `HydrationBoundary` (and drop `force-dynamic`) once the real API exists, so product/category pages are fully server-rendered for SEO. `generateMetadata` on `/products/[id]` already uses fixtures.
2. Product/category/nav controls are `<button>`s (as in the design), not links — switch to `<Link>` where crawlability matters.
3. Design CSS is large (`storefront.css` ≈ 190 KB) and still contains admin-only rules; prune once the admin is split out.
4. Category images are ~1.3 MB PNGs (from the design) — convert to WebP/AVIF before release (affects both apps).
5. No lint config, unit tests or a11y audit yet. Priority tests: `packages/utils` (catalog filtering, GST, cart totals).
6. Mobile gaps: address add/edit form, replacement/review dialogs on orders, image zoom/lightbox, numeric spec filters, avatar upload. The category nav / header are not sticky (they scroll with the page).
7. Auth is mocked everywhere (`loginInputSchema` in `@aeroparthub/types` is the contract to keep).

---

### Admin: full console (fourth pass)
* Both apps now expose the design's whole nav: `ADMIN_GROUPS` in `@aeroparthub/utils/admin` is the single source (groups, pages, icons, roles); web renders it as a grouped sidebar, mobile as a slide-out drawer opened from the header menu icon.
* New shared surface: `@aeroparthub/types/admin` (Coupon, Deal, AbandonedCart, StaffMember, AuditEntry, IncomingStock, Broadcast*, PolicyMap), seeds in `@aeroparthub/mock-data/admin`, `createAdminApi()` in `@aeroparthub/api-client` (marketing, staff, stock receipts, bulk import, hero/home-category saving, policies) plus `listAudit()`; every mutating admin call appends an audit entry. Reports (`salesInsights`, `gstReport`, `demandReport`, `brandSummary`) and the bulk CSV parser (`parseProductCsv`) are pure functions in utils, so web and mobile show identical numbers.
* Demand is modelled from popularity (no live sales history yet); GST reports split GST-inclusive order totals at 18%.
* Caveat: web store and web admin are separate origins with separate in-memory mocks, so hero/home-category/policy edits do not reach the store tab until a real API exists (they do on mobile, which is one app).

### Admin (second pass)
* Same packages: `@aeroparthub/api-client` gained admin methods (`adminSignIn`, `saveProduct`, `updateStock`, `updateOrderStatus`, `respondToQuote`, `updateReplacementStatus`, `resolveTicket`, `listCustomers`); `@aeroparthub/data` the matching hooks; `@aeroparthub/store` a persisted `useAdminStore`; `@aeroparthub/utils/admin` the role -> pages map (`ADMIN_ROLE_PAGES`) used by web and mobile.
* Admin web reuses the storefront CSS (`za-*` classes) as a deliberate copy in `apps/admin/src/styles`; extract a shared web-ui package if a third web app appears.
* Admin is ported from the role views inside the design's `Application.tsx` (dashboard, catalogue, inventory, orders, quotes, support). The separate, larger `AdminConsole.tsx` in the design (reports, promotions, staff, hero editor...) is not ported yet.
* Auth is a demo: `adminSignIn` accepts any `@aeroparthub.co` email with password `admin123`. Replace with real staff auth before any non-demo use.
* Port 3100 is used for admin because 3001 was already taken on the dev machine; change it in `apps/admin/package.json`.

### Mobile design parity (third pass)
* The mobile app now follows the web app's phone layout: utility bar, header (logo + tagline, profile / wishlist / cart icons with badges), search, scrolling category nav with a subcategory sheet, then page content. There are no bottom tabs.
* Brand fonts (DM Sans + Space Grotesk) are loaded with `expo-font`; every screen uses `@/components/text` instead of React Native's `Text`.
* The profile icon (top-right of the header) opens the account menu, which includes **About AeroPartHub** - the replacement for the web footer.
* Admin mirrors the web admin's phone view too: slim header (logo, View store, sign out), workspace chip + stacked role-aware nav, breadcrumb + title, stacked KPI cards, and card-wrapped lists (table rows become list rows). It has no native header or tabs; role access is enforced in `admin/_layout.tsx`. It is reached only from the Sign in screen's **Admin login** button.

---

## 10. Running

```bash
npm install                    # at repo root
npm run web                    # store on http://localhost:3000
npm run admin                  # admin on http://localhost:3100
npm run mobile                 # Expo dev server (scan QR with Expo Go)
npm run typecheck              # all workspaces
```

Environment (`.env.example`):
```
NEXT_PUBLIC_API_MODE=mock      # mock | http
NEXT_PUBLIC_API_URL=
EXPO_PUBLIC_API_MODE=mock
EXPO_PUBLIC_API_URL=
```
