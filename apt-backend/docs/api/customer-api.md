# Customer & public API

> **Read with README §1.5–§2.3.** Bodies shown in this file are the inner `data` payload: on the wire every answer is wrapped in the response envelope (`success`, `message`, `data`, `meta`, `error`). Error codes are UPPER_SNAKE_CASE, auth is a 15-minute JWT access token plus a rotating refresh token (no CSRF token, no session cookie), and file endpoints answer with a signed link instead of the file. `openapi.generated.json` is exact.

Base: `/api/v1`. Conventions (envelopes, pagination, idempotency, errors) are in [README.md](./README.md); object shapes in [schemas.md](./schemas.md).

Legend — **Auth**: `public` (no session), `guest` (guest cart cookie allowed), `customer` (customer session required). 🔁 = requires `Idempotency-Key`.

## Contents

[1 Catalogue](#1-catalogue) · [2 Storefront content](#2-storefront-content) · [3 Auth](#3-auth) · [4 Account](#4-account) · [5 Cart](#5-cart) · [6 Checkout](#6-checkout) · [7 Payments](#7-payments) · [8 Orders](#8-orders) · [9 Replacements](#9-replacements) · [10 Reviews](#10-reviews) · [11 Media](#11-media-uploads) · [12 Quotes](#12-bulk-quotes) · [13 Assistant](#13-assistant) · [14 Back-in-stock](#14-back-in-stock)

---

## 1. Catalogue

Only products with `publication = on_sale` are ever returned. Draft/stopped products return `404`.

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/products` | public | List/search/filter |
| GET | `/products/suggestions?q=` | public | Typeahead (products, categories, brands; max 8) |
| GET | `/products/{idOrSlug}` | public | Product detail |
| GET | `/products/{idOrSlug}/reviews` | public | Reviews (cursor) |
| GET | `/products/{idOrSlug}/related` | public | Related products |
| GET | `/categories` | public | Category tree with spec filter definitions |
| GET | `/categories/{idOrSlug}` | public | One category |
| GET | `/brands` | public | Enabled brands with product counts |
| GET | `/deals` | public | Currently active deals |

### `GET /products`

| Query | Type | Notes |
|---|---|---|
| `q` | string | Full text over name, brand, SKU, model, category, specs. Min 2 chars. Empty → all |
| `category` | slug | Includes descendants. Repeatable |
| `subcategory` | slug | Leaf or mid-level node |
| `brand` | id/slug | Repeatable (OR) |
| `availability` | enum | `in_stock`, `low_stock`, `out_of_stock`, `pre_order`; repeatable |
| `minPricePaise` / `maxPricePaise` | int | Applies to the effective selling price |
| `spec.<key>` | string | Enum spec exact match, repeatable (OR within a key, AND across keys) |
| `specRange.<key>` | `min..max` | Numeric spec range, e.g. `specRange.capacity=1500..3000` |
| `deal` | bool | Only products with an active deal |
| `sort` | enum | `relevance` (default with `q`), `newest`, `price_asc`, `price_desc`, `rating`, `popularity` |
| `limit`, `cursor` | | Pagination (default 25, max 100) |
| `include` | csv | `facets`, `total` |

Unknown filter keys return `400 UNKNOWN_FILTER` (strict). `spec.*` keys are validated against the category's spec schema.

```http
GET /api/v1/products?category=batteries&brand=brd_01J8&specRange.capacity=1500..3000&sort=price_asc&include=facets,total
```
```json
{
  "data": [ { "id": "prd_01J9…", "slug": "voltedge-4s-1500mah-lipo-battery", "name": "…", "price": { "sellingPaise": 249000, "mrpPaise": 299000, "discountPercent": 17, "taxInclusive": true, "gstRatePercent": 18 }, "availability": { "state": "in_stock", "available": 34 } } ],
  "page": { "limit": 25, "nextCursor": null, "hasMore": false, "total": 12 },
  "facets": { "brands": [ { "id": "brd_01J8", "name": "VoltEdge", "count": 8 } ], "price": { "minPaise": 49000, "maxPaise": 1899000 }, "specs": [ … ] }
}
```
Caching: `Cache-Control: public, max-age=30, stale-while-revalidate=120`, `ETag` supported.

### `GET /products/{idOrSlug}`
Returns **ProductDetail**. `404 PRODUCT_NOT_FOUND` for non-saleable products. A slug that was renamed returns `301`/`308` to the current canonical slug (header `Location`) — never 404 for known old slugs.

### `GET /categories`
Returns the enabled tree (`Category[]`) including `specFields` (drives filter UI and spec labels), so the web filter sidebar no longer needs hard-coded spec definitions.

---

## 2. Storefront content

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/storefront/home` | public | Hero, homepage categories, today’s deal, week deals, benefits (one call, cached) |
| GET | `/storefront/navigation` | public | Header navigation: categories → subcategory groups |
| GET | `/policies` | public | Published policies (list) |
| GET | `/policies/{key}` | public | `shipping`, `warranty`, `returns`→**replacements**, `privacy`, `terms` (keys fixed by requirements/policy list) |
| GET | `/storefront/config` | public | Free-shipping threshold, support email/phone, supported payment methods, replacement window days, business address (no secrets) |

`/storefront/home` returns `ETag`; clients revalidate. Only the **applied** (published) storefront version is visible — drafts never leak.

---

## 3. Auth

Two realms. Customer endpoints live under `/auth/*`, staff under `/auth/staff/*`. Sessions: cookie (web) or bearer (`X-Client: mobile`). See README §Auth.

### 3.1 Customer

| Method | Path | Auth | Notes |
|---|---|---|---|
| POST | `/auth/register` | public | Start sign-up: `{ fullName, email, phone, password }`. Sends email OTP. → `201 { challenge: OtpChallenge }` |
| POST | `/auth/otp/verify` | public | `{ challengeId, code }` → session (customer). Email must be verified before account is active |
| POST | `/auth/otp/resend` | public | `{ challengeId }`. `429` before `resendAvailableAt` (30 s) |
| POST | `/auth/login` | public | `{ identifier, password }` (email or phone) → session; or `{ challenge }` when step-up verification is required |
| POST | `/auth/login/otp` | public | Passwordless: `{ identifier }` → `OtpChallenge` (then `/auth/otp/verify`) |
| POST | `/auth/profile/complete` | customer | Mandatory profile completion `{ fullName, phone, gstin? }` before checkout |
| POST | `/auth/password/forgot` | public | `{ email }` → always `202` (no account enumeration) |
| POST | `/auth/password/reset` | public | `{ token, newPassword }`; token single-use, 1 h |
| POST | `/auth/password/change` | customer | `{ currentPassword, newPassword }`; revokes other sessions |
| GET | `/auth/session` | any | Current session/user or `401` |
| POST | `/auth/logout` | any | Revokes this session. `204` |
| POST | `/auth/logout-all` | customer | Revokes every session |

OTP rules: 6 digits, 5-min expiry, 3 attempts per challenge, then a 60 s cooldown (`429 OTP_COOLDOWN` with `Retry-After`). Verification and failure responses are the same shape regardless of whether the account exists.

```http
POST /api/v1/auth/otp/verify
{ "challengeId": "otc_01J…", "code": "482913" }
```
```json
{ "realm": "customer", "expiresAt": "…", "user": { "id": "usr_01J…", "fullName": "Arjun Mehta" } }
```
Errors: `400 OTP_INVALID` (with `attemptsRemaining`), `410 OTP_EXPIRED`, `429 OTP_COOLDOWN`.

### 3.2 Staff

Staff sign-in is **email + password only** — no role selector (the front end's role picker is demo-only). Roles come from the staff record. Staff accounts are never self-registered.

| Method | Path | Auth | Notes |
|---|---|---|---|
| POST | `/auth/staff/login` | public | `{ email, password }`. Only email addresses; phone/username rejected `400`. Lock after 5 failures / 15 min (`401 INVALID_CREDENTIALS` (also when locked), generic message to avoid enumeration where possible) |
| POST | `/auth/staff/setup` | public | `{ token, password }` — accept invite (72 h token), sets password, activates |
| POST | `/auth/staff/forgot` | public | `{ email }` → always `202` |
| POST | `/auth/staff/reset` | public | `{ token, newPassword }` (1 h) |
| POST | `/auth/staff/password/change` | staff | Revokes other staff sessions |

Deactivated staff: login `403 ACCOUNT_DEACTIVATED`; existing sessions are revoked immediately on deactivation.

---

## 4. Account

All `customer`. Resources are scoped to the session user; foreign IDs return `404`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/me` | Profile (**CustomerUser**) |
| PATCH | `/me` | `fullName`, `alternatePhone`, `gstin`, `preferences` (If-Match optional) |
| POST | `/me/email/change` | `{ newEmail, password }` → OTP to new email. Verify via `/auth/otp/verify` |
| POST | `/me/phone/change` | `{ newPhone }` → OTP |
| PUT | `/me/avatar` | `{ mediaId }` (see [Media](#11-media-uploads)); `DELETE` clears it |
| GET | `/me/addresses` | List |
| POST | `/me/addresses` | Create (`type`, `isDefault`) — pin code validated; max 10 |
| PATCH | `/me/addresses/{id}` | Update (does **not** alter past orders — they hold snapshots) |
| DELETE | `/me/addresses/{id}` | Delete; if default, next becomes default |
| GET | `/me/wishlist` | `ProductSummary[]` (unpublished items shown as `unavailable: true`) |
| PUT | `/me/wishlist/{productId}` | Add (idempotent) |
| DELETE | `/me/wishlist/{productId}` | Remove |
| POST | `/me/wishlist/merge` | Merge local wishlist after login: `{ productIds[] }` |
| GET/PUT | `/me/preferences` | `notificationChannel: whatsapp | email` |
| DELETE | `/me` | Request account deletion (soft; orders/invoices retained for statutory period) — 202 |

---

## 5. Cart

The cart is **server-owned**. Guests get an opaque `zp_cart` cookie (httpOnly, 30 days); signed-in customers use the account cart. Totals, shipping, discount and tax always come from the server — clients never compute money.

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/cart` | guest | Current cart (**Cart**) |
| POST | `/cart/items` | guest | `{ productId, quantity }` — adds or increases; capped by availability (`warnings[]`) |
| PATCH | `/cart/items/{lineId}` | guest | `{ quantity }` (0 removes) |
| DELETE | `/cart/items/{lineId}` | guest | Remove |
| DELETE | `/cart` | guest | Clear |
| POST | `/cart/coupon` | guest | `{ code }` → **CouponValidation** and updated cart. Errors: `422 COUPON_INVALID`, `COUPON_EXPIRED`, `COUPON_MIN_ORDER`, `COUPON_LIMIT_REACHED`, `COUPON_NOT_ELIGIBLE` |
| DELETE | `/cart/coupon` | guest | Remove coupon |
| POST | `/cart/merge` | customer | Merge guest cart into the account cart at sign-in (quantity = max or sum capped at availability; documented rule: **sum, capped**) |
| GET | `/cart/offer` | customer | Active **CartOffer** (from "Make an offer") and its redemption state |

Responses are the full `Cart`. Mutations return `409 stock_changed` only if a hard conflict exists; otherwise quantities are clamped and `warnings` explain.

---

## 6. Checkout

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/checkout/serviceability` | guest | `{ postalCode }` → **Serviceability** (DTDC); used on cart & checkout |
| POST | `/checkout/preview` | customer | `{ shippingAddressId, billingAddressId?, gstin?, couponCode?, offerId? }` → **CheckoutPreview** (authoritative GST split by place of supply, shipping, discount) |

Preview is **not** a reservation. It returns `expiresAt` (15 min). Final amounts are recomputed when the order is placed; if they differ from the displayed preview the order is rejected with `409 PRICE_CHANGED` + the new preview.

### `POST /orders` 🔁 — place order

Creates the order and reserves stock atomically, in `placed` status with `paymentStatus: pending`. A reservation hold is kept while payment is outstanding (default 30 min, configurable).

```http
POST /api/v1/orders
Idempotency-Key: 6f1b…
{
  "shippingAddressId": "adr_01J…",
  "billingAddressId": "adr_01J…",
  "gstin": "29ABCDE1234F1Z5",
  "couponCode": "BUILD10",
  "offerId": null,
  "previewToken": "…",
  "notes": ""
}
```
```json
{ "order": { "id": "ord_01J…", "orderNumber": "ZP-240912", "status": "placed", "paymentStatus": "pending", "totalPaise": 2148000 },
  "payment": { "paymentId": "pay_01J…", "provider": "razorpay", "keyId": "rzp_test_…", "providerOrderId": "order_Nx…", "amountPaise": 2148000, "currency": "INR" } }
```
Errors: `409 STOCK_UNAVAILABLE` (details list lines + available), `409 PRICE_CHANGED`, `422 ADDRESS_NOT_SERVICEABLE`, `422 profile_incomplete`, `422 GSTIN_INVALID`, `422 coupon_*`, `409 IDEMPOTENCY_CONFLICT` (same key, different body).

Replaying the same key + body returns the original `201` response.

---

## 7. Payments

Payment confirmation is **server-trusted only via Razorpay webhook (and server-side verify)**. A client "success" callback never marks an order paid.

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/orders/{orderNumber}/payments` 🔁 | customer | New payment attempt (after failure/abandonment) → **PaymentSession**. Allowed while order is `placed`, unpaid, and reservation active |
| POST | `/payments/{paymentId}/verify` | customer | `{ razorpayPaymentId, razorpayOrderId, razorpaySignature }` — server verifies HMAC and re-fetches from Razorpay; returns the updated **Payment**. Idempotent. Optimistic UX only — webhook is authoritative |
| GET | `/payments/{paymentId}` | customer | Status polling (`created|pending|paid|failed|expired`) |
| POST | `/orders/{orderNumber}/payments/cancel` | customer | Abandon unpaid order → order `cancelled`, stock released |

If payment is not completed before `retryUntil`, a job expires the payment, cancels the order, and releases reserved stock (`order.cancelled` event, reason `payment_timeout`).

---

## 8. Orders

All `customer`; lookup by human `orderNumber` (`ZP-…`) or `ord_` id.

| Method | Path | Purpose |
|---|---|---|
| GET | `/me/orders` | List (**OrderSummary**). Filters: `status`, `from`, `to`, `q` (order no./product). Cursor-paged |
| GET | `/me/orders/{orderNumber}` | **OrderDetail** incl. per-line flags `canReview`, `canRequestReplacement` and deadlines |
| GET | `/me/orders/{orderNumber}/tracking` | Shipment status + DTDC event timeline |
| GET | `/me/orders/{orderNumber}/invoice` | PDF (`Content-Type: application/pdf`) of the immutable invoice; `404 INVOICE_NOT_ISSUED` before packing |
| POST | `/me/orders/{orderNumber}/cancel` | Only while `placed`/`processing`/`packed`; `{ reason }`. Triggers refund flow if paid. `409 ORDER_NOT_CANCELLABLE` after shipping |
| POST | `/me/orders/{orderNumber}/support-ticket` | Raise a support ticket about this order: `{ category, message }` → `Ticket` (`TKT-####`) |

Status vocabulary: `placed → processing → packed → shipped → delivered`, or `cancelled`. There is no On-hold state. Payment state is separate (`pending|paid|failed|expired`; refunds shown as `refund` sub-object on cancel).

> Frontend note: the current UI's statuses `Processing / Shipped / Delivered / Cancelled` map onto this, and "Return/Refund" copy becomes **Replacement**. See [frontend-integration.md](./frontend-integration.md).

---

## 9. Replacements

Replacement-only after-sales: no refund-on-return. Eligible reasons: `damaged_on_arrival`, `product_fault`, `wrong_item`, `other_eligible`. Window = product `replacementWindowDays` from delivery.

| Method | Path | Purpose |
|---|---|---|
| GET | `/me/replacements` | List (**ReplacementRequest**) |
| GET | `/me/replacements/{reference}` | Detail |
| POST 🔁 | `/me/replacements` | `{ orderNumber, orderLineId, reason, description, mediaIds[] }`. Evidence images required for `damaged_on_arrival`/`product_fault` |
| POST | `/me/replacements/{reference}/information` | Respond when status is `information_needed`: `{ message, mediaIds[] }` |

Errors: `422 OUTSIDE_REPLACEMENT_WINDOW`, `409 REPLACEMENT_EXISTS` (one open request per line), `422 NOT_DELIVERED`, `422 EVIDENCE_REQUIRED`.

Statuses: `requested → information_needed ↔ requested → approved | rejected → (stock_waiting) → fulfilled`. When fulfilled, a replacement shipment is created (no new payment) and linked via `replacementOrderNumber`.

---

## 10. Reviews

Verified-purchase only; one review per delivered order line.

| Method | Path | Purpose |
|---|---|---|
| GET | `/me/reviews/eligible` | **ReviewEligibility[]** (delivered, not yet reviewed) |
| GET | `/me/reviews` | My submitted reviews with moderation `status` (`pending|published|rejected`) |
| POST 🔁 | `/me/reviews` | `{ orderLineId, rating (1–5), title?, body, mediaIds[] }` → `201`, `status: pending` unless auto-publish enabled |
| PATCH | `/me/reviews/{id}` | Edit within 14 days; resets moderation |
| DELETE | `/me/reviews/{id}` | Withdraw |

Errors: `422 not_verified_purchase`, `409 review_exists`, `422 profanity_or_pii` (content check).

---

## 11. Media uploads

Binary data never passes through the API. Two-step signed upload:

1. `POST /media/uploads` `{ purpose, contentType, sizeBytes, sha256? }` → `{ uploadId, url, method: "PUT", headers, expiresAt }`
   - `purpose`: `review_image`, `replacement_evidence`, `avatar`, `quote_attachment`
   - Limits: images `image/jpeg|png|webp`, ≤ 5 MB (avatar ≤ 2 MB); `413`/`415` otherwise
2. Client `PUT`s the bytes to the signed URL.
3. `POST /media/uploads/{uploadId}/complete` → `MediaRef` (`id` is what other endpoints accept as `mediaIds`). The server scans/validates magic bytes, strips EXIF, generates variants.

Unreferenced uploads are purged after 24 h.

---

## 12. Bulk quotes

Public (no account required); heavily rate-limited (`5/hour/IP`) with bot protection.

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST 🔁 | `/quotes` | public | Submit **QuoteRequest** → `201 { reference: "BQ-1048", status: "new" }` |
| GET | `/me/quotes` | customer | My quote requests (linked by account email) |
| GET | `/me/quotes/{reference}` | customer | Detail incl. staff **response** (price, validity, terms) |
| POST | `/me/quotes/{reference}/accept` | customer | Accept a quoted price → creates a draft checkout hint (`orderIntent`) — **open decision** (§11 of requirements); not in v1 unless approved |

Validation: `quantity ≥ 1`, valid GSTIN (checksum + state code), either `productId` or `customBuild=true`, phone E.164.

---

## 13. Assistant

AI shopping assistant, grounded on the **synced knowledge snapshot** (see admin knowledge sync). It recommends only saleable products with canonical links and escalates to support tickets.

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/assistant/conversations` | guest/customer | → `{ id }` |
| POST | `/assistant/conversations/{id}/messages` | same | `{ text }` → **AssistantMessage** (streams via `Accept: text/event-stream` or returns JSON) |
| GET | `/assistant/conversations/{id}` | same | Transcript |
| POST | `/assistant/conversations/{id}/handoff` | customer | `{ summary? }` → creates a **Ticket** (`TKT-####`) with the transcript attached; the assistant does not promise outcomes |

Rules: ≤ 3 recommended products per message; product IDs are re-validated against live catalogue before returning; no order/payment data is disclosed to guests; message length ≤ 1000 chars; `429` rate limits per session.

---

## 14. Back-in-stock

| Method | Path | Auth | Purpose |
|---|---|---|---|
| PUT | `/products/{id}/back-in-stock` | customer | Subscribe (idempotent). Notified once when available again (email or WhatsApp per preference) |
| DELETE | `/products/{id}/back-in-stock` | customer | Unsubscribe |
| GET | `/me/back-in-stock` | customer | Active subscriptions |

Subscriptions count toward the admin **Demand** view.
