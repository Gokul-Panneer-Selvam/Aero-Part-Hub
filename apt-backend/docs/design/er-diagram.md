# AeroPartHub — Entity-Relationship Design

Logical data model for the AeroPartHub backend (PostgreSQL). Derived from `apt-backend-requirements.md`, the API docs in [`../api`](../api/README.md) and the front end. Diagrams are Mermaid (render on GitHub, VS Code, and most Markdown viewers). The model is split by domain so each diagram stays readable; **"Cross-domain links"** at the end shows how they connect.

## 1. Conventions

| Topic | Rule |
|---|---|
| Primary keys | `id` = prefixed ULID stored as `text` (`prd_…`, `ord_…`, `usr_…`). Human references (`order_number` `ZP-…`, `RR-…`, `BQ-…`, `TKT-…`) are separate `UNIQUE` columns generated from sequences |
| Money | `bigint` **paise**, columns suffixed `_paise`. Percentages are `numeric(5,2)` suffixed `_percent` |
| Time | `timestamptz` in UTC (`created_at`, `updated_at`). Business dates (`date`) are Asia/Kolkata calendar dates |
| Enums | Postgres enums / `CHECK` constraints, snake_case values (same as the API) |
| Concurrency | Mutable aggregates carry `version int` (optimistic lock → `ETag`/`If-Match`) |
| Deletes | Customers: soft delete (`deleted_at`) with PII scrub job. Staff, orders, invoices, ledger, audit: **never deleted**. Catalogue: deactivate (`stopped`/`enabled=false`) once referenced |
| Snapshots | Orders and invoices copy what they need (names, prices, tax, addresses, specs). They never join back to live catalogue/address rows for historic values |
| Immutability | `stock_ledger`, `audit_events`, `invoices`, `invoice_lines`, `order_events`, `shipment_events` are append-only (no UPDATE/DELETE grants, enforced by triggers) |
| PII | Encrypted-at-rest columns for tokens/secrets; `email`/`phone` indexed on lower-cased/E.164 forms. No card data is ever stored (Razorpay holds it) |

Legend for the diagrams: `PK` primary key, `FK` foreign key, `UK` unique. Only the important columns are shown; the **column notes** after each diagram list the rest.

---

## 2. Overview (aggregates and links)

```mermaid
erDiagram
    CUSTOMERS ||--o{ ADDRESSES : has
    CUSTOMERS ||--o{ ORDERS : places
    CUSTOMERS ||--o| CARTS : owns
    CUSTOMERS ||--o{ REPLACEMENT_REQUESTS : raises
    CUSTOMERS ||--o{ REVIEWS : writes
    CUSTOMERS ||--o{ TICKETS : opens
    PRODUCTS }o--|| CATEGORIES : "belongs to"
    PRODUCTS }o--|| BRANDS : "made by"
    PRODUCTS ||--|| INVENTORY_LEVELS : "stock of"
    PRODUCTS ||--o{ ORDER_LINES : "sold as"
    PRODUCTS ||--o{ CART_ITEMS : "in"
    ORDERS ||--|{ ORDER_LINES : contains
    ORDERS ||--o{ PAYMENTS : "paid by"
    ORDERS ||--o{ SHIPMENTS : "shipped in"
    ORDERS ||--o| INVOICES : "billed by"
    ORDER_LINES ||--o{ REPLACEMENT_REQUESTS : "replaced via"
    ORDER_LINES ||--o| REVIEWS : "reviewed in"
    STAFF_MEMBERS ||--o{ AUDIT_EVENTS : performs
    COUPONS ||--o{ COUPON_REDEMPTIONS : "redeemed as"
    ORDERS ||--o| COUPON_REDEMPTIONS : "uses"
```

---

## 3. Identity, sessions and staff

```mermaid
erDiagram
    CUSTOMERS {
        text id PK
        text full_name
        text email UK "lower-cased"
        timestamptz email_verified_at
        text phone UK "E.164"
        timestamptz phone_verified_at
        text alternate_phone
        text password_hash "argon2id"
        text account_type "b2c or b2b"
        text gstin
        text notification_channel "whatsapp or email"
        text avatar_media_id FK
        text status "active, deleted_requested"
        timestamptz deleted_at
        timestamptz created_at
    }
    ADDRESSES {
        text id PK
        text customer_id FK
        text recipient
        text phone
        text line1
        text line2
        text city
        text state
        text state_code
        text postal_code
        text type "home, office, warehouse, other"
        boolean is_default
        timestamptz deleted_at
    }
    STAFF_MEMBERS {
        text id PK
        text full_name
        text email UK
        text password_hash
        text state "invited, active, deactivated"
        int failed_attempts
        timestamptz locked_until
        text invited_by FK
        timestamptz password_set_at
        timestamptz last_active_at
        int version
    }
    STAFF_ROLES {
        text staff_id PK, FK
        text role PK "owner_admin, inventory_manager, order_manager, support"
    }
    SESSIONS {
        text id PK
        text realm "customer or staff"
        text subject_id "customer or staff id"
        text token_hash UK "SHA-256 of opaque token"
        text csrf_hash
        text client "web or mobile"
        text ip
        text user_agent
        timestamptz expires_at
        timestamptz revoked_at
        timestamptz last_seen_at
    }
    OTP_CHALLENGES {
        text id PK
        text purpose "register, login, email_change, phone_change, storefront_apply"
        text subject_type
        text subject_id
        text channel "email, sms, whatsapp"
        text recipient
        text code_hash
        int attempts
        timestamptz expires_at
        timestamptz resend_available_at
        timestamptz cooldown_until
        timestamptz consumed_at
    }
    AUTH_TOKENS {
        text id PK
        text kind "password_reset or staff_setup"
        text subject_type
        text subject_id
        text token_hash UK
        timestamptz expires_at "1h reset, 72h setup"
        timestamptz used_at
    }
    WISHLIST_ITEMS {
        text customer_id PK, FK
        text product_id PK, FK
        timestamptz added_at
    }
    BACK_IN_STOCK_SUBSCRIPTIONS {
        text customer_id PK, FK
        text product_id PK, FK
        timestamptz created_at
        timestamptz notified_at
    }

    CUSTOMERS ||--o{ ADDRESSES : has
    CUSTOMERS ||--o{ WISHLIST_ITEMS : saves
    CUSTOMERS ||--o{ BACK_IN_STOCK_SUBSCRIPTIONS : subscribes
    STAFF_MEMBERS ||--|{ STAFF_ROLES : holds
    STAFF_MEMBERS ||--o{ STAFF_MEMBERS : invites
```

Notes
- `SESSIONS.subject_id` and `OTP_CHALLENGES/AUTH_TOKENS.subject_id` are polymorphic (customer or staff), so they carry no FK; integrity is enforced by the service layer and a nightly orphan check. Only the **hash** of a token or code is stored.
- Constraint: `owner_admin` is standalone — `CHECK` via trigger that a staff member with `owner_admin` has exactly one role row.
- At least one active `owner_admin` must always exist (enforced in the deactivate/role-change transaction with `SELECT … FOR UPDATE`).
- Indexes: `customers(lower(email))`, `customers(phone)`, `sessions(subject_id, revoked_at)`, `addresses(customer_id) WHERE deleted_at IS NULL`; partial unique `addresses(customer_id) WHERE is_default`.

---

## 4. Catalogue

```mermaid
erDiagram
    CATEGORIES {
        text id PK
        text parent_id FK
        text name
        text slug UK
        text image_media_id FK
        int sort_order
        boolean enabled
        int version
    }
    CATEGORY_SPEC_FIELDS {
        text id PK
        text category_id FK
        text key
        text label
        text type "numeric, enum, text"
        text unit
        boolean required
        boolean filterable
        int sort_order
    }
    BRANDS {
        text id PK
        text name UK "case-insensitive"
        boolean enabled
        int version
    }
    PRODUCTS {
        text id PK
        text sku UK
        text slug UK
        text name
        text brand_id FK
        text category_id FK
        text model_number
        text mpn
        text description
        text use_case
        bigint selling_paise
        bigint mrp_paise
        bigint cost_paise
        numeric gst_rate_percent
        text hsn
        text publication "draft, on_sale, stopped"
        boolean best_seller
        boolean pre_order
        date pre_order_expected_on
        int replacement_window_days
        text compliance_notes
        tsvector search_vector
        int version
        timestamptz created_at
        timestamptz updated_at
    }
    PRODUCT_SPECS {
        text product_id PK, FK
        text spec_key PK
        text value_text
        numeric value_numeric "for range filters"
    }
    PRODUCT_IMAGES {
        text product_id PK, FK
        text media_id PK, FK
        text alt
        boolean is_primary
        int sort_order
    }
    PRODUCT_BULK_TIERS {
        text id PK
        text product_id FK
        int min_quantity
        text discount_type "percentage or amount"
        numeric value
    }
    PRODUCT_RELATED {
        text product_id PK, FK
        text related_product_id PK, FK
    }
    PRODUCT_SLUG_HISTORY {
        text slug PK
        text product_id FK
        timestamptz retired_at
    }
    MEDIA_ASSETS {
        text id PK
        text purpose "product_image, hero_image, review_image, replacement_evidence, avatar, quote_attachment"
        text owner_type
        text owner_id
        text storage_key
        text content_type
        int size_bytes
        int width
        int height
        text sha256
        text status "pending, ready, rejected, purged"
        timestamptz created_at
    }

    CATEGORIES ||--o{ CATEGORIES : "parent of"
    CATEGORIES ||--o{ CATEGORY_SPEC_FIELDS : defines
    CATEGORIES ||--o{ PRODUCTS : classifies
    BRANDS ||--o{ PRODUCTS : makes
    PRODUCTS ||--o{ PRODUCT_SPECS : "described by"
    PRODUCTS ||--o{ PRODUCT_IMAGES : shows
    MEDIA_ASSETS ||--o{ PRODUCT_IMAGES : "used as"
    PRODUCTS ||--o{ PRODUCT_BULK_TIERS : "tiered by"
    PRODUCTS ||--o{ PRODUCT_RELATED : "related to"
    PRODUCTS ||--o{ PRODUCT_SLUG_HISTORY : "renamed from"
```

Notes
- `products.publication` is the lifecycle (`draft → on_sale ⇄ stopped`). **There is no stock column on products** — stock lives in [Inventory](#5-inventory).
- `CHECK (selling_paise <= mrp_paise)`; `start sale` readiness (images, price, HSN, GST, required specs) is validated in the service, not by constraints.
- `PRODUCT_SPECS.spec_key` references `CATEGORY_SPEC_FIELDS.key` of the product's category; mismatches after a category change mark the product `needs_review` (column `needs_review boolean`).
- Search: GIN index on `search_vector` (name, brand, sku, model, category, spec text); btree on `(category_id, publication)`, `(brand_id)`, `(selling_paise)`; `product_specs(spec_key, value_numeric)` for ranges.
- Availability and badges are **derived** at read time (inventory + active deals); not stored.

---

## 5. Inventory

```mermaid
erDiagram
    INVENTORY_LEVELS {
        text product_id PK, FK
        int on_hand "cache of ledger sum"
        int reserved "open reservations"
        int threshold
        int version
        timestamptz updated_at
    }
    STOCK_LEDGER {
        text id PK
        text product_id FK
        text type "receipt, reservation, reservation_release, adjustment, replacement_dispatch, correction"
        int delta
        int balance_after
        text reason "stock_count_correction, damaged, lost, found, returned_to_supplier, other"
        text note
        text ref_type "incoming_purchase, order, replacement_request"
        text ref_id
        text actor_type "staff or system"
        text actor_id
        text request_id
        timestamptz at
    }
    STOCK_RESERVATIONS {
        text id PK
        text product_id FK
        text order_id FK
        text replacement_request_id FK
        int quantity
        text state "held, committed, released"
        timestamptz expires_at
        timestamptz created_at
    }
    INCOMING_PURCHASES {
        text id PK
        text reference UK
        text product_id FK
        int quantity_ordered
        int quantity_received
        date expected_arrival_on
        text status "ordered, received, cancelled"
        text supplier
        text alert_id FK
        text received_by FK
        timestamptz received_at
        int version
    }
    STOCK_ALERTS {
        text id PK
        text product_id FK
        text state "action_needed, ordered, fulfilled"
        int threshold_snapshot
        int available_snapshot
        text incoming_purchase_id FK
        timestamptz opened_at
        timestamptz fulfilled_at
    }

    PRODUCTS ||--|| INVENTORY_LEVELS : "has level"
    PRODUCTS ||--o{ STOCK_LEDGER : "recorded in"
    PRODUCTS ||--o{ STOCK_RESERVATIONS : "held by"
    PRODUCTS ||--o{ INCOMING_PURCHASES : "restocked by"
    PRODUCTS ||--o{ STOCK_ALERTS : "triggers"
    STOCK_ALERTS ||--o| INCOMING_PURCHASES : "resolved by"
```

Notes
- Invariant: `inventory_levels.on_hand = SUM(stock_ledger.delta)` for the product; reconciled hourly. All mutations take `SELECT … FOR UPDATE` on the level row and insert a ledger row in the same transaction.
- `available = on_hand − reserved`; reservation rows make order placement atomic and let a sweeper release expired holds.
- `CHECK (on_hand >= 0 AND reserved >= 0 AND reserved <= on_hand)`.
- Only one open alert per product: partial unique index `stock_alerts(product_id) WHERE state <> 'fulfilled'`.
- `stock_ledger(product_id, at DESC)` index; partition by month once volume warrants.

---

## 6. Cart, checkout and orders

```mermaid
erDiagram
    CARTS {
        text id PK
        text customer_id FK "null for guest"
        text guest_token_hash UK
        text coupon_id FK
        text offer_id FK
        timestamptz last_activity_at
        timestamptz merged_into_cart_at
        int version
    }
    CART_ITEMS {
        text id PK
        text cart_id FK
        text product_id FK
        int quantity
        timestamptz added_at
    }
    ORDERS {
        text id PK
        text order_number UK "ZP-######"
        text customer_id FK
        text status "placed, processing, packed, shipped, delivered, cancelled"
        text payment_status "pending, paid, failed, expired"
        text supply_type "intra_state or inter_state"
        jsonb shipping_address "snapshot"
        jsonb billing_address "snapshot"
        text gstin
        boolean is_b2b
        bigint subtotal_paise
        bigint discount_paise
        bigint shipping_paise
        bigint tax_paise
        bigint total_paise
        text coupon_id FK
        text coupon_code_snapshot
        text offer_id FK
        text channel "web or mobile"
        text cancel_reason
        text idempotency_key
        timestamptz placed_at
        timestamptz delivered_at
        int version
    }
    ORDER_LINES {
        text id PK
        text order_id FK
        text product_id FK
        text sku
        text name "snapshot"
        jsonb spec_snapshot
        text image_url
        text hsn
        numeric gst_rate_percent
        int quantity
        bigint unit_paise
        bigint discount_paise
        bigint taxable_paise
        bigint cgst_paise
        bigint sgst_paise
        bigint igst_paise
        bigint line_paise
        int replacement_window_days
    }
    ORDER_EVENTS {
        text id PK
        text order_id FK
        text from_status
        text to_status
        text actor_type "customer, staff, system"
        text actor_id
        text note
        timestamptz at
    }

    CUSTOMERS ||--o| CARTS : owns
    CARTS ||--o{ CART_ITEMS : holds
    PRODUCTS ||--o{ CART_ITEMS : "added as"
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_LINES : contains
    PRODUCTS ||--o{ ORDER_LINES : "snapshotted from"
    ORDERS ||--o{ ORDER_EVENTS : "history"
```

Notes
- Money columns on `orders`/`order_lines` are **server calculated** at checkout and frozen. `total_paise = subtotal − discount + shipping + (tax if exclusive)`; tax-inclusive policy is a config flag (open decision), the stored split is the same either way.
- `UNIQUE (customer_id, idempotency_key)` provides idempotent `POST /orders`.
- Order status moves only via the state machine (see class diagram); `ORDER_EVENTS` records every move. No "on hold" status exists.
- Cart: one active cart per customer (`UNIQUE (customer_id) WHERE merged_into_cart_at IS NULL`); guests use `guest_token_hash`.
- Indexes: `orders(customer_id, placed_at DESC)`, `orders(status, placed_at)`, `orders(is_b2b)`, `order_lines(product_id)` (sales analytics), `order_lines(order_id)`.

---

## 7. Payments, shipping and invoicing

```mermaid
erDiagram
    PAYMENTS {
        text id PK
        text order_id FK
        text provider "razorpay"
        text provider_order_id UK
        text provider_payment_id
        bigint amount_paise
        text currency "INR"
        text status "created, pending, paid, failed, expired"
        text method
        text failure_code
        int attempt
        timestamptz retry_until
        timestamptz paid_at
        timestamptz created_at
    }
    REFUNDS {
        text id PK
        text payment_id FK
        text provider_refund_id UK
        bigint amount_paise
        text reason
        text status "created, processed, failed"
        text created_by FK
        timestamptz created_at
        timestamptz processed_at
    }
    SHIPMENTS {
        text id PK
        text order_id FK
        text replacement_request_id FK "set for replacement shipments"
        text carrier "dtdc"
        text awb UK
        text tracking_url
        text status "created, picked_up, in_transit, out_for_delivery, delivered, exception, rto"
        text label_storage_key
        date estimated_delivery_on
        text created_by FK
        timestamptz created_at
    }
    SHIPMENT_PACKAGES {
        text id PK
        text shipment_id FK
        int weight_grams
    }
    SHIPMENT_PACKAGE_LINES {
        text package_id PK, FK
        text order_line_id PK, FK
        int quantity
    }
    SHIPMENT_EVENTS {
        text id PK
        text shipment_id FK
        text status
        text location
        timestamptz carrier_at
        text dedupe_key UK "awb+status+carrier_at"
        timestamptz received_at
    }
    INVOICES {
        text id PK
        text number UK "ZP/2026-27/000412"
        text order_id FK
        text supply_type
        jsonb seller_snapshot
        jsonb buyer_snapshot
        text place_of_supply_state_code
        bigint taxable_paise
        bigint cgst_paise
        bigint sgst_paise
        bigint igst_paise
        bigint grand_total_paise
        text document_storage_key
        timestamptz issued_at
    }
    INVOICE_LINES {
        text id PK
        text invoice_id FK
        text order_line_id FK
        text description
        text hsn
        int quantity
        bigint taxable_paise
        numeric gst_rate_percent
        bigint cgst_paise
        bigint sgst_paise
        bigint igst_paise
        bigint total_paise
    }
    INVOICE_SEQUENCES {
        text financial_year PK "2026-27"
        bigint last_number
    }

    ORDERS ||--o{ PAYMENTS : "paid by"
    PAYMENTS ||--o{ REFUNDS : "refunded by"
    ORDERS ||--o{ SHIPMENTS : "fulfilled by"
    SHIPMENTS ||--|{ SHIPMENT_PACKAGES : "packed in"
    SHIPMENT_PACKAGES ||--|{ SHIPMENT_PACKAGE_LINES : carries
    ORDER_LINES ||--o{ SHIPMENT_PACKAGE_LINES : "shipped as"
    SHIPMENTS ||--o{ SHIPMENT_EVENTS : tracks
    ORDERS ||--o| INVOICES : "billed by"
    INVOICES ||--|{ INVOICE_LINES : itemises
    ORDER_LINES ||--|| INVOICE_LINES : "snapshot of"
```

Notes
- At most one `paid` payment per order: partial unique index `payments(order_id) WHERE status = 'paid'`. `amount_paise` must equal `orders.total_paise`; a mismatch at webhook time raises `payment.amount_mismatch`.
- `INVOICES` and `INVOICE_LINES` are **built once** from the order snapshot and never updated; the GST report reads only these tables. Numbers come from `INVOICE_SEQUENCES` (row-locked increment, gap-free per financial year).
- `SHIPMENT_EVENTS.dedupe_key` makes DTDC webhook + poller idempotent.
- `SHIPMENTS.replacement_request_id` lets replacement dispatches reuse shipping with no payment and no invoice.

---

## 8. After-sales and reviews

```mermaid
erDiagram
    REPLACEMENT_REQUESTS {
        text id PK
        text reference UK "RR-######"
        text customer_id FK
        text order_id FK
        text order_line_id FK
        text reason "damaged_on_arrival, product_fault, wrong_item, other_eligible"
        text description
        text status "requested, information_needed, approved, rejected, stock_waiting, fulfilled"
        text customer_message
        text internal_note
        text reviewed_by FK
        text replacement_shipment_id FK
        timestamptz submitted_at
        timestamptz decided_at
        int version
    }
    REPLACEMENT_EVENTS {
        text id PK
        text request_id FK
        text from_status
        text to_status
        text actor_type
        text actor_id
        text message
        timestamptz at
    }
    REPLACEMENT_MEDIA {
        text request_id PK, FK
        text media_id PK, FK
        text added_by "customer or staff"
    }
    REVIEWS {
        text id PK
        text customer_id FK
        text product_id FK
        text order_line_id FK, UK "one review per line"
        int rating
        text title
        text body
        text status "pending, published, rejected"
        text reject_reason
        text moderated_by FK
        timestamptz created_at
        timestamptz published_at
    }
    REVIEW_MEDIA {
        text review_id PK, FK
        text media_id PK, FK
    }

    ORDER_LINES ||--o{ REPLACEMENT_REQUESTS : "raised on"
    CUSTOMERS ||--o{ REPLACEMENT_REQUESTS : raises
    REPLACEMENT_REQUESTS ||--o{ REPLACEMENT_EVENTS : history
    REPLACEMENT_REQUESTS ||--o{ REPLACEMENT_MEDIA : evidence
    MEDIA_ASSETS ||--o{ REPLACEMENT_MEDIA : "stored as"
    ORDER_LINES ||--o| REVIEWS : "reviewed by"
    PRODUCTS ||--o{ REVIEWS : "rated in"
    REVIEWS ||--o{ REVIEW_MEDIA : "has photos"
    MEDIA_ASSETS ||--o{ REVIEW_MEDIA : "stored as"
    REPLACEMENT_REQUESTS ||--o| SHIPMENTS : "dispatched by"
```

Notes
- Eligibility (delivered, inside `order_lines.replacement_window_days`) is checked in the service; partial unique index `replacement_requests(order_line_id) WHERE status NOT IN ('rejected','fulfilled')` → one open request per line.
- No refund tables link to replacements — replacement-only policy.
- `reviews` insert requires the order line to be delivered and owned by the customer (service + FK on `order_line_id`).

---

## 9. Marketing and storefront content

```mermaid
erDiagram
    DEALS {
        text id PK
        text name
        text placement "todays_deal, week_deal, other"
        text product_id FK
        text discount_type "percentage or amount"
        numeric value
        timestamptz starts_at
        timestamptz ends_at
        boolean active
        text created_by FK
        int version
    }
    COUPONS {
        text id PK
        text code UK "upper-case"
        text discount_type
        numeric value
        bigint min_order_paise
        int usage_limit
        int per_customer_limit
        int used_count
        date expires_on
        boolean active
        int version
    }
    COUPON_ELIGIBILITY {
        text coupon_id PK, FK
        text target_type PK "category or product"
        text target_id PK
    }
    COUPON_REDEMPTIONS {
        text id PK
        text coupon_id FK
        text customer_id FK
        text order_id FK, UK
        bigint discount_paise
        timestamptz redeemed_at
    }
    ABANDONED_CARTS {
        text id PK
        text cart_id FK, UK
        text customer_id FK
        text state "abandoned, offered, recovered, expired"
        bigint value_paise
        timestamptz first_abandoned_at
        text recovered_order_id FK
    }
    CART_OFFERS {
        text id PK
        text abandoned_cart_id FK
        text discount_type
        numeric value
        bigint discount_paise
        bigint discounted_total_paise
        text state "queued, sent, failed, expired, redeemed"
        text notification_id FK
        text created_by FK
        timestamptz expires_at
    }
    BROADCASTS {
        text id PK
        text channels "csv email, whatsapp"
        jsonb audience
        int audience_size
        text subject
        text message
        text state "draft, scheduled, sending, sent, failed, cancelled"
        timestamptz scheduled_for
        timestamptz sent_at
        text created_by FK
    }
    BROADCAST_RECIPIENTS {
        text broadcast_id PK, FK
        text customer_id PK, FK
        text channel PK
        text notification_id FK
    }
    STOREFRONT_VERSIONS {
        text id PK
        text type "hero or home_categories"
        int version
        text state "draft, active, archived"
        jsonb content
        text edited_by FK
        text applied_by FK
        timestamptz applied_at
        timestamptz updated_at
    }
    POLICIES {
        text key PK "shipping, warranty, replacements, privacy, terms"
        int published_version
    }
    POLICY_VERSIONS {
        text policy_key PK, FK
        int version PK
        text title
        text summary
        jsonb points
        text state "draft or published"
        text edited_by FK
        timestamptz published_at
    }
    SITE_SETTINGS {
        text key PK
        jsonb value
        timestamptz updated_at
    }

    PRODUCTS ||--o{ DEALS : "discounted by"
    COUPONS ||--o{ COUPON_ELIGIBILITY : "limited to"
    COUPONS ||--o{ COUPON_REDEMPTIONS : "redeemed as"
    CUSTOMERS ||--o{ COUPON_REDEMPTIONS : uses
    ORDERS ||--o| COUPON_REDEMPTIONS : "applies"
    CARTS ||--o| ABANDONED_CARTS : "flagged as"
    ABANDONED_CARTS ||--o{ CART_OFFERS : "offered"
    BROADCASTS ||--o{ BROADCAST_RECIPIENTS : "sent to"
    CUSTOMERS ||--o{ BROADCAST_RECIPIENTS : receives
    POLICIES ||--|{ POLICY_VERSIONS : versions
```

Notes
- At most one **active** `todays_deal` at a time: exclusion constraint on `(placement)` over `tstzrange(starts_at, ends_at)` where `active AND placement='todays_deal'`.
- `coupons.used_count` is a cache; truth is `COUPON_REDEMPTIONS`. `UNIQUE (coupon_id, order_id)`; the per-customer limit is checked inside the order transaction.
- `STOREFRONT_VERSIONS`: exactly one `active` per type (partial unique index) and at most one `draft`; the storefront reads only the `active` row. Applying needs a verified OTP (`OTP_CHALLENGES.purpose = 'storefront_apply'`).
- Marketing sends exclude customers with opted-out consent and addresses suppressed by hard bounces (`notifications.suppressed`).

---

## 10. Support, assistant, quotes and knowledge sync

```mermaid
erDiagram
    TICKETS {
        text id PK
        text reference UK "TKT-####"
        text customer_id FK
        text order_id FK
        text conversation_id FK
        text category
        text issue
        text status "new or resolved"
        text assigned_to FK
        text resolution_note
        text resolved_by FK
        timestamptz resolved_at
        timestamptz created_at
        int version
    }
    TICKET_NOTES {
        text id PK
        text ticket_id FK
        text staff_id FK
        text text
        timestamptz at
    }
    ASSISTANT_CONVERSATIONS {
        text id PK
        text customer_id FK "null for guest"
        text session_ref
        text snapshot_version FK
        timestamptz created_at
    }
    ASSISTANT_MESSAGES {
        text id PK
        text conversation_id FK
        text role "user or assistant"
        text text
        jsonb product_ids
        timestamptz at
    }
    QUOTE_REQUESTS {
        text id PK
        text reference UK "BQ-####"
        text customer_id FK "optional link by email"
        text company
        text contact_name
        text phone
        text email
        text gstin
        text product_id FK
        boolean custom_build
        int quantity
        text timeline
        text delivery_location
        text notes
        text status "new, quoted, closed"
        timestamptz created_at
    }
    QUOTE_RESPONSES {
        text quote_id PK, FK
        bigint unit_price_paise
        int quantity
        date valid_until
        text terms
        text responded_by FK
        timestamptz responded_at
    }
    KNOWLEDGE_SYNC_JOBS {
        text id PK
        text status "queued, running, succeeded, failed, partial"
        int catalogue_version
        int indexed_count
        int failed_count
        int total_count
        text error
        text requested_by FK
        timestamptz started_at
        timestamptz finished_at
    }
    KNOWLEDGE_SNAPSHOTS {
        text id PK
        int catalogue_version UK
        text job_id FK
        timestamptz activated_at
    }

    CUSTOMERS ||--o{ TICKETS : opens
    ORDERS ||--o{ TICKETS : "about"
    TICKETS ||--o{ TICKET_NOTES : "annotated by"
    STAFF_MEMBERS ||--o{ TICKET_NOTES : writes
    ASSISTANT_CONVERSATIONS ||--o{ ASSISTANT_MESSAGES : contains
    ASSISTANT_CONVERSATIONS ||--o| TICKETS : "escalated to"
    KNOWLEDGE_SNAPSHOTS ||--o{ ASSISTANT_CONVERSATIONS : "grounded on"
    KNOWLEDGE_SYNC_JOBS ||--o| KNOWLEDGE_SNAPSHOTS : produces
    PRODUCTS ||--o{ QUOTE_REQUESTS : "quoted for"
    QUOTE_REQUESTS ||--o| QUOTE_RESPONSES : "answered by"
```

Notes
- A ticket's **transcript is read-only** and read through `ASSISTANT_MESSAGES` via `conversation_id`; support staff have no direct grant on orders — order context is served by a minimized query/view `v_ticket_order_context` (order number, status, payment status, lines, total).
- `tickets.resolution_note NOT NULL` when `status = 'resolved'` (`CHECK`).
- Only one running sync job: partial unique index on `knowledge_sync_jobs((true)) WHERE status IN ('queued','running')`.

---

## 11. Platform: audit, events, webhooks, notifications, idempotency

```mermaid
erDiagram
    AUDIT_EVENTS {
        text id PK
        timestamptz at
        text actor_id FK
        text actor_roles "snapshot csv"
        text module
        text action
        text entity_type
        text entity_id
        text entity_ref
        text outcome "success or failed"
        jsonb before
        jsonb after
        text request_id
        text ip
        text device
    }
    OUTBOX_EVENTS {
        text id PK
        text type
        int version
        text aggregate_type
        text aggregate_id
        jsonb payload
        text actor_type
        text actor_id
        text request_id
        timestamptz occurred_at
        timestamptz published_at
        int attempts
        text status "pending, published, dead"
    }
    WEBHOOK_INBOX {
        text id PK
        text provider "razorpay, dtdc, notification"
        text event_id
        jsonb payload
        text status "received, processed, failed, dead"
        int attempts
        text last_error
        timestamptz received_at
        timestamptz processed_at
    }
    NOTIFICATIONS {
        text id PK
        text template
        text channel "email, whatsapp, sms"
        text recipient
        text customer_id FK
        text staff_id FK
        jsonb params
        text provider
        text provider_message_id
        text status "queued, sent, delivered, opened, clicked, bounced, failed"
        text error
        boolean suppressed
        timestamptz sent_at
        timestamptz delivered_at
    }
    IDEMPOTENCY_KEYS {
        text key PK
        text scope PK "user or staff id plus route"
        text request_hash
        int response_status
        jsonb response_body
        timestamptz created_at
        timestamptz expires_at
    }
    JOB_RUNS {
        text id PK
        text job
        text status "running, succeeded, failed"
        timestamptz started_at
        timestamptz finished_at
        text error
    }

    STAFF_MEMBERS ||--o{ AUDIT_EVENTS : performs
    CUSTOMERS ||--o{ NOTIFICATIONS : receives
    STAFF_MEMBERS ||--o{ NOTIFICATIONS : receives
```

Notes
- `UNIQUE (provider, event_id)` on `webhook_inbox`; `UNIQUE (dedupe_key)` on shipment events — both give idempotent inbound handling.
- `OUTBOX_EVENTS` rows are inserted in the **same transaction** as the business change; a publisher marks them `published`. Consumers dedupe on `id`.
- `IDEMPOTENCY_KEYS` expire after 24 h; same key + different `request_hash` → `409 idempotency_conflict`.
- `AUDIT_EVENTS`: append-only; indexes `(at DESC)`, `(actor_id, at DESC)`, `(entity_type, entity_id)`, `(module, action)`. Sensitive fields are never written to `before/after`.
- Hot append tables (`stock_ledger`, `audit_events`, `outbox_events`, `shipment_events`) are candidates for monthly partitioning.

---

## 12. Cross-domain links (foreign keys between diagrams)

| From | To | Meaning |
|---|---|---|
| `customers.avatar_media_id`, all `*_media` | `media_assets` | Uploads referenced by id only |
| `products.brand_id / category_id` | `brands`, `categories` | Catalogue classification |
| `inventory_levels`, `stock_*`, `incoming_purchases` | `products` | Stock per product |
| `cart_items`, `order_lines`, `deals`, `reviews`, `quote_requests` | `products` | Live FK for navigation; **historic values come from snapshots** |
| `orders.customer_id` | `customers` | Ownership; every `/me/**` query filters by it |
| `payments`, `shipments`, `invoices` | `orders` | Fulfilment and billing |
| `shipments.replacement_request_id` | `replacement_requests` | Replacement dispatch reuse |
| `orders.coupon_id / offer_id` | `coupons`, `cart_offers` | Discount provenance |
| `tickets.order_id / conversation_id` | `orders`, `assistant_conversations` | Support context |
| every staff action | `audit_events.actor_id` → `staff_members` | Accountability |

## 13. Requirement → constraint cross-check

| Requirement | Enforced by |
|---|---|
| Stock only via adjustments/receipts | No stock column on `products`; ledger + `inventory_levels` updated in one tx; `CHECK` non-negative |
| Reserved stock at order placement | `stock_reservations` + `inventory_levels.reserved` in the `POST /orders` tx |
| Payment truth from webhook | `payments.status` written only by the webhook processor / server verify; amount equality check |
| Immutable invoices/GST | `invoices`, `invoice_lines` append-only; GST report reads only these |
| One active Today's deal | Exclusion constraint on `deals` |
| Hero/home content applied only after OTP | `storefront_versions` active/draft + `otp_challenges.purpose` verified in apply tx |
| Replacement-only | No refund-for-return table; `shipments.replacement_request_id`; one open request per line |
| Staff cannot be deleted | No delete grant; `state = deactivated`; last-owner guard |
| Audit completeness | `audit_events` written in the same tx as every admin mutation (middleware + repository decorator) |
| Idempotent writes | `idempotency_keys`, `orders(customer_id, idempotency_key)`, webhook dedupe keys |
| Optimistic edits | `version` columns surfaced as `ETag`/`If-Match` |

## 14. Open modelling decisions

1. **Tax-inclusive vs exclusive prices** — schema supports both (stored split is identical); a `site_settings` flag selects display/total behaviour.
2. **Multi-warehouse** — currently single location (`inventory_levels` PK = product). Adding `location_id` to the PK and ledger is the migration path.
3. **Credit notes / partial returns** — not modelled (out of v1); `invoices` is intentionally immutable so a future `credit_notes` table can reference it.
4. **Quote → order** — not linked in v1; `quote_requests` could later reference `orders.id`.
5. **Polymorphic subjects** (`sessions`, `otp_challenges`, `auth_tokens`) trade FK safety for simplicity; alternative is separate `customer_sessions` / `staff_sessions` tables.
