# Frontend integration map

> **Read with README §1.5–§2.3.** Bodies shown in this file are the inner `data` payload: on the wire every answer is wrapped in the response envelope (`success`, `message`, `data`, `meta`, `error`). Error codes are UPPER_SNAKE_CASE, auth is a 15-minute JWT access token plus a rotating refresh token (no CSRF token, no session cookie), and file endpoints answer with a signed link instead of the file. `openapi.generated.json` is exact.

How the existing front end (`apt-ecommerce`, mock-driven) lands on the real API, and the front-end changes the requirements force. The seam is `packages/api-client` — implement `httpApi` against these endpoints; screens use hooks in `packages/data` and should not change except where noted.

## 1. `ApiClient` method → endpoint

### Store

| Mock method | Endpoint |
|---|---|
| `listProducts(filters)` | `GET /products` (+`include=facets,total`) |
| `getProduct(id)` | `GET /products/{idOrSlug}` |
| `getHero()` / `getHomeCategories()` | `GET /storefront/home` |
| `getPolicies()` | `GET /policies` |
| `listOrders()` | `GET /me/orders` |
| `placeOrder(input)` | `POST /orders` 🔁 then Razorpay checkout → `POST /payments/{id}/verify` |
| `listSupportTickets()` / `raiseSupportTicket()` | `GET /me/orders/{no}` … `POST /me/orders/{no}/support-ticket`; assistant → `POST …/handoff` |
| `listReplacements()` / `createReplacement()` | `GET/POST /me/replacements` |
| `listSubmittedReviews()` / `submitReview()` | `GET/POST /me/reviews` |
| `listQuotes()` / `submitQuote()` | `GET /me/quotes` / `POST /quotes` |
| cart / wishlist / addresses (Zustand persist today) | `/cart/*`, `/me/wishlist`, `/me/addresses` — server is source of truth; Zustand becomes a cache |

### Admin

| Mock method | Endpoint |
|---|---|
| `adminSignIn(email,password,role)` | `POST /auth/staff/login` — **drop the `role` parameter** |
| `saveProduct` | `POST /admin/products` / `PATCH /admin/products/{id}` (+`start-sale`/`stop-sale`) |
| `updateStock` | `POST /admin/inventory/{id}/adjustments` (ledger) |
| `updateOrderStatus` | `POST /admin/orders/{no}/transitions` / `…/cancel` / `…/shipments` |
| `respondToQuote` | `POST /admin/quotes/{ref}/respond` |
| `updateReplacementStatus` | `…/request-information` · `/approve` · `/reject` · `/fulfil` |
| `resolveTicket` | `POST /admin/tickets/{ref}/resolve` (+notes) |
| `listCustomers` | `GET /admin/customers` |
| `listCoupons` / `saveCoupon` | `GET/POST/PATCH /admin/coupons` |
| `listDeals` / `saveDeal` | `GET/POST/PATCH /admin/deals` (+activate/deactivate) |
| `listAbandonedCarts` / `remindAbandonedCart` | `GET /admin/carts/abandoned` / **offer** endpoints |
| `listBroadcasts` / `sendBroadcast` | `GET/POST /admin/broadcasts` (+`/preview`) |
| `listStaff` / `saveStaff` | `GET /admin/staff`, `POST /admin/staff/invitations`, `PATCH /admin/staff/{id}` |
| `listAudit` | `GET /admin/audit` |
| `listIncomingStock` / `recordIncomingStock` | `GET/POST /admin/inventory/incoming` (+`receive`) |
| `importProducts(csv)` | `POST /admin/products/import/preview` then `/commit` |
| `saveHero` / `saveHomeCategories` | `PUT /admin/storefront/drafts/{type}` then OTP `apply` |
| `savePolicy` | `PUT /admin/policies/{key}/draft` then `/publish` |
| Dashboard/report helpers in `packages/utils/admin.ts` | `GET /admin/analytics/*`, `/admin/gst-reports` (computed server-side) |

## 2. Required front-end changes (requirements vs current mock)

| # | Area | Current | Required |
|---|---|---|---|
| 1 | Money | Rupee numbers (`₹2,490`) | Integer **paise** over the wire; format at the edge in `packages/utils`. Rename fields `price → sellingPaise`, etc. |
| 2 | IDs | Numeric / mock string IDs | Prefixed ULIDs; routes use **slug** (products) and **order number** (orders). Handle `308` for renamed slugs |
| 3 | Order status | `Processing / Shipped / Delivered / Cancelled`, role-driven edits | `Placed / Processing / Packed / Shipped / Delivered / Cancelled` + separate **payment status** badge; actions only from `allowedTransitions` |
| 4 | Returns | "Easy Returns", return/refund wording | **Replacement-only**: copy, statuses (`Requested`, `Information needed`, `Approved`, `Rejected`, `Stock waiting`, `Fulfilled`), evidence uploads, window from delivery |
| 5 | Cart, coupon, shipping, GST | Computed client-side | Server-calculated (`/cart`, `/checkout/preview`); show server totals only; show CGST/SGST vs IGST from preview |
| 6 | Checkout | Mock Razorpay + immediate order | `POST /orders` (idempotent) → Razorpay → server verify; poll `/payments/{id}`; retry via new attempt; handle `price_changed`, `stock_unavailable` |
| 7 | Staff login | Role picker on login | Remove picker; roles come from the session; hide nav groups by `permissions` |
| 8 | Roles | Owner/Admin shown as a role chip | Owner/Admin is a **standalone** role in the staff form (not combinable) |
| 9 | Stock editing | Free-form stock number in product form/stock page | Stock only via **adjustment** dialog (delta + reason) and **receive incoming**; product form shows read-only stock; opening stock only on create |
| 10 | Product lifecycle | Boolean visible/hidden | `draft / on_sale / stopped` with Start sale (readiness checklist) and Stop sale |
| 11 | Category specs | Hard-coded filter specs | Driven by `GET /categories` `specFields`; product form renders spec inputs per category |
| 12 | Stock alerts | Derived list | Alert states `action_needed → ordered → fulfilled`; "Mark ordered" opens incoming-purchase form |
| 13 | Hero / home categories | Immediate save & publish | Draft → **email-OTP apply**; show "unpublished changes" banner and versions |
| 14 | Abandoned carts | "Send reminder" | **Abandoned vs Offered**; "Make an offer" with discount preview and expiry |
| 15 | Support | Ticket list with reply UI | Statuses **New / Resolved** only; **no reply composer**; internal notes + required resolution note; minimized order context |
| 16 | Deals | Free list | Placement (Today’s deal / Week deal), schedule, single active Today’s deal rule |
| 17 | Coupons | Single usage limit | Add per-customer limit, eligibility, redemption log |
| 18 | KPIs / Overview | Mixed mock metrics | Today’s revenue, orders, new customers, low stock, pending orders, each with previous-period comparison and deep links |
| 19 | Sales insights | Several charts | Exactly five: top products, stock vs sold, replacement rate (N/A when no sales), units by category, units by brand |
| 20 | GST reports | Computed from orders | From **issued invoice lines**; period + HSN + rate + B2B/B2C filters; export reconciles |
| 21 | Auth on mobile | Mock | Bearer token in secure storage (`X-Client: mobile`); web keeps the access token in memory and the refresh token in an HttpOnly cookie |
| 22 | Uploads | Hero images/URLs and review photos as local data | Signed-URL upload flow (`/media/uploads`) for avatar, reviews, replacements, product & hero images |
| 23 | Knowledge sync | Not in UI | New admin page: preview diff → start sync → job progress/retry |
| 24 | Reviews | Auto-published | Moderation queue page + "Pending" state in the customer’s list |
| 25 | Quotes | Staff note only | Structured response (unit price, qty, validity, terms) |
| 26 | Concurrency | Last write wins | Send `If-Match`; on `412` show "changed by someone else — reload" |
| 27 | Errors | Thrown strings | Parse `error.code`/`messageKey`/`details[]`; map `field` errors onto form fields |

## 3. Suggested `httpApi` shape

- One `request()` wrapper: base URL from config, JSON, `X-Request-Id`, `Idempotency-Key` for 🔁 calls (generate per user action and reuse on retry), `If-Match` from the loaded resource’s `ETag`/`version`, `Authorization: Bearer` on mobile.
- Map the error envelope to a typed `ApiError { status, code, messageKey, details, requestId }`; TanStack Query `retry` only for `5xx`/network, never for `4xx`.
- `401` → clear session and route to sign-in (store keeps `returnTo`); `403` → permission screen.
- Keep `mockApi` for Storybook/tests; select with `createApiClient({ mode, baseUrl })` as today.
- Generate types from the OpenAPI spec once it exists (see below) and replace hand-written `packages/types`.

## 4. Open decisions that affect the API

From requirements §11 — contracts above assume the stated default; change if the owner decides otherwise.

| Decision | Default assumed here |
|---|---|
| Tax inclusive vs exclusive prices | Inclusive; `Price.taxInclusive` flag exposed |
| Mobile auth transport | Bearer token for native; cookies for web |
| Reviews moderated | Yes (pending → published) |
| Quote acceptance → order | Not in v1 (`/accept` documented but off) |
| Guest checkout | Not supported (account + completed profile required) |
| Refunds for cancelled paid orders | Automatic via Razorpay refund |
| RTO handling | Alert + manual (no auto refund) |
| Multi-warehouse | Single location |
| Extra permission keys | `reviews.moderate`, `knowledge_sync.manage` added |

## 5. Gaps found in the front end (not in requirements)

- Mock **"Send reminder"** on abandoned carts: replace with offer flow.
- Role picker at staff sign-in and `role` argument of `adminSignIn`.
- Per-page "Edit stock" inputs (violates the ledger rule).
- Return/refund copy on order, support and policy screens.
- Support reply composer.
- Free-form category/brand editing is read-only today; API supports full CRUD.
