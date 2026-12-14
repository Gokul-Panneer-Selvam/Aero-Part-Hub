# Admin API

> **Read with README §1.5–§2.3.** Bodies shown in this file are the inner `data` payload: on the wire every answer is wrapped in the response envelope (`success`, `message`, `data`, `meta`, `error`). Error codes are UPPER_SNAKE_CASE, auth is a 15-minute JWT access token plus a rotating refresh token (no CSRF token, no session cookie), and file endpoints answer with a signed link instead of the file. `openapi.generated.json` is exact.

Base: `/api/v1/admin`. Every endpoint requires a **staff session** and a permission (see the matrix in [README.md](./README.md)). Customer sessions get `401`; staff without the permission get `403 FORBIDDEN` (`details.required` names the permission). Conventions, pagination and errors: [README.md](./README.md). Object shapes: [schemas.md](./schemas.md).

Legend — 🔁 `Idempotency-Key` required · 🧾 writes an **audit event** (all mutations do; listed where the action name matters) · 🏷️ `If-Match` (ETag/version) required for edits of existing records → `412 PRECONDITION_FAILED` on stale version, `428` if the header is missing.

Permission keys: `dashboard.read`, `catalog.read/write`, `inventory.read/write`, `orders.read/write`, `customers.read`, `quotes.read/write`, `marketing.write`, `support.read/write`, `staff.manage`, `audit.read`, `policies.write`, `storefront.write`, plus **proposed** `reviews.moderate`, `knowledge_sync.manage`.

## Contents

[1 Analytics & reports](#1-analytics--reports) · [2 Catalogue](#2-catalogue) · [3 Storefront content](#3-storefront-content) · [4 Inventory](#4-inventory) · [5 Orders](#5-orders) · [6 Replacements](#6-replacements) · [7 Customers](#7-customers) · [8 Quotes & B2B](#8-quotes--b2b) · [9 Marketing](#9-marketing) · [10 Support](#10-support) · [11 Knowledge sync](#11-knowledge-sync) · [12 Staff](#12-staff) · [13 Staff activity (audit)](#13-staff-activity-audit) · [14 Policies](#14-policies) · [15 Reviews moderation](#15-reviews-moderation)

---

## 1. Analytics & reports

| Method | Path | Permission | Purpose |
|---|---|---|---|
| GET | `/analytics/overview` | `dashboard.read` | **OverviewKpis**: today’s revenue, orders, new customers, low-stock count, pending orders — each vs previous equivalent period |
| GET | `/analytics/sales-insights` | `dashboard.read` | **SalesInsights**: top products, stock vs sold, replacement rate, units by category, units by brand |
| GET | `/analytics/sales-insights/export` | `dashboard.read` | CSV of the same data (`?chart=top_products|…`) |
| GET | `/gst-reports` | `dashboard.read` | **GstReport** — computed only from issued invoice lines |
| GET | `/gst-reports/export` | `dashboard.read` | CSV (`format=csv`) / `invoices|hsn` view; reconciles to the on-screen totals |

Query: `from`, `to` (Asia/Kolkata business dates, inclusive), or `period=today|7d|30d|month|quarter|fy`. GST also accepts `customerType=all|b2c|b2b`, `hsn`, `ratePercent`. `422 INVALID_RANGE` if `to < from` or span > 400 days.

Rules: Revenue excludes cancelled orders and unpaid orders; replacement rate = replacement units ÷ units sold, and is `null` (N/A, not 0) when units sold = 0.

---

## 2. Catalogue

Product lifecycle: `draft → on_sale → stopped` (and back `stopped → on_sale`). Stock is **never** set here — only through [Inventory adjustments](#4-inventory).

| Method | Path | Permission | Purpose |
|---|---|---|---|
| GET | `/products` | `catalog.read` | List (**ProductAdmin**); filters `q`, `publication`, `category`, `brand`, `availability`, `lowStock=true` |
| POST | `/products` 🧾 | `catalog.write` | Create as `draft` |
| GET | `/products/{id}` | `catalog.read` | Detail incl. cost (if permitted), readiness, version |
| PATCH | `/products/{id}` 🏷️🧾 | `catalog.write` | Partial update (fields below). Category change re-validates specs |
| POST | `/products/{id}/start-sale` 🧾 | `catalog.write` | `draft|stopped → on_sale`; `422 NOT_READY` with `details[]` of missing fields (images, price, HSN, GST rate, required specs, category, brand) |
| POST | `/products/{id}/stop-sale` 🧾 | `catalog.write` | `on_sale → stopped`; hides immediately, keeps history; open carts show item as unavailable |
| DELETE | `/products/{id}` | `catalog.write` | Only `draft` with no orders/inventory history; otherwise `409 PRODUCT_IN_USE` (use stop sale) |
| POST | `/products/{id}/images` | `catalog.write` | Attach uploaded media (`mediaId`, `alt`, `isPrimary`); `PUT …/images/order` to reorder; `DELETE …/images/{mediaId}` |
| POST | `/products/import/preview` 🔁 | `catalog.write` | Bulk import (see below) — validate only |
| POST | `/products/import/commit` 🔁🧾 | `catalog.write` | Apply a previously previewed import |
| GET | `/products/import/template` | `catalog.read` | CSV template (per category when `?category=`) |

Writable product fields: `name`, `sku` (unique, immutable once ordered), `brandId`, `categoryId`, `modelNumber`, `mpn`, `description`, `useCase`, `specs{key:value}`, `sellingPaise`, `mrpPaise`, `costPaise`, `gstRatePercent`, `hsn`, `replacementWindowDays`, `bestSeller`, `preOrder`, `preOrderExpectedOn`, `complianceNotes`, `bulkPriceTiers[]`, `relatedProductIds[]`. Prices are integer paise; `sellingPaise ≤ mrpPaise` enforced (`422`).

The **initial stock** can be supplied only at creation as `openingStock` and is written as a ledger `receipt` entry, not a free-form field.

### Bulk import
`import/preview` takes `multipart/form-data` (`file` ≤ 5 MB CSV, ≤ 1,000 rows) or a prior `uploadId` and returns a per-row validation report. Nothing is written.
```json
{ "previewId": "imp_01J…", "expiresAt": "…", "summary": { "rows": 120, "valid": 114, "invalid": 6, "creates": 80, "updates": 34 },
  "rows": [ { "row": 7, "action": "update", "sku": "VE-4S-1500", "errors": [ { "field": "gst_rate", "code": "invalid_value", "message": "…" } ] } ] }
```
`commit` `{ previewId, skipInvalid: false }` is all-or-nothing by default; with `skipInvalid=true` valid rows apply and the result lists skipped rows. Imported products are created as `draft`; imports never change stock.

### Categories & spec templates

| Method | Path | Permission | Purpose |
|---|---|---|---|
| GET | `/categories` | `catalog.read` | Full tree incl. disabled |
| POST | `/categories` 🧾 | `catalog.write` | `{ name, parentId?, image?, sortOrder }` |
| PATCH | `/categories/{id}` 🏷️🧾 | `catalog.write` | Rename/enable/disable/move. Disabling hides its products from browse (not from orders) |
| PUT | `/categories/{id}/spec-fields` 🏷️🧾 | `catalog.write` | Replace the spec template (`key`, `label`, `unit`, `required`, `filterable`, `type: numeric|enum|text`). Existing products flagged `needs_review` when a new required field appears |
| PUT | `/categories/order` 🧾 | `catalog.write` | Reorder siblings `{ parentId, orderedIds[] }` |
| DELETE | `/categories/{id}` | `catalog.write` | Only when empty (`409 CATEGORY_NOT_EMPTY`) |

### Brands

| Method | Path | Permission | Purpose |
|---|---|---|---|
| GET | `/brands` | `catalog.read` | List |
| POST | `/brands` 🧾 | `catalog.write` | `{ name }` unique case-insensitive |
| PATCH | `/brands/{id}` 🏷️🧾 | `catalog.write` | Rename/enable/disable |
| DELETE | `/brands/{id}` | `catalog.write` | Only when no products |

---

## 3. Storefront content

Hero and homepage categories are edited as **drafts**; publishing ("apply") is gated by an **email OTP** to the acting staff member and writes a new versioned snapshot. The customer site only reads the applied version.

| Method | Path | Permission | Purpose |
|---|---|---|---|
| GET | `/storefront/drafts/{type}` | `storefront.write` | `type = hero | home_categories` → **StorefrontDraft** (creates from active if none) |
| PUT | `/storefront/drafts/{type}` 🏷️🧾 | `storefront.write` | Replace draft content (validated: ≤ 5 hero cards, destinations resolve, images from media library) |
| DELETE | `/storefront/drafts/{type}` | `storefront.write` | Discard draft |
| POST | `/storefront/drafts/{type}/apply/request` | `storefront.write` | Sends OTP → `OtpChallenge` (5 min, 3 attempts) |
| POST | `/storefront/drafts/{type}/apply` 🔁🧾 | `storefront.write` | `{ challengeId, code, expectedDraftVersion }` → applied version. `409 DRAFT_CHANGED` if the draft was edited after the OTP was requested |
| GET | `/storefront/versions/{type}` | `storefront.write` | History |
| POST | `/storefront/versions/{type}/{version}/restore` | `storefront.write` | Restores as a new draft (still needs apply) |

Today’s deal and week deals are managed in [Marketing → Deals](#9-marketing).

---

## 4. Inventory

Stock is a **ledger**: `onHand` is derived from immutable entries; `reserved` comes from open orders; `available = onHand − reserved`.

| Method | Path | Permission | Purpose |
|---|---|---|---|
| GET | `/inventory` | `inventory.read` | **InventoryItem** list; filters `q`, `state=in_stock|low_stock|out_of_stock`, `category`, `brand` |
| GET | `/inventory/summary` | `inventory.read` | Totals: SKUs, units on hand, low/out counts, incoming units |
| GET | `/inventory/{productId}/ledger` | `inventory.read` | **LedgerEntry** list (cursor, `type`, `from`, `to`) |
| POST | `/inventory/{productId}/adjustments` 🔁🧾 | `inventory.write` | `{ delta (≠0), reason (required, enum+text), note? }` → ledger entry. `422 WOULD_GO_NEGATIVE` if `onHand + delta < reserved`/0 |
| PUT | `/inventory/{productId}/threshold` 🏷️🧾 | `inventory.write` | `{ threshold }` (≥ 0) |
| GET | `/inventory/demand` | `inventory.read` | **DemandRow** list (velocity, wishlist, back-in-stock/pre-order counts, suggested reorder) |

Adjustment `reason` enum: `stock_count_correction`, `damaged`, `lost`, `found`, `returned_to_supplier`, `other` (requires `note`).

### Incoming purchases (stock on order)

| Method | Path | Permission | Purpose |
|---|---|---|---|
| GET | `/inventory/incoming` | `inventory.read` | **IncomingPurchase** list; `status=ordered|received|cancelled` |
| POST | `/inventory/incoming` 🔁🧾 | `inventory.write` | `{ productId, quantity, expectedArrivalOn, reference?, supplier?, alertId? }` — also moves a linked alert to `ordered` |
| PATCH | `/inventory/incoming/{id}` 🏷️🧾 | `inventory.write` | Change expected date/quantity (while `ordered`) |
| POST | `/inventory/incoming/{id}/receive` 🔁🧾 | `inventory.write` | `{ quantityReceived }` — writes ledger `receipt`; fulfils the alert if available > threshold; triggers back-in-stock notifications and resumes `stock_waiting` replacements |
| POST | `/inventory/incoming/{id}/cancel` 🧾 | `inventory.write` | |

### Stock alerts

Alerts open automatically when `available ≤ threshold`. States: `action_needed → ordered → fulfilled` (auto-reopens as a *new* alert if stock falls again).

| Method | Path | Permission | Purpose |
|---|---|---|---|
| GET | `/inventory/alerts` | `inventory.read` | **StockAlert** list; `state` filter |
| POST | `/inventory/alerts/{id}/transition` 🧾 | `inventory.write` | `{ to: "ordered", incomingPurchaseId }` — manual transitions limited to `action_needed → ordered`; `fulfilled` is system-only (via receive) |

---

## 5. Orders

| Method | Path | Permission | Purpose |
|---|---|---|---|
| GET | `/orders` | `orders.read` | List; filters `status` (csv), `paymentStatus`, `b2b`, `q` (order no., customer, email, AWB), `from`, `to`, `carrier` |
| GET | `/orders/{orderNumber}` | `orders.read` | **OrderAdmin** with `allowedTransitions` |
| POST | `/orders/{orderNumber}/transitions` 🔁🧾 | `orders.write` | `{ to, note? }` for `processing`, `packed`; `shipped` requires a shipment (below); `delivered` is set by courier events or manually with `note` + reason. Invalid → `409 INVALID_TRANSITION` (details list `allowed`) |
| POST | `/orders/{orderNumber}/cancel` 🔁🧾 | `orders.write` | `{ reason }` from `placed|processing|packed`; releases stock; if paid, creates a refund (see Payments) |
| POST | `/orders/{orderNumber}/shipments` 🔁🧾 | `orders.write` | Create courier shipment `{ packages[], weightGrams }` → AWB + label; moves `packed → shipped` |
| GET | `/orders/{orderNumber}/shipments/{id}/label` | `orders.read` | Label PDF |
| POST | `/orders/{orderNumber}/shipments/{id}/refresh` | `orders.write` | Pull tracking from the courier now |
| POST | `/orders/{orderNumber}/shipments/{id}/mark` 🧾 | `orders.write` | Manual `delivered | rto` with required note (carrier outage fallback) |
| GET | `/orders/{orderNumber}/invoice` | `orders.read` | Invoice PDF / `?format=json` for **Invoice** |
| POST | `/orders/{orderNumber}/invoice` 🔁🧾 | `orders.write` | Issue invoice (normally automatic at `packed`; manual only if missing). Immutable; corrections via credit note (out of v1) |
| GET | `/orders/{orderNumber}/payments` | `orders.read` | **Payment** attempts |
| POST | `/orders/{orderNumber}/payments/{paymentId}/reconcile` | `orders.write` | Re-fetch from Razorpay and sync status |
| POST | `/orders/{orderNumber}/refunds` 🔁🧾 | `orders.write` | Only for cancelled paid orders: `{ amountPaise ≤ captured, reason }` → Razorpay refund |

Transition table (server-enforced): `placed → processing | cancelled`, `processing → packed | cancelled`, `packed → shipped | cancelled`, `shipped → delivered`. No On-hold. An order cannot enter `processing` while `paymentStatus ≠ paid`.

Order Manager can read PII needed for fulfilment (address, phone); Support has **no** `orders.*` and sees only the minimized context inside tickets.

---

## 6. Replacements

| Method | Path | Permission | Purpose |
|---|---|---|---|
| GET | `/replacements` | `orders.read` | **ReplacementAdmin** list; `status`, `q`, `from`, `to` |
| GET | `/replacements/{reference}` | `orders.read` | Detail with evidence, original order, history |
| POST | `/replacements/{reference}/request-information` 🧾 | `orders.write` | `{ message }` (customer sees it) → `information_needed` |
| POST | `/replacements/{reference}/approve` 🔁🧾 | `orders.write` | `{ note? }`. If stock available: reserves one unit, creates replacement shipment flow → `approved`; if not: `stock_waiting` (auto-resumes on receipt) |
| POST | `/replacements/{reference}/reject` 🧾 | `orders.write` | `{ reason (customer-visible, required) }` |
| POST | `/replacements/{reference}/fulfil` 🔁🧾 | `orders.write` | Dispatch replacement `{ packages[] }` → shipment; status `fulfilled` when shipped |

Replacement dispatch writes a ledger entry `replacement_dispatch` (reduces stock) and carries no payment. No money is returned.

---

## 7. Customers

| Method | Path | Permission | Purpose |
|---|---|---|---|
| GET | `/customers` | `customers.read` | List; `q` (name/email/phone), `type=b2c|b2b`, `joinedFrom/To`, `minSpendPaise`, cursor, `sort=recent|spend|orders` |
| GET | `/customers/{id}` | `customers.read` | Profile summary, lifetime spend, order count, first/last order, GSTIN |
| GET | `/customers/{id}/orders` | `customers.read` | Order summaries |
| GET | `/customers/export` | `customers.read` | CSV (audited; includes PII — Owner/Admin only) |

Customers are read-only for staff. No impersonation. Every PII read of a single customer is audit-logged (`customer.viewed`).

---

## 8. Quotes & B2B

| Method | Path | Permission | Purpose |
|---|---|---|---|
| GET | `/quotes` | `quotes.read` | **QuoteAdmin** list; `status=new|quoted|closed`, `q`, `from`, `to` |
| GET | `/quotes/{reference}` | `quotes.read` | Detail |
| POST | `/quotes/{reference}/respond` 🔁🧾 | `quotes.write` | `{ unitPricePaise, quantity, validUntil, terms }` → status `quoted`, emails the customer |
| POST | `/quotes/{reference}/close` 🧾 | `quotes.write` | `{ reason }` |
| GET | `/orders?b2b=true` | `orders.read` | **B2B orders** (orders with a GSTIN) — same endpoint, filtered; the "B2B orders" page is a view, not a separate resource |

Roles: Inventory Manager gets `quotes.*` per the console grouping (B2B), plus Owner/Admin.

---

## 9. Marketing

All require `marketing.write` (Owner/Admin) unless noted.

### Deals

| Method | Path | Purpose |
|---|---|---|
| GET | `/deals` | **Deal** list; `state` filter |
| POST | `/deals` 🧾 | `{ name, placement: todays_deal|week_deal|other, productId, discountType, value, startsAt, endsAt }` |
| PATCH | `/deals/{id}` 🏷️🧾 | Update |
| POST | `/deals/{id}/deactivate` · `/activate` 🧾 | Pause/resume (frontend "Pause" button) |
| DELETE | `/deals/{id}` | Only if never active |

Rules: one active `todays_deal` at a time (`409 PLACEMENT_TAKEN`); discounts cannot push price below cost (`422`) unless Owner confirms with `force=true`; `startsAt < endsAt`; product must be `on_sale`. State is derived from time + `active`.

### Coupons

| Method | Path | Purpose |
|---|---|---|
| GET | `/coupons` | **Coupon** list |
| POST | `/coupons` 🧾 | `{ code, discountType, value, minOrderPaise, usageLimit, perCustomerLimit, expiresOn, eligibility }` — `code` unique, uppercase `[A-Z0-9_-]{4,20}` |
| PATCH | `/coupons/{id}` 🏷️🧾 | `code` immutable once used |
| POST | `/coupons/{id}/deactivate` · `/activate` 🧾 | |
| GET | `/coupons/{id}/redemptions` | Redemption log (order, customer, amount) |

### Carts: abandoned & offered

Abandoned = account carts idle ≥ configured threshold (default 2 h) with items and an email. Staff can **Make an offer** (a one-time discount for that cart).

| Method | Path | Purpose |
|---|---|---|
| GET | `/carts/abandoned` | **AbandonedCart** list; `state=abandoned|offered|recovered|expired` |
| GET | `/carts/abandoned/{id}` | Detail |
| POST | `/carts/abandoned/{id}/offer/preview` | `{ discountType, value }` → computed `discountPaise`, `discountedTotalPaise`, validations |
| POST | `/carts/abandoned/{id}/offer` 🔁🧾 | Create & send **CartOffer** (`expiresAt` default 72 h). Ineligible if cart recovered/expired |
| POST | `/carts/abandoned/{id}/offer/retry` 🔁🧾 | Retry a failed notification |

The offer is redeemed through the customer cart (`GET /cart/offer`) and applied server-side at checkout (`offerId`). Frontend gap: the console’s current **"Send reminder"** has no counterpart in the requirements; it maps to *Make an offer* (an offer with `value: 0` is not allowed — see [frontend-integration.md](./frontend-integration.md)).

### Broadcasts (offer broadcast)

| Method | Path | Purpose |
|---|---|---|
| POST | `/broadcasts/preview` | `{ channels, audience, subject, message }` → `audienceSize`, rendered preview, warnings (opt-out excluded, consent) |
| POST | `/broadcasts` 🔁🧾 | Send now or `scheduledFor`; audience types: `all_customers`, `b2c`, `b2b`, `recent_buyers(days)`, `wishlist_of(productId)` |
| GET | `/broadcasts` | History |
| GET | `/broadcasts/{id}` | Detail + **metrics** (sent/delivered/opened/clicked/failed) |
| POST | `/broadcasts/{id}/cancel` | Only while `scheduled` |

Customers who opted out of marketing are excluded server-side; every send is audited with audience size.

---

## 10. Support

Tickets are created from the customer side (order help, assistant handoff). Statuses are only **`new`** and **`resolved`**. Staff cannot reply to customers from the console in v1 — they read context, add **internal notes**, and resolve.

| Method | Path | Permission | Purpose |
|---|---|---|---|
| GET | `/tickets` | `support.read` | **Ticket** list; `status`, `category`, `q`, `from`, `to`, `assignedTo=me` |
| GET | `/tickets/{reference}` | `support.read` | **TicketDetail**: customer contact, read-only transcript, minimized order context (no address, no full payment), internal notes |
| POST | `/tickets/{reference}/notes` 🧾 | `support.write` | `{ text }` internal note |
| POST | `/tickets/{reference}/assign` 🧾 | `support.write` | `{ staffId | null }` |
| POST | `/tickets/{reference}/resolve` 🏷️🧾 | `support.write` | `{ resolutionNote (required) }` → `resolved`. `422 NOTE_REQUIRED` if none |
| POST | `/tickets/{reference}/reopen` 🧾 | `support.write` | Only Owner/Admin; back to `new` |

---

## 11. Knowledge sync

Publishes the current catalogue to the assistant's knowledge snapshot. Staff review what will change first.

| Method | Path | Permission | Purpose |
|---|---|---|---|
| GET | `/knowledge-sync/preview` | `knowledge_sync.manage`* | **KnowledgeSyncPreview** (new / updated / removed, with changed fields) |
| POST | `/knowledge-sync/jobs` 🔁🧾 | `knowledge_sync.manage`* | `{ catalogueVersion }` → `202` **KnowledgeSyncJob**; `409 SYNC_RUNNING` if one is in progress; `409 CATALOGUE_CHANGED` if preview is stale |
| GET | `/knowledge-sync/jobs` | | History |
| GET | `/knowledge-sync/jobs/{id}` | | Progress (poll or SSE) |
| POST | `/knowledge-sync/jobs/{id}/retry` 🔁🧾 | | Retry a failed job (re-indexes failed items only) |

\* Proposed key; Owner/Admin by default.

---

## 12. Staff

Owner/Admin only (`staff.manage`). Roles are one or more of `owner_admin`, `inventory_manager`, `order_manager`, `support`. `owner_admin` is standalone (cannot be combined).

| Method | Path | Purpose |
|---|---|---|
| GET | `/staff` | **StaffMember** list; `state`, `role`, `q` |
| POST | `/staff/invitations` 🔁🧾 | `{ fullName, email, roles[] }` → state `invited`, email with 72 h setup link. `409 EMAIL_TAKEN` |
| POST | `/staff/{id}/resend-invitation` 🧾 | New token; old invalidated |
| PATCH | `/staff/{id}` 🏷️🧾 | `fullName`, `roles[]`. Role changes revoke that user’s sessions |
| POST | `/staff/{id}/deactivate` 🧾 | Revokes all sessions. `409 LAST_OWNER` if it would leave no active Owner/Admin; cannot deactivate self |
| POST | `/staff/{id}/activate` 🧾 | |
| POST | `/staff/{id}/reset-password` 🧾 | Sends reset link |

Staff cannot be deleted (audit integrity) — only deactivated.

---

## 13. Staff activity (audit)

| Method | Path | Permission | Purpose |
|---|---|---|---|
| GET | `/audit` | `audit.read` | Search **AuditEvent**; `actor`, `module`, `action`, `entityType`, `entityId`, `outcome`, `from`, `to`, `q`, cursor |
| GET | `/audit/{id}` | `audit.read` | Detail incl. before/after diff, IP, device, request ID |
| GET | `/audit/export` | `audit.read` | CSV (itself audited) |

Append-only: there is no update or delete. Retention ≥ 7 years. Sensitive fields (passwords, OTPs, tokens) are never stored in `before/after`.

---

## 14. Policies

| Method | Path | Permission | Purpose |
|---|---|---|---|
| GET | `/policies` | `policies.write` | List with current published + draft state |
| GET | `/policies/{key}` | `policies.write` | Draft + versions |
| PUT | `/policies/{key}/draft` 🏷️🧾 | `policies.write` | `{ title, summary, points[] }` (or rich body) |
| POST | `/policies/{key}/publish` 🧾 | `policies.write` | Publishes a new immutable version; storefront serves the latest |
| GET | `/policies/{key}/versions` | `policies.write` | History |

---

## 15. Reviews moderation

Proposed (needed because reviews are moderated before publishing).

| Method | Path | Permission | Purpose |
|---|---|---|---|
| GET | `/reviews` | `reviews.moderate` | Queue; `status=pending|published|rejected`, `productId` |
| POST | `/reviews/{id}/publish` · `/reject` 🧾 | `reviews.moderate` | `reject` needs `reason` |
| POST | `/reviews/{id}/unpublish` 🧾 | `reviews.moderate` | |
