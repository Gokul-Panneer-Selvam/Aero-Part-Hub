# AeroPartHub API v1 — Reference

**Status:** Design baseline (v0.1). Most of it is built. For the exact contract of the running API use [`openapi.generated.json`](./openapi.generated.json); [`implementation-status.md`](./implementation-status.md) lists differences.
**Derived from:** [`zeptron-backend-requirements.md`](../../zeptron-backend-requirements.md) and the working storefront/admin front end in `apt-ecommerce` (web + mobile). Where the two disagree, the requirements document wins and the difference is listed in [`frontend-integration.md`](./frontend-integration.md).
**Audience:** backend engineers, front-end engineers, QA.

> The requirements document says its endpoint names are *logical resources, not a final URL contract*. This reference proposes that contract. Anything marked **(proposed)** is a decision this document makes that the product owner should confirm; anything marked **(open)** depends on an external decision in requirements §11.

## Contents

| File | What it covers |
|---|---|
| **README.md** (this file) | Conventions, authentication, authorization, errors, pagination, state machines, permission matrix |
| [schemas.md](./schemas.md) | Every request/response object (JSON) |
| [customer-api.md](./customer-api.md) | Public catalogue, storefront content, auth, account, cart, checkout, payments, orders, replacements, reviews, quotes, assistant |
| [admin-api.md](./admin-api.md) | Everything under `/api/v1/admin` — catalogue, storefront drafts, inventory, orders, marketing, support, staff, analytics, GST |
| [webhooks-and-events.md](./webhooks-and-events.md) | Razorpay / courier / notification-provider webhooks, domain events, background jobs |
| [frontend-integration.md](./frontend-integration.md) | Mapping from today's mock `ApiClient` to real endpoints, and the front-end changes the requirements force |
| [openapi.generated.json](./openapi.generated.json) | **Exact** contract of the running API, written by `scripts/export_openapi.py`; the frontend types are generated from the same schema |
| [AeroPartHub.postman_collection.json](./AeroPartHub.postman_collection.json) | Postman collection of every endpoint (import it, then follow its description); rebuild with `scripts/export_postman.py` |
| [implementation-status.md](./implementation-status.md) | Where the design documents and the built API differ |
| [openapi.yaml](./openapi.yaml) | The original hand-written OpenAPI 3.1 design |

---

## 1. Conventions

### 1.1 Base URL, format, versioning

- Base path: `/api/v1`. JSON only (`Content-Type: application/json; charset=utf-8`), except file uploads (review photos/videos and similar are sent as the raw request body) and file downloads (CSV/PDF).
- Breaking changes ship as `/api/v2`. Additive changes (new optional fields, new endpoints) stay in v1, so clients must ignore unknown fields.
- OpenAPI 3.1 is served at `GET /api/v1/openapi.json` (generated from the same validation schemas the server uses).
- Health: `GET /api/v1/health` (liveness), `GET /api/v1/ready` (dependencies). Unauthenticated, no data.

### 1.2 Identifiers and values

| Thing | Convention |
|---|---|
| Resource IDs | Prefixed ULIDs, e.g. `prd_01J9Z…`, `ord_…`, `usr_…`. Immutable. Never SKU, name or email. |
| Human references | Orders `ZP-` + sequence (e.g. `ZP-240831`), quotes `BQ-####`, tickets `TKT-####`, replacements `RR-####`, invoices per the approved numbering scheme. Unique, shown to people, accepted in URLs where noted. |
| Money | **Integer paise** in fields suffixed `Paise` (₹2,490 → `249000`). Currency is always INR; `currency` is only echoed on order/payment/invoice objects. No floats anywhere. |
| Tax rates | Percent as a decimal number in fields suffixed `Percent` (`18`, `5`, `0.25`). |
| Timestamps | ISO‑8601 UTC with `Z` (`2026-11-14T10:42:00Z`). Clients format to `Asia/Kolkata`. |
| Business dates | Date-only fields (`expiresOn`, `startsOn`) are `YYYY-MM-DD` interpreted in `Asia/Kolkata`. |
| Enums | `snake_case` lowercase strings (`out_of_stock`). Display text is the client's job. |
| Booleans/nulls | Optional fields are omitted or `null`; never empty strings as "unset". |
| Email / phone | Stored normalized (lower-case email; E.164 phone, `+91` default). Responses return the normalized form. |

### 1.3 Standard headers

| Header | Direction | Purpose |
|---|---|---|
| `X-Request-Id` | req (optional) / resp (always) | Correlation ID. Echoed on every response and in every error body; written to logs and the audit trail. |
| `Idempotency-Key` | req | **Required** on: `POST /orders`, `POST /orders/{id}/payments`, shipment creation, replacement approval, receiving an incoming purchase, quote submission, `POST …/offers`, broadcast send, invoice generation. UUID, ≤ 64 chars, unique per client intent. A replay with the same key and same body returns the original response (`Idempotent-Replay: true`); same key with a different body → `409 IDEMPOTENCY_CONFLICT`. Keys expire after 24 h. |
| `ETag` / `If-Match` | resp / req | Versioned resources (products, storefront drafts, policies, staff) return `ETag: "<version>"`. Updates **must** send `If-Match`; mismatch → `412 PRECONDITION_FAILED` (use `409` for state conflicts, see §1.6). |
| `X-Client` | req (optional) | `web`, `mobile`, `admin-web`, `admin-mobile` — analytics/rate-limit bucketing only; never used for authorization. |
| `RateLimit-Limit`, `RateLimit-Remaining`, `RateLimit-Reset`, `Retry-After` | resp | On `429` and on every rate-limited route. |
| `Accept-Language` | req | Optional; error `messageKey` is stable, `message` may be localized later. |

### 1.4 Pagination, sorting, filtering

List endpoints use **cursor pagination**:

```
GET /api/v1/admin/orders?limit=25&cursor=eyJpZCI6Im9yZF8…&sort=-placedAt&status=processing
```

```json
{
  "data": [ /* resources */ ],
  "page": { "limit": 25, "nextCursor": "eyJpZCI6…", "hasMore": true }
}
```

- `limit` default 25, max 100 (storefront product grid max 60). Larger → `400`.
- `sort` is a comma list from a **per-endpoint whitelist**; `-field` is descending. Unknown field → `400 INVALID_SORT`.
- Filters are explicit query params documented per endpoint; unknown filters → `400 UNKNOWN_FILTER` (silent ignores hide bugs).
- Cursors are opaque and only valid with the same filters/sort. Expired/invalid → `400 INVALID_CURSOR`.
- Where a UI needs a total (e.g. "48 products found"), add `?include=total`; the server returns `page.total` (may be an estimate above 10 000 — then `page.totalIsEstimate: true`).
- Exports (`…/export`) take the **same filter params** as the list so a CSV always matches what's on screen.

### 1.5 Response envelope

**Every** JSON answer, success or failure, has the same shape. Keys are camelCase.

```json
{
  "success": true,
  "message": "Request successful",
  "data": { "id": "ord_01J…", "orderNumber": "ZP-240831", "status": "placed" },
  "meta": { "timestamp": "2026-12-13T10:42:00Z", "requestId": "req_01J9ZK3Q8M…" },
  "error": null
}
```

- `data` is the resource, or the array for a list. Lists also carry `meta.pagination` (`limit`, `nextCursor`, `hasMore`, `total`); other list extras (`facets`, `summary`, `noResults`) live in `meta`.
- `message` is a generic text per outcome ("Request successful", "Created successfully"); per-endpoint wording is not used. Branch on `success` and `error.code`, never on `message`.
- `meta.requestId` is the same id as the `X-Request-Id` response header and the one in every server log line for that request.
- `201 Created` returns the created resource plus `Location`. `204 No Content` has no body.
- **Files are never streamed.** Endpoints that produce a file (invoice, packing slip, label, evidence photo, reports, exports, data export) answer with a link: `data = { url, filename, contentType, sizeBytes, expiresAt }`. The file sits in object storage (Cloudflare R2) and `url` is a signed link valid for 10 minutes; the client opens it to download. Nothing about the link needs a token.
- The machine-readable contract of exactly this wire format is `openapi.generated.json` (made from the running app by `scripts/export_openapi.py`). The hand-written `openapi.yaml` is the original target contract and may differ in details.

### 1.6 Errors

```json
{
  "success": false,
  "message": "Only 3 units of VE-6S-2200 are available.",
  "data": null,
  "meta": { "timestamp": "2026-12-13T10:42:00Z", "requestId": "req_01J9ZK3Q8M…" },
  "error": {
    "code": "INSUFFICIENT_STOCK",
    "message": "Only 3 units of VE-6S-2200 are available.",
    "details": [ { "field": "items[0].quantity", "code": "MAX_AVAILABLE", "message": "Maximum 3" } ]
  }
}
```

- `error.code` is **UPPER_SNAKE_CASE** and stable: branch on it. `error.message` is safe to show. `error.details` appears only for field-level problems (validation, cart warnings) and is a list of `{field, code, message}`. Field-level codes (`details[].code`), cart warning codes and shipping `reason` values are UPPER_SNAKE_CASE too (`REQUIRED`, `STOCK_CAPPED`, `NOT_SERVICEABLE`).
- **No stack trace, SQL, provider text or secret is ever sent.** The full error with its traceback is written to the server log (JSON, one line per event) with the same `requestId`, so support finds it from the id the customer quotes.
- Anything unexpected is `500 INTERNAL_ERROR` with a generic message.

| HTTP | When | Typical `error.code` values |
|---|---|---|
| `400` | Malformed or invalid input | `BAD_REQUEST`, `INVALID_CURSOR`, `INVALID_SORT`, `GSTIN_INVALID` |
| `401` | No, expired or invalid token | `UNAUTHORIZED`, `TOKEN_EXPIRED` (refresh and retry), `TOKEN_INVALID`, `REFRESH_TOKEN_INVALID`, `REFRESH_TOKEN_REUSED` |
| `403` | Not permitted | `FORBIDDEN`, `FORBIDDEN_ORIGIN` (browser call from an origin that is not ours) |
| `404` | Missing **or not owned by you** (anti-enumeration) | `NOT_FOUND`, `PRODUCT_NOT_FOUND` |
| `409` | State/concurrency conflict | `CONFLICT`, `DUPLICATE_RECORD`, `EMAIL_TAKEN` |
| `412` | `If-Match` didn't match | `PRECONDITION_FAILED` |
| `413` | Body or upload too large | `PAYLOAD_TOO_LARGE`, `FILE_TOO_LARGE` |
| `422` | Business-rule or validation failure | `VALIDATION_FAILED`, `INSUFFICIENT_STOCK`, `COUPON_NOT_FOUND` |
| `429` | Rate limited | `RATE_LIMITED` (with `Retry-After`) |
| `502/504` | A provider failed. Named after the provider | `PAYMENT_PROVIDER_UNAVAILABLE` / `PAYMENT_PROVIDER_TIMEOUT`, `SOCIAL_PROVIDER_UNREACHABLE` / `SOCIAL_PROVIDER_TIMEOUT`, `CARRIER_UNAVAILABLE`; anything else `UPSTREAM_UNAVAILABLE` / `UPSTREAM_TIMEOUT` |
| `503` | Our own dependency is down | `DATABASE_UNAVAILABLE` |

Auth failures are deliberately generic: `Invalid email or password.` / `That code is incorrect or has expired.` — identical for unknown account, wrong secret and locked account (lock surfaces only as the generic message plus `Retry-After` after the threshold).

---

## 2. Authentication

### 2.1 Two realms

| Realm | Who | Methods | Session |
|---|---|---|---|
| **customer** | guests become customers | email **or** mobile; password and/or OTP per the approved customer experience **(open §11.2)** | Customer session (long "remember me" optional) |
| **staff** | Owner/Admin, Inventory Manager, Order Manager, Support | **company email + password only** — no phone, no OTP login, no social | Staff session (short idle timeout) |

Realms never mix: a customer token is rejected on `/admin/**` with `401`, and vice versa. A staff member who also shops uses a separate customer account.

### 2.2 Tokens

- **Access token:** a signed JWT (HS256, claims `iss`, `typ=access`, `sub`, `sid`, `realm`, `iat`, `exp`, `jti`), valid **15 minutes**. Sent as `Authorization: Bearer <accessToken>` on every private call. It is also checked against the server-side session, so logout and revocation take effect at once. No role or permission is read from it; permissions are resolved per request.
- **Refresh token:** an opaque random value, stored **hashed** (SHA-256) in `sessions`, and **rotated on every use** (`POST /auth/refresh` returns a new access and refresh token). Re-using an old refresh token (outside a 10 s grace for double submits) closes the session: `REFRESH_TOKEN_REUSED`. The idle timeout slides on refresh.
- **Web / admin-web:** the refresh token also travels as an HttpOnly, SameSite=Strict cookie (`zp_refresh`, path `/api/v1/auth`); the access token lives in memory only. After a page reload the client calls `POST /auth/refresh` once to get a new access token.
- **Mobile:** the refresh token is returned in the body and kept in the OS secure store; send it in the `/auth/refresh` body.
- On `401 TOKEN_EXPIRED` the client refreshes once and repeats the request (single-flight).
- Login answers include `token`/`accessToken`, `refreshToken`, `tokenType: "Bearer"` and `expiresIn` (seconds).

### 2.3 Only our front ends

There is no per-request API key. Instead the API refuses browser calls whose `Origin` is not in `CORS_ORIGINS` (`403 FORBIDDEN_ORIGIN`), and cross-site browser writes that carry no Origin. Native apps send `X-Client: mobile` plus `X-App-Platform` / `X-App-Version`. This stops other websites from using the API on behalf of visitors; it cannot stop a script that forges headers, which is why every private call needs a valid access token and public endpoints are rate limited. Webhooks (signed by the provider), health and file links are exempt. CSRF tokens are no longer used because cookies do not authenticate API calls.

### 2.4 Guest cart

A guest receives an anonymous cart cookie `aeroparthub_cart` (signed, opaque ID). `POST /cart/merge` (called by the client right after sign-in) merges it into the customer cart without double counting and revalidates price/stock.

### 2.5 OTP and lockout defaults (configurable, initial values from the FRD)

OTP: 6 digits, 5‑minute expiry, single use, hashed at rest, resend after 30 s, 3 wrong attempts then 60 s cooldown, rate-limited per IP and per identifier. Staff login: 5 failed attempts → 15‑minute lock. Staff setup link: 72 h, single use. Password reset link: 1 h, single use.

---

## 3. Authorization

Every endpoint declares its **required permission(s)**. Resolution order: authenticated? → realm correct? → permission present in the effective set? → object-level ownership (customer routes) → field projection (Support sees minimized PII).

### 3.1 Roles and effective permissions

Owner/Admin is **standalone** and holds every permission intrinsically. Inventory Manager, Order Manager and Support may be combined; effective permissions are the **union**. There is no Admin+Inventory composite role.

| Permission | Owner/Admin | Inventory Mgr | Order Mgr | Support |
|---|:-:|:-:|:-:|:-:|
| `dashboard.read` | ✓ | | | |
| `sales_insights.read` | ✓ | | | |
| `gst_reports.read` | ✓ | | | |
| `catalog.read` | ✓ | ✓ | | |
| `catalog.write`, `catalog.publish`, `category.write`, `brand.write` | ✓ | | | |
| `storefront.draft.write`, `storefront.apply` | ✓ | ✓ *(current design; configurable)* | | |
| `inventory.read`, `inventory.stock.write`, `inventory.incoming.write`, `inventory.demand.read` | ✓ | ✓ | | |
| `orders.read`, `orders.manage`, `shipments.manage` | ✓ | | ✓ | |
| `replacements.review` | ✓ | | ✓ | |
| `customers.read` | ✓ | | | |
| `quotes.read`, `quotes.respond` | ✓ | ✓ | | |
| `marketing.write`, `cart_recovery.offer` | ✓ | | | |
| `tickets.read`, `tickets.resolve` | ✓ | | | ✓ |
| `staff.manage`, `staff_activity.read`, `policies.write` | ✓ | | | |
| `reviews.moderate` **(proposed — not in the key list)** | ✓ | | | |
| `knowledge_sync.manage` **(proposed — not in the key list)** | ✓ | | | |

Notes:
- The two proposed keys cover requirements §5.9 (moderation is Owner/Admin only) and §5.13 (knowledge sync lives under Catalogue). Alternatively fold them into `catalog.publish`; confirm.
- **Support** gets *no* `orders.*` permission. Order context (read-only, minimized PII) is embedded in the ticket detail response, never via `/admin/orders`.
- **Inventory Manager** cannot reach payments, staff, customer admin or any order mutation endpoint.
- Order Manager sees the customer contact needed to fulfil an order inside the order; the `/admin/customers` directory needs `customers.read`.

### 3.2 Customer scoping

Customer routes live under `/me/**` or take an owned ID. Accessing another customer's address, order, invoice, replacement or review returns `404 NOT_FOUND`, never `403`.

### 3.3 Audit

Every consequential admin mutation appends an immutable `staff_activity` event (actor, role at time, module, action, entity ref, before/after with PII/secrets redacted, outcome, request ID, IP/device). Failed mutations are recorded with `outcome: "failed"` and never appear as successes. Events cannot be edited or deleted via the API.

---

## 4. State machines

Order, payment, shipment, replacement, ticket and alert states are **separate**. Payment failure never becomes an order state; there is **no `on_hold`** order status and **no returns/refund** state anywhere.

### 4.1 Order (`status`)

```
placed → processing → packed → shipped → delivered
   └────────┴───────────┴──→ cancelled   (placed / processing / packed only, and only if policy + fulfilment state allow)
```

Anything else → `409 INVALID_TRANSITION` (an audited override requires an explicit policy and is out of scope for the first release). Every transition writes an `order_event` (actor or system, from, to, note, time). Carrier events can advance `shipped`/`delivered` but can never move an order backwards.

### 4.2 Payment (`payment.status`)

`created → pending → authorized? → paid` · `pending → failed → (retry) pending` · `pending/failed → expired` (after the retry window — initial 30 min — the order is cancelled and reservations released exactly once).
`paid` is set **only** from a verified Razorpay webhook or server-side provider verification, never from a browser redirect.

### 4.3 Shipment (`shipment.status`)

`created → pickup_scheduled → picked_up → in_transit → out_for_delivery → delivered`, with side states `delivery_attempted`, `exception`, `rto` (return-to-origin of an undelivered parcel — not a customer return). Out-of-order/duplicate carrier events are stored but ignored for state regression.

### 4.4 Replacement request (`status`)

`requested → information_needed ⇄ requested` · `requested → approved → fulfilled` · `requested → rejected` · `approved → stock_waiting → fulfilled`.
`approved` creates exactly one linked replacement order (idempotent). `stock_waiting` is a replacement-request state, **not** an order hold.

### 4.5 Others

| Resource | States |
|---|---|
| Product publication | `draft → on_sale ⇄ stopped` (stopping unpublishes; history and stock ledger untouched). Out/low stock are **derived** from inventory, not states. |
| Support ticket | `new → resolved` (resolution needs an internal note; records resolving staff + time). |
| Stock alert | `action_needed → incoming_order_created → fulfilled`; a later threshold breach opens a **new** alert. |
| Bulk quote | `new → quoted` (+ `closed`). |
| Review | `pending → published | hidden`; only `published` counts toward rating. |
| Coupon / Deal | `active | inactive | expired` (deal activation/expiry by server time). |
| Cart recovery | cart: `active → abandoned → offered → recovered | expired`; offer: `queued → sent | failed → retry` + delivery/open/click/conversion events. |
| Storefront draft | `draft` (editable) → `applied` (immutable version); applying needs a one-time email OTP bound to that exact draft version. |
| Knowledge sync job | `queued → running → completed | failed` (failed leaves the previous index intact). |
| Staff | `invited → active ⇄ deactivated`. |

---

## 5. Cross-cutting rules the API enforces

1. **Never trust client money.** Prices, GST, discounts, shipping, totals and stock come from the server; client-sent totals are ignored (a tampered request still succeeds with the *server's* numbers, and the response shows them).
2. **Checkout order of operations** (single DB transaction, keyed by `Idempotency-Key`): reprice → revalidate stock → reserve → persist order + line/address/tax snapshots → *then* create the payment session.
3. **Stock changes only through ledger entries**; `available = onHand − reserved`; low = `0 < available ≤ threshold`, out = `available ≤ 0`.
4. **Snapshots are immutable**: order lines, addresses, GSTIN, HSN, tax split and invoice rows never change when catalogue data changes.
5. **Permissions on every call**, enforced server-side; hiding navigation is not authorization.
6. **Rate limits** (per IP and identity) on auth, OTP, assistant, quote, upload and payment routes.
7. **PII minimization:** responses include only fields the caller's role needs; logs and audit diffs redact secrets and unnecessary PII.
8. **Exports** are authorized, audited, time-limited signed downloads.
