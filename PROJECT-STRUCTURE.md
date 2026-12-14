# AeroPartHub: folder structure

What lives where in this repository, and where to make a given change. Setup steps are in the READMEs; this file is the map.

- [1. Top level](#1-top-level)
- [2. Backend (`apt-backend`)](#2-backend-apt-backend)
- [3. Frontend (`apt-ecommerce`)](#3-frontend-apt-ecommerce)
- [4. How a request travels](#4-how-a-request-travels)
- [5. Where to make a change](#5-where-to-make-a-change)
- [6. Generated and local-only files](#6-generated-and-local-only-files)

---

## 1. Top level

```
.
├── apt-backend/            REST API (FastAPI + PostgreSQL)
├── apt-ecommerce/          web store, admin console, mobile app, shared packages (npm workspaces)
├── README.md               what the project is and how to run it
├── PROJECT-STRUCTURE.md    this file
└── .gitignore
```

---

## 2. Backend (`apt-backend`)

```
apt-backend/
├── main.py              builds the app: routers, middleware (request id, CORS, app version gate), health, static files
├── config.py            AppConfig: every setting, read from the environment / .env
├── cli.py               command line for jobs (python -m cli --help)
├── alembic.ini          migration settings
├── docker-compose.yml   PostgreSQL 16 and Redis 7 for local use
├── requirements*.txt    runtime and development dependencies
├── pytest.ini
├── .env.example         copy to .env
├── zeptron-backend-requirements.md   backend requirements
├── modules/             the features, one folder each (see 2.1)
├── schemas/             database tables (SQLAlchemy models)
├── migrations/          Alembic versions 0001 … 0015
├── dto/                 request/response base classes shared by all modules
├── clients/             everything outside the app: database, email, payments, storage …
├── utils/               shared helpers: errors, tokens, ids, pagination, permissions …
├── jobs/                background and admin jobs run by cli.py
├── seed/                development data
├── scripts/             developer tools
├── static/              images served by the API; local uploads
├── tests/               pytest, one file per area
└── docs/                API, design, module notes, remaining work
```

### 2.1 `modules/`

Every module follows the same file pattern. Not every module has every file.

| File | Holds | Rule |
|---|---|---|
| `<name>_router.py` | HTTP routes | no business logic |
| `<name>_service.py` | business rules | no direct database calls |
| `<name>_repo.py` | database queries | the **only** place that uses the session |
| `<name>_dto.py` | request and response models | camelCase on the wire |
| `<name>_exceptions.py` | error classes with stable codes | |
| `<name>_<topic>_service.py`, `<name>_admin_router.py`, `…_util.py` | a larger topic split out | |

`tests/test_architecture.py` fails the build if the layering is broken.

| Module | What it does | Notable extra files |
|---|---|---|
| `auth` | customer and staff sign-in, one-time codes, sessions, tokens | `auth_otp_service`, `auth_session_service`, `auth_token_service` |
| `user` | customer profile, addresses, wishlist; staff view of customers | `user_admin_*` |
| `staff` | invite staff, roles, activate and deactivate | |
| `catalogue` | products, categories, brands, search, reviews, bulk upload | `catalogue_admin_*`, `catalogue_import_*`, `catalogue_review_*`, `catalogue_specs_util` |
| `storefront` | hero, homepage tiles, deals and popular products on the home page | `storefront_admin_*` |
| `checkout` | cart, coupons, price and tax maths, order placement | `checkout_cart_service`, `checkout_coupon_service`, `checkout_pricing_service` |
| `order` | order lifecycle, GST invoices, replacements | `order_workflow_service`, `order_invoice_service`, `order_replacement_service`, `order_pdf_util` |
| `payment` | payment attempts and provider webhooks | |
| `shipping` | delivery checks, shipments, courier tracking | `shipping_tracking_service` |
| `inventory` | stock levels, reservations, ledger, incoming stock, alerts | `inventory_stock_service`, `inventory_admin_service` |
| `notification` | email and push outbox, broadcasts, consent, devices | `notification_broadcast_service`, `notification_consent_service` |
| `marketing` | coupons, deals, abandoned carts | `marketing_coupon_service`, `marketing_deal_*`, `marketing_abandoned_service` |
| `quote` | bulk quote requests (several products each) | |
| `b2b` | business buyers and bulk price tiers | `b2b_overview_service` |
| `support` | support tickets | |
| `assistant` | rule-based shopping assistant | `assistant_engine_service`, `assistant_knowledge_service` |
| `analytics` | dashboard figures, GST reports, CSV/PDF export | `analytics_gst_service`, `analytics_export_service` |
| `compliance` | policy pages, privacy requests, drone (DGCA) notes | `compliance_privacy_service`, `compliance_dgca_service` |
| `audit` | append-only staff activity log (no router of its own) | |
| `mobile` | app version and maintenance settings, deep links | `mobile_deeplink_util` |
| `file` | serves signed download links (router only) | |

### 2.2 `schemas/` (tables)

| File | Tables for |
|---|---|
| `base_schema.py` | the declarative base and constraint naming |
| `catalogue_schema.py` | products, categories, brands, deals, storefront content, reviews and review media |
| `auth_schema.py` | customers, staff, sessions, one-time codes, wishlist |
| `commerce_schema.py` | carts, coupons, offers, bulk quotes and their items, orders |
| `order_schema.py` | order timeline, invoices, shipments, replacements |
| `payment_schema.py` | payment attempts and provider events |
| `inventory_schema.py` | incoming purchases, stock alerts, product imports |
| `notification_schema.py` | consent, suppression, push devices, broadcasts |
| `support_schema.py` | assistant conversations, tickets, knowledge snapshot |
| `b2b_schema.py` | price tiers |
| `compliance_schema.py` | policy versions, privacy requests |

A table change needs both the model here and a new file in `migrations/versions/`.

### 2.3 `clients/`, `utils/`, `dto/`, `jobs/`

| Folder | Files |
|---|---|
| `clients/` | `db_client` (connection pool, unit of work) · `cache_client` (Redis or in-process) · `storage_client` (local disk or Cloudflare R2) · `email_client` · `push_client` · `payment_client` (Razorpay or mock) · `shipping_client` · `gstin_client` · `social_auth_client` · `secrets_client` (AWS Secrets Manager) · `exceptions` |
| `utils/` | **errors and responses:** `exceptions`, `exception_handlers`, `response_util`, `route_util`, `openapi_util`<br>**security:** `security_util`, `jwt_util`, `password_util`, `permission_util`, `ratelimit_util`<br>**helpers:** `id_util`, `pagination_util`, `query_util`, `india_util`, `navigation_util`, `file_delivery_util`, `logger_util` |
| `dto/` | `base_dto` (camelCase base models) · `file_dto` (download link) · `system_dto` (health) |
| `jobs/` | `base_job`, `job_registry` (the list of commands), then one `*_job.py` per area |

### 2.4 `seed/`, `scripts/`, `static/`, `tests/`

| Path | Purpose |
|---|---|
| `seed/seed_run.py`, `seed_data.py` | load the sample catalogue and staff accounts |
| `scripts/dev_db.py` | embedded PostgreSQL when Docker is not available |
| `scripts/check_migrations.py` | compare migrations with the models |
| `scripts/export_openapi.py` | write `docs/api/openapi.generated.json` |
| `scripts/export_postman.py` | write the Postman collection |
| `scripts/gen_ts_types.py` | write the frontend's `wire.ts` types |
| `scripts/smoke_checkout.py` | run a whole checkout against a running server |
| `static/images/` | product and category images |
| `static/uploads/` | uploaded files when `STORAGE_BACKEND=local` |
| `tests/` | `conftest.py` (throw-away database), `helpers.py`, `test_<area>.py` |

### 2.5 `docs/`

```
docs/
├── REMAINING-WORK.md              what is still open
├── api/
│   ├── README.md                  conventions: auth, errors, pagination, state machines
│   ├── openapi.generated.json     exact contract of the running API
│   ├── openapi.yaml               original hand-written design
│   ├── implementation-status.md   where design and build differ
│   ├── customer-api.md, admin-api.md, schemas.md, webhooks-and-events.md, frontend-integration.md
│   └── AeroPartHub.postman_collection.json
├── design/                        ER diagrams and class design
└── modules/                       requirement coverage notes, M01 … M13
```

---

## 3. Frontend (`apt-ecommerce`)

```
apt-ecommerce/
├── apps/
│   ├── web/             customer storefront (Next.js, port 3000)
│   ├── admin/           staff console (Next.js, port 3100)
│   └── mobile/          Expo app: store and admin
├── packages/            code shared by the three apps
├── package.json         workspaces and top-level scripts
├── tsconfig.base.json
├── ARCHITECTURE.md      decisions and conventions
└── README.md
```

### 3.1 `apps/web` (storefront)

```
apps/web/
├── next.config.mjs
├── public/                      icons, images
└── src/
    ├── app/                     routes only; each page.tsx renders a feature
    │   ├── (auth)/              login, OTP, signup, forgot and reset password
    │   └── (store)/             home, products, categories, cart, checkout, order-success,
    │                            account and orders, quotes, assistant, wishlist, support, contact, policies
    ├── features/                the screens themselves (table below)
    ├── components/
    │   ├── common/              ProductCard, ProductVisual, small UI pieces
    │   ├── layout/              header, footer, category navigation, shell
    │   └── Providers.tsx        API client, query client, saved state
    ├── hooks/                   useNav, useCatalogParams, useMeasuredScroll
    ├── lib/                     routes.ts (URL builders), razorpay.ts
    └── styles/                  CSS from the design (za-* classes)
```

| `features/` folder | Screens |
|---|---|
| `home` | home page |
| `catalog` | product list, filters, wishlist |
| `categories` | category browser |
| `product` | product page, gallery, info tabs, `ReviewForm` (photos and video) |
| `cart`, `checkout` | cart, checkout, order success |
| `orders` | order list, order detail, order dialogs |
| `account` | profile, addresses, settings |
| `auth` | every sign-in and sign-up step |
| `quotes` | bulk quote form with several products |
| `assistant` | floating helper and assistant page |
| `policies` | policy, contact and support pages |

### 3.2 `apps/admin` (staff console)

```
apps/admin/src/
├── app/
│   ├── login/               sign-in page
│   └── (console)/           one folder per page, e.g. orders/, orders/[id]/, products/[id]/
├── features/                screens, grouped by area (table below)
├── components/              AdminShell (sidebar, top bar), ui.tsx (tables, filters, dialogs), Providers
├── lib/                     config.ts (store URL), useToast
└── styles/                  admin-shell.css plus the shared store styles
```

| `features/` file | Pages |
|---|---|
| `Dashboard.tsx` | overview |
| `Reports.tsx` | sales insights, GST reports |
| `Storefront.tsx` | hero content, homepage categories |
| `Catalogue.tsx` | categories and sub-categories (with descriptions), brands |
| `Products.tsx` | product list and product detail |
| `Inventory.tsx` | stock levels |
| `InventoryTools.tsx` | bulk upload, incoming stock, alerts, demand |
| `Orders.tsx` | order queue and order detail |
| `Operations.tsx` | bulk quotes, B2B orders, customers, replacements, support |
| `Marketing.tsx` | deals, coupons, abandoned carts, offer broadcast |
| `SettingsPages.tsx` | staff, staff activity, policy pages |

The admin console uses mock data; it is not connected to the API yet.

### 3.3 `apps/mobile` (Expo)

```
apps/mobile/
├── app.json                 app name, icons, Expo settings
├── assets/                  fonts, icons, images
└── src/
    ├── app/                 screens (file name = route)
    │   ├── index.tsx, products/, product/[id].tsx, categories.tsx, cart.tsx, checkout.tsx …
    │   └── admin/           the staff screens, mirroring the web console
    ├── components/          chrome.tsx (store header), admin-chrome.tsx, ui.tsx, text.tsx
    └── lib/                 providers.tsx (API client), images.ts
```

The mobile app uses mock data.

### 3.4 `packages/`

Shared TypeScript with no build step. Packages do not import `react-dom`, `react-native`, `next` or `expo`.

| Package | Holds | Key files |
|---|---|---|
| `types` | data shapes | `wire.ts` (**generated** from the API), `domain.ts` (names the web uses), `index.ts` (older UI models), `admin.ts` |
| `api-client` | talking to the backend | `http-core.ts` (fetch, envelope, token refresh), `auth-api.ts`, `shop-api.ts`, `account-api.ts`, `http-api.ts` (puts them together), `mock-api.ts` + `mock-admin.ts`, `types.ts` |
| `data` | React Query hooks | `shop.tsx`, `account.tsx`, `assistant.tsx`, `catalog.ts`, `index.tsx` (provider and admin hooks) |
| `store` | Zustand state kept on the device | cart, wishlist, saved products, account, session |
| `utils` | pure functions | money, GST, catalogue filtering, errors, reviews, search |
| `mock-data` | sample data for mock mode | products, categories, orders, quotes, site content |
| `design-tokens` | colours and spacing (used by mobile) | `index.ts` |
| `config` | shared configuration package | `package.json` only |

---

## 4. How a request travels

Example: a customer posts a review on the web store.

```
apps/web/src/features/product/ReviewForm.tsx      the form
  → packages/data/src/shop.tsx                     usePostReview()
  → packages/api-client/src/shop-api.ts            postReview()
  → packages/api-client/src/http-core.ts           adds the token, reads the envelope
──────────────── HTTP  POST /api/v1/products/{id}/reviews ────────────────
  → apt-backend/modules/catalogue/catalogue_review_router.py
  → …/catalogue_review_service.py                  checks the purchase and the files
  → …/catalogue_repo.py                            saves it
  → apt-backend/schemas/catalogue_schema.py        Review, ReviewMedia tables
```

---

## 5. Where to make a change

| To … | Edit |
|---|---|
| add an API endpoint | the module's `_router`, `_service`, `_repo`, `_dto`; register a new router in `main.py` |
| add or change a column | `schemas/…` and a new `migrations/versions/NNNN_….py` |
| add an error code | the module's `_exceptions.py` |
| add a setting | `config.py` and `.env.example` |
| add a scheduled job | `jobs/<area>_job.py` and `jobs/job_registry.py` |
| use a new backend field in the frontend | run `scripts/gen_ts_types.py`, then `api-client` → `data` → the app's `features/` |
| add a web page | `apps/web/src/app/(store)/<route>/page.tsx` and a screen in `features/` |
| add an admin page | `apps/admin/src/app/(console)/<route>/page.tsx` and a screen in `features/` |
| add a mobile screen | a file in `apps/mobile/src/app/` |
| update API docs after route changes | `scripts/export_openapi.py`, then `scripts/export_postman.py` |

---

## 6. Generated and local-only files

**Generated, do not edit by hand:** `packages/types/src/wire.ts`, `docs/api/openapi.generated.json`, `docs/api/AeroPartHub.postman_collection.json`.

**On your machine only, not committed:** `apt-backend/.venv/`, `.env` files, `.pgdata/` (embedded database), `apt-backend/static/uploads/` and `apt-backend/var/` (local file storage), `apt-ecommerce/node_modules/`, `.next/`.
