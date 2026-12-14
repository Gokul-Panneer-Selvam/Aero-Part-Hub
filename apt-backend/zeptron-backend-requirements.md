# AeroPartHub E-commerce Platform
## Backend Application Logic and Development Requirements

**Document purpose:** Backend implementation specification derived from the AeroPartHub customer/admin prototype, the supplied Functional Requirements Document (FRD v1.0 draft), and subsequent scope decisions.  
**Audience:** Backend engineers, frontend engineers, QA, product owner, and implementation partners.  
**Status:** Requirements baseline for planning and implementation. This is not a legal, tax, or payment-provider certification.

---

## 1. Purpose and system boundary

Build one secure backend for the AeroPartHub storefront and admin console. The backend is the source of truth for catalogue, stock, orders, customer accounts, payments, GST records, promotions, customer support, staff permissions, and activity history. Web and mobile clients must use the same business rules and records.

The current Replit application is a **browser-local demo prototype**. Its sample data, simulated login, local-storage activity, and preview-only actions are not production persistence or security. This specification describes the production backend that would be needed to replace those simulations. It does not authorize adding a database or changing the current public demo.

### In scope

- Customer storefront data and account operations.
- Admin and staff workflows, including role-based access.
- Product catalogue, category specification templates, media, and storefront merchandising.
- Stock, incoming purchases, alerts, demand metrics, and reservation/release rules.
- Cart, checkout, payments, orders, invoices, shipment tracking, and replacement-only after-sales requests.
- GST reports and invoice data.
- Deals, coupons, abandoned carts, make-an-offer recovery, and broadcasts.
- Bulk quote requests and B2B customer/order classification.
- Product-guide conversations, catalogue knowledge synchronization, and support tickets.
- Staff audit history and role-aware access enforcement.
- Storefront hero/category drafts and approval before application.

### Explicitly out of scope or prohibited

- A returns/refunds workflow. AeroPartHub's after-sales flow is **replacement-only**.
- An order “On hold” status or hold action.
- A separate Support knowledge-base editor. Product knowledge is managed from Catalogue.
- Chatbot reply controls or a live-chat inbox in Support. Ticket transcripts are read-only.
- A production database, production authentication, or real external transactions in the shareable demo.
- Treating browser local storage, client-provided role values, or demo audit events as authoritative.

## 2. Scope decisions and conflicts resolved

The supplied FRD is a draft and contains several requirements that were later changed. Implementers must follow the current decisions below rather than copying those old draft items literally.

| Topic | Requirement for this backend |
|---|---|
| Orders | Supported order statuses: `Placed`, `Processing`, `Packed`, `Shipped`, `Delivered`, `Cancelled`. Payment state is separate. No `On hold` status. |
| After-sales | A customer may raise a replacement request for an eligible delivered order item. Admin/Order Manager reviews it; approval creates a linked replacement order. No returns queue, refund operation, or refund state. |
| Staff roles | Owner/Admin is a standalone role with full access; do not create an `Admin + Inventory` composite role. Other roles may be combined: Inventory Manager, Order Manager, Support. Effective permissions are the union of assigned roles. |
| Inventory access | Inventory Manager can manage stock and incoming stock, view alerts/demand, and access bulk quote requests. Storefront hero/category permissions follow the configured role policy; current design grants those editors to Owner/Admin and Inventory Manager. |
| Support | Tickets have New and Resolved views. Transcript is view-only. Resolution requires internal notes and records the resolving staff identity. |
| Product-guide knowledge | Knowledge source is the active customer-facing catalogue, including product names, descriptions, specifications, category templates, availability, and applicable product facts. Review New/Updated/Removed records before each sync. |
| Storefront editing | Hero cards and homepage categories have saved drafts separate from applied content. Applying either requires an email OTP confirmation. OTP is simulated only in the prototype; production must use a verified email delivery provider. |
| Prototype login | Production staff login is company email and password only. The demo's dummy-value login is not authentication and must not be carried into a production environment. Customer authentication follows the approved customer experience and must support the chosen email/mobile and OTP options. |
| GST reports | Produce reports from finalized invoice/tax snapshots, not current product prices or illustrative demo rows. |
| Reviews | The customer can review each purchased product from a delivered order's detail page. Enforce verified purchase eligibility server-side. |
| Marketing recovery | Abandoned and offered carts are separate operational states/tabs. The “Make an offer” action takes a discount type/value, shows the resulting cart value, and sends a customer notification after confirmation. |

## 3. Actors, roles, and authorization

### 3.1 Actors

- **Guest:** Browse public catalogue, search, use the product guide, and maintain a session cart. Checkout actions may require account creation/sign-in according to the final checkout policy.
- **Customer:** Manage profile/addresses, cart, wishlist, checkout, orders, tracking, replacement requests, product reviews, and support conversations.
- **Business Buyer:** A customer classification, not a separate login role. A valid GSTIN supplied for a purchase marks the account/order as B2B for the relevant transaction.
- **Owner/Admin:** Full administrative access.
- **Inventory Manager:** Stock levels, thresholds, incoming stock, inventory alerts/demand, selected storefront editors, and bulk quote requests. No access to payment credentials or unrelated customer/order administration.
- **Order Manager:** Order queue, order details, shipments, and replacement review/fulfillment.
- **Support:** Tickets, customer contact details needed for support, read-only order context, and read-only linked chatbot transcript. Cannot change orders, products, stock, prices, or payments.

### 3.2 Permission rules

1. Enforce permissions on every API operation, not only by hiding client navigation.
2. Resolve permissions from the authenticated server-side staff record. Never trust a role, user ID, or tenant claim supplied by the browser.
3. Owner/Admin has all permissions intrinsically; a second inventory role assignment is redundant and must not create a composite role.
4. Multiple non-admin roles combine by permission union.
5. A direct request without the relevant permission returns `403`; an unauthenticated request returns `401`.
6. Customer resources are scoped to the authenticated customer. A customer cannot read another customer's profile, cart, address, order, invoice, or replacement request by changing an ID.
7. Log staff mutations with actor, role-at-time, entity, entity ID/reference, timestamp, outcome, request correlation ID, and before/after values where appropriate.
8. Separate read and mutation permissions for sensitive records. Support receives minimized PII and read-only order access.

### 3.3 Suggested permission keys

`dashboard.read`, `sales_insights.read`, `gst_reports.read`, `catalog.read`, `catalog.write`, `catalog.publish`, `category.write`, `brand.write`, `storefront.draft.write`, `storefront.apply`, `inventory.read`, `inventory.stock.write`, `inventory.incoming.write`, `inventory.demand.read`, `orders.read`, `orders.manage`, `shipments.manage`, `replacements.review`, `customers.read`, `quotes.read`, `quotes.respond`, `marketing.write`, `cart_recovery.offer`, `tickets.read`, `tickets.resolve`, `staff.manage`, `staff_activity.read`, `policies.write`.

## 4. Core domain model

Use immutable IDs (UUID/ULID recommended), UTC timestamps, `Asia/Kolkata` for user-facing date/time formatting, INR stored as integer paise, and explicit foreign keys. Avoid using display names or SKUs as primary keys. Unique constraints and indexes are required for every natural key noted below.

### 4.1 Identity and customer data

- `users`: id, normalized email, normalized phone, full name, password hash where password login is enabled, account state, email/phone verification timestamps, last active, created/updated timestamps.
- `customer_profiles`: user ID, marketing preferences, GSTIN/business classification metadata.
- `staff_profiles`: user ID, company email, active/deactivated state, invited-by, invitation and password-setup timestamps.
- `staff_role_assignments`: staff ID, role key, assigned-by, assigned-at, revoked-at. Prevent duplicate active assignment.
- `auth_challenges`: purpose, channel, recipient, hashed OTP, expiry, resend-ready time, failed-attempt count, cooldown, consumed time.
- `sessions`: hashed opaque token, user ID, expiry, created/revoked timestamps, device metadata. Do not store raw session tokens.
- `password_reset_tokens` and staff setup tokens: token hash, owner, purpose, expiry, used-at.
- `addresses`: owner, recipient, phone, address lines, city, state, postal code, address type, default flag. Order records take immutable address snapshots.

Normalize email case and phone format. Never expose password hashes, OTPs, reset/setup tokens, or session secrets in API responses or logs.

### 4.2 Catalogue and content

- `brands`: name, normalized name, enable-to-store state, created/updated by and timestamps. Brand enablement is a selectable state, not free-form text. Editing is limited to name and enabled/disabled state.
- `categories`: name, unique slug, image/media reference, sort order, enabled state, parent category if applicable.
- `category_spec_fields`: category/subcategory ID, stable key, display label, unit, required flag, filterable flag, sort order.
- `products`: stable ID, unique SKU, name, brand/category/subcategory IDs, model/MPN, description, use case, publication/sale state, customer-facing price, cost if separately authorized, GST rate, HSN, best-seller flag, pre-order flag and expected availability, DGCA/compliance text, replacement-request window, creation/update actor and timestamps.
- `product_spec_values`: product ID, specification field key, raw typed value, normalized numeric value when possible, unit snapshot.
- `product_media`: product ID, durable media URL/key, alt text, sort order, crop/variant metadata, primary flag.
- `product_related_items`: source product, related product, display order.
- `bulk_price_tiers`: product ID, minimum quantity, discount type/value, effective dates, active state.
- `product_sale_events`: sale start/stop actor and time for reliable audit/history.
- `product_reviews`: customer, product, order line, rating, text, moderation state, submitted/edited timestamps.
- `review_media`: review ID, storage key, media type, moderation state.

Product detail records must include all customer-visible product information: images, descriptions, specification table, compliance notes, GST/HSN data used for customer display/invoice, stock/pre-order messaging, replacement window, and customer-facing content fields.

Use category templates to validate and render specifications. A category may not be deleted while products depend on it unless products are migrated or the dependency is explicitly resolved. SKU uniqueness is case-insensitive. A sale cannot start if required customer-visible content, valid price/tax fields, category, SKU, or required media are missing. Stopping a sale unpublishes but does not delete the product or stock history.

### 4.3 Inventory

- `inventory_balances`: product ID, on-hand quantity, reserved quantity, reorder threshold, version.
- `inventory_ledger`: immutable movement entries (receipt, reservation, reservation release, adjustment, replacement dispatch, correction), quantity delta, reference type/ID, actor/system source, timestamp, reason.
- `stock_reservations`: order line, product, quantity, expiry/release time, state.
- `incoming_purchases`: product, SKU snapshot, quantity ordered, expected arrival, status, purchase/reference ID, alert link, received timestamp/actor.
- `stock_alerts`: product, alert state (`Action needed`, `Incoming order created`, `Fulfilled`), threshold/on-hand snapshot, linked incoming purchase, timestamps.
- `back_in_stock_subscriptions`: product, customer/email, created/notified timestamps, state.

Compute `available = on_hand - reserved`. Low stock is `available > 0 and available <= threshold`; out of stock is `available <= 0`. Do not store a second editable “available” count. Stock changes only through transactionally written ledger entries. Receiving incoming stock increases on-hand exactly once and completes/reconciles the linked alert. Pre-order demand is shown only for pre-sale products with incoming stock.

### 4.4 Commerce records

- `carts` and `cart_lines`: owner/session, product, quantity, price snapshot for display only, last activity. Revalidate product state, current price, discounts, and stock at checkout.
- `orders`: unique public order number, customer, order state, payment state, totals, currency, source channel, B2B flag, placed/updated timestamps, cancellation reason.
- `order_lines`: product/SKU/name/spec/HSN/tax/price snapshots, quantity, discount and tax components, fulfillable quantity.
- `order_addresses`: immutable shipping/billing snapshots, GSTIN snapshot and place-of-supply state.
- `payments`: provider, provider order/payment reference, amount, state, idempotency key, timestamps. Never store raw card data.
- `payment_events`: verified provider webhook events with unique provider event ID and processing result.
- `shipments`: order/replacement order, carrier, AWB, tracking URL, shipment state, labels and timestamps.
- `shipment_events`: immutable carrier status history, carrier event ID, event time, source payload reference.
- `invoices`: unique sequential invoice number, order, invoice date, seller/buyer tax identity snapshots, totals, immutable document reference.
- `invoice_lines`: HSN/product description, quantity, taxable value, GST rate, CGST, SGST, IGST, line total.
- `replacement_requests`: original order line, customer, reason, description, media references, request state, review actor/notes, decision timestamps, linked replacement order.
- `order_events`: order lifecycle history with actor/system, prior/next states, note, timestamp.

Order/payment/shipment/replacement statuses must be separate state machines. Never encode payment failure as an order “On hold” state.

### 4.5 Marketing, B2B, support, and administration

- `deals`: name, placement (`Today’s Deal`, `This Week’s Deal`, other supported placement), product/SKU, discount type (`percentage` or `amount`), value, start/end timestamps, state, created/updated by.
- `coupons`: normalized code, discount type/value, minimum order, usage limits, per-customer limits, expiry, active state.
- `coupon_redemptions`: coupon, customer, order, amount, timestamp; unique constraints prevent duplicate redemption.
- `abandoned_carts`: cart, customer/contact, cart value snapshot, first-abandoned and last-activity times, state, recovery attribution.
- `cart_offers`: abandoned cart, type/value, discount amount, discounted total, expiry, offer state, creator, notification state.
- `notification_outbox`: event/template/channel/recipient/payload reference, idempotency key, attempt count, next retry, provider result.
- `broadcasts`: offer, channels, audience/query snapshot, message preview, scheduled/sent state and metrics.
- `bulk_quote_requests`: reference number, company/contact, phone/email, optional GSTIN, product/SKU, quantity, timeline, notes, status, response quote and timestamps.
- `chat_conversations` and `chat_messages`: session/customer, message text, timestamps, referenced product IDs, model/provider metadata where approved, handoff/ticket ID.
- `support_tickets`: reference, customer, linked conversation/order if applicable, category, status (`New`, `Resolved`), assigned staff, internal resolution notes, resolved-by staff ID and time.
- `policies`: page type, content/version, published state, editor, last-updated.
- `storefront_drafts`: type (`hero` or `homepage_categories`), serialized validated draft, version, editor, timestamps.
- `storefront_versions`: applied immutable version and actor/time.
- `approval_challenges`: target draft/version, OTP hash, recipient, expiry/attempt counters, consumed time.
- `knowledge_sync_jobs`: requested/started/finished times, actor, status, item counts, error summary, source version.
- `knowledge_sync_items`: job, product ID/SKU snapshot, change type (`New`, `Updated`, `Removed`), changed-field summary, result.
- `staff_activity`: append-only actor/action/entity/reference, before/after JSON, outcome, role-at-time, timestamp, correlation ID, demo flag only for explicitly synthetic data.

## 5. Business workflows and application logic

### 5.1 Authentication and account lifecycle

1. Normalize and validate identifiers; use generic auth error responses to avoid account enumeration.
2. Customer login and registration use the approved customer experience (email/mobile options and OTP verification as enabled). Staff login is company email only; no staff phone-login or customer social login for staff.
3. OTPs are random, short-lived, single-use, hashed at rest, and rate-limited by IP and identifier. The original FRD proposes 6 digits, 5-minute expiry, resend after 30 seconds, three incorrect attempts, and a 60-second cooldown; configure these as initial defaults unless product owner approves different limits.
4. Passwords are stored using a modern password hash (Argon2id preferred; scrypt/bcrypt only if deployment standards require). Staff setup links expire after 72 hours and are single-use. Password reset links expire after one hour unless security review approves a different policy.
5. Enforce login throttling/account lockout; initial FRD default is 5 failed attempts followed by a 15-minute lock, returning the generic message “Invalid email or password.”
6. Set secure, HttpOnly, SameSite cookies; rotate on login/privilege changes; revoke server-side on logout, password reset, staff deactivation, or role removal. Use shorter idle sessions for staff than customer “remember me” sessions.
7. Staff status and role changes invalidate active sessions or force permission refresh. All authorization checks use fresh effective permissions.

### 5.2 Product/category/brand lifecycle

1. Product create/edit validates SKU uniqueness, active brand/category, required description/specification fields, price, GST rate, HSN, image count, stock, and pre-order availability date.
2. Save draft creates/updates a non-sale product. Start sale validates publication requirements and publishes the product. Stop sale unpublishes without deleting historical orders or stock ledger.
3. Category specification templates drive admin product fields and storefront filters. Filterable numeric specs must be stored/queryable in normalized form; free-text values remain searchable.
4. Deleting a category with products is blocked until products are reassigned or the dependency is otherwise resolved. Category/subcategory ordering is stored explicitly.
5. New product/category/brand changes invalidate storefront caches and trigger a catalogue-change indicator for AI knowledge review.
6. New products enter product knowledge as New; changed fields as Updated; stopped/deleted products are excluded from customer recommendations and appear as Removed at the next knowledge sync.
7. Admin product-list filters include All, On sale, Stopped, Draft, Out of stock, and Low stock. Out-of-stock/low-stock are derived from available inventory; they are not sale states. Product list row selection opens the detail view; details contain edit/start-sale/stop-sale operations and all customer-visible product content, including GST split information where it can be calculated for a specific transaction.
8. Brand creation and editing use a selectable enabled/disabled state. Editing a brand changes only its name and enabled state; changing status must not rewrite historical order/product snapshots.

### 5.3 Media uploads and image crop

- Accept only configured image formats and size limits. Validate file signature, not only extension; scan uploads; generate optimized responsive renditions and thumbnails; strip EXIF location data.
- Store media in durable private/public object storage with stable keys and CDN URLs. Do not store large image bytes in database rows or browser local storage.
- Store crop coordinates/variant dimensions from the existing image-crop workflow. Keep original upload where permitted for recropping; serve only approved variants.
- Reorder images transactionally; exactly one primary image per product/category/hero card.
- Enforce ownership and authorized access to draft/temporary media, signed upload URLs, and cleanup of abandoned uploads.

### 5.4 Cart and checkout

1. Cart operations are idempotent where possible and validate that product is saleable, quantity is positive, and requested stock/pre-order rules permit the quantity.
2. Cart may persist for a guest session and merge into the signed-in customer's cart after authentication; merge must not double-count duplicates and must revalidate stock/price.
3. Checkout preview is server-calculated and returns line-level item totals, discounts, shipping quote, taxable base, GST breakup, payable total, and any stock/eligibility warnings.
4. Never trust client-supplied price, GST, discount, stock, shipping, or total.
5. Collect shipping address fields required by delivery partner and show address-only checkout form per latest UI; contact identity is taken from the signed-in account where possible, not duplicated as editable name/email/mobile fields on the delivery address step.
6. Validate postal code serviceability and estimated delivery before payment where a provider is configured. The delivery-cost calculation and free-shipping threshold remain an owner-approved configuration, not an invented hard-coded value.
7. Validate optional GSTIN format and buyer state. A valid GSTIN used for the purchase marks the transaction/customer as B2B according to the confirmed classification policy.
8. Require an idempotency key for checkout/order creation. In a database transaction, reprice, revalidate stock, reserve quantities, persist order and line/address/tax snapshots, then initiate payment.
9. Payment success is established only from a verified provider callback or server-side provider verification, never a browser redirect alone.
10. On payment timeout/failure, retain a separate payment-attempt state and allow the configured retry window; initial FRD proposes 30 minutes followed by cancellation and reservation release. Do not add an order hold state.
11. Release reservations exactly once on order cancellation, payment timeout, or other terminal failure. Never release stock twice when callbacks are replayed.

### 5.5 GST, price calculation, invoices, and reporting

- Use order-time snapshots of seller GSTIN/address, buyer GSTIN/address, HSN, taxable amount, GST rate, discount allocation, and tax components.
- Determine intra-state versus inter-state supply from configured place-of-supply rules; use CGST+SGST for intra-state and IGST for inter-state, subject to accountant-approved tax treatment.
- Use integer paise and deterministic rounding at line/tax level. Document whether displayed catalogue prices include GST; the current screens/FRD use mixed “base price” and “price including GST” language, so this must be explicitly approved before implementation.
- Generate one unique invoice number per finalized invoice using a concurrency-safe sequence; invoice and line records are immutable after issue. Corrections use an approved adjustment/credit-note process outside the current UI scope; do not implement refunds as a shortcut.
- Generate invoice PDF from persisted invoice snapshots. Order history and admin detail must link to the same invoice record.
- GST reports aggregate issued invoice lines by month, quarter, financial year, or custom date range, with filters for customer type, HSN, rate, invoice/order/customer/GSTIN. Show invoice-wise and HSN-wise tax splits and export CSV/PDF from the same filtered query.
- GST reports must reconcile to invoice-line totals. Never derive them from current catalogue rows or demo sample data. Have an Indian tax professional approve tax calculations and invoice wording before production use.

### 5.6 Order lifecycle, shipping, and tracking

Allowed order transitions:

`Placed → Processing → Packed → Shipped → Delivered`

`Placed/Processing/Packed → Cancelled` only when cancellation policy and fulfillment state permit. Other transitions require explicit policy and audited override.

- Every transition writes an immutable `order_event` with actor/system identity and timestamp.
- Order manager/admin can search by order number/customer, filter by state/date/B2B, and perform only valid transitions.
- Create a shipment only for eligible fulfillable quantities. Store carrier request/response IDs, AWB, label, tracking URL, packages, and line quantities.
- DTDC is the specified primary/sole carrier in the draft FRD; confirm service contract, credentials, supported APIs, rate calculation, and pickup operations before implementing.
- Treat carrier webhooks as untrusted and potentially duplicated/out of order. Verify signatures where supported, deduplicate provider event IDs, retain raw event references, and prevent regression to an earlier order state.
- Customer tracking page reads the order's latest shipment state and chronological tracking events. Customer order tracking selection from “Track order” opens that order's detail, not only the generic order list.
- Cancellation never triggers a refund in the current scope. Any payment reversal requirement needs a separately approved policy and UI.

### 5.7 Replacement-only after-sales

1. Customer may request replacement only against an eligible delivered order line within the configured product/order window.
2. Capture reason, description, and optional photos/videos; validate media type/size and retain authorized references.
3. Initial state is `Requested`. Admin/Order Manager may request more information, approve, or reject, with internal decision note and customer-facing message separated.
4. Approval creates one replacement order linked to the original order, original line, and invoice. Use an idempotent transaction so repeated approval cannot create duplicate replacement orders.
5. Replacement order uses normal inventory reservation and shipment tracking; do not charge a new amount unless a separately approved price-difference process exists.
6. If replacement stock is unavailable, keep the replacement request in a specific stock-waiting workflow state or offer an equivalent product subject to customer acceptance. This is not an order `On hold` status and must not create a returns/refunds workflow.
7. Track product replacement quantity so Sales Insights can compute replacement rate as replacement units divided by units sold. Zero-sales products show N/A.

### 5.8 Inventory, receipts, and alerts

- Every stock change writes a ledger row and updates or recomputes the inventory balance within one transaction.
- On order placement/payment policy milestone, reserve stock according to the approved reservation point. On cancellation/timeout, release the reservation once.
- Threshold crossings create/update an alert: `Action needed → Incoming order created → Fulfilled`. If receipt still leaves available stock at/below threshold, create a new action-needed alert after the linked alert is fulfilled.
- Creating an incoming purchase records quantity and expected arrival but does not change stock.
- Receiving a purchase adds its quantity exactly once, marks receipt fulfilled, updates linked alert, and triggers eligible back-in-stock notifications.
- Keep back-in-stock subscriptions separate from low-stock alerts. Notify only once per availability cycle unless customer resubscribes.
- Demand views include sales velocity, wishlist demand, eligible pre-order volume, and reorder indicators. Pre-order demand is limited to pre-sale products with incoming stock.

### 5.9 Reviews and moderation

- Permit review creation only for an authenticated verified purchaser with a delivered order line for the product.
- A review includes rating 1–5, text, and optional moderated image/video attachments. Enforce configured length and file limits.
- Prevent duplicate reviews for the same customer/order line unless edit policy explicitly allows updates.
- Only published/approved reviews affect product average and count. Moderation/hide actions require Owner/Admin and are audited.
- Show “Rate and review this product” for each eligible item on a delivered order detail page.

### 5.10 Storefront hero/category editing and public content

- Store edits as draft versions; do not overwrite applied content when a draft is saved.
- Validate hero cards (copy, image, CTA, destination, order, enabled state) and homepage categories (name, image, destination, order, enabled state).
- Draft save requires no OTP. Apply requires a fresh, one-time email OTP tied to the exact draft version and action; modifying the draft invalidates the challenge.
- Applied versions are immutable and atomically become the active storefront version. Cancellation/invalid OTP leaves the previous active version unchanged.
- Record image crop variants and verify the required dimensions/aspect ratio.
- About page may link to the supplied public AeroPartHub site. Contact page uses `sales@aeroparthub.co` as the displayed sales contact. Editable company-policy content is versioned and approved before publication.

### 5.11 Deals, coupons, abandoned carts, and offer notifications

- Deal fields include deal name, placement, searchable product/SKU selection, discount type, value, start/end time, and state. Validate `start < end`; percent is in `(0,100]`; fixed amount is positive and cannot exceed eligible amount.
- Deals auto-activate/expire by server time. Storefront price and badge are computed by backend rules.
- Coupon validation checks active dates, minimum cart value, global/per-customer use limits, product/category eligibility, and prior redemption. Discount stacking with a deal or another coupon is a business decision that must be configured and consistently enforced.
- Define abandonment by a server-side inactivity threshold and checkout exclusion; do not expose a tunable settings screen unless explicitly requested.
- Separate abandoned carts from offered carts. “Make an offer” captures discount type/value, displays discount amount and resulting cart value, expiry, and message preview before send.
- Create the offer and notification outbox record transactionally. Record sent/failed/delivered/opened/clicked/conversion events when the provider supports them. Do not report an offer as sent if the provider rejects it.
- Recovery links use signed, expiring tokens scoped to the cart/offer, never expose another customer's account or cart.
- Broadcast channels may include email, push, or WhatsApp only after the channel provider and consent/compliance rules are configured. Every marketing send is permission-gated and auditable.

### 5.12 Bulk quotes and B2B

- Product-page quote request captures company, contact name, phone, email, optional GSTIN, product/SKU, required quantity, delivery timeline, and notes.
- Generate a unique reference. Notify authorized Owner/Admin and Inventory Manager and send a receipt acknowledgment after contact-provider success/queued result.
- Admin/Inventory Manager can view allowed fields; responding with a quote records quoted quantities/prices/validity and sends a message to the buyer.
- GSTIN entry can classify an order/customer as B2B; retain the actual GSTIN snapshot on the order/invoice. Do not create a separate B2B authentication role.
- B2B orders are normal orders with a classification flag and report filter, not a separate inventory or payment ledger.

### 5.13 Product-guide AI and support

- Build product-guide retrieval/index only from approved, currently saleable catalogue data and explicit inventory/availability fields. Removed/stopped products must not be recommended as purchasable.
- Recommendations return 1–3 real product records with stable IDs and canonical storefront links. The backend should validate IDs/URLs before returning them to clients.
- For uncertain questions or requests needing staff, create a support ticket linked to the conversation and return a ticket reference. Do not claim an answer or product availability unsupported by catalogue data.
- Knowledge sync is an asynchronous job. Before sync, show products classified New, Updated, or Removed and changed fields. On confirmation, create a job using a consistent catalogue version; report progress, indexed counts, completion/failure, and retry safely.
- Support ticket detail exposes customer contact information authorized for support and read-only order context. Chat history is read-only. Resolution requires an internal note and a staff account; persist `resolved_by_staff_id` and `resolved_at`.
- Keep catalogue knowledge sync out of Support; it belongs under Catalogue.

### 5.14 Staff activity and operational audit

- Persist server-side append-only events for every consequential admin mutation: product/category/brand updates, sale state changes, stock adjustments/receipts, orders/shipments/replacements, marketing sends, tickets, storefront publication, staff/role changes, policies, and exports.
- Capture actor ID/email, role at time, action, module, entity ID/reference, before/after values with secrets/PII redacted, result, timestamp, request/correlation ID, source IP/device metadata per retention policy.
- Admin-only search/filter by staff, action, module, entity, and date; opening an event shows detail. Do not allow edit/delete from normal application routes.
- Store staff resolution identity as a verified staff email/ID, not a hard-coded mock email.

### 5.15 Dashboard and Sales Insights

- Overview KPIs are today's revenue, today's orders, new customers, low-stock products, and pending orders, each compared with an equivalent previous period. KPI drill-through links to the relevant detail/filter. Do not duplicate Top Products on Overview.
- Sales Insights owns product quantity analysis and supports a date range/custom period, pagination where needed, and CSV export with the same filters applied.
- Required charts:
  1. Top products by units sold: horizontal bar chart, ranked by order-line quantity.
  2. Stock versus units sold by product: grouped bar or scatter; label current available stock separately from sold units in the selected period.
  3. Replacement rate by product: `replacement units ÷ units sold × 100`; a product with zero units sold is N/A, not 0%.
  4. Units by category.
  5. Units by brand.
- Count paid/confirmed sales according to the finance-approved order inclusion policy; exclude cancelled/unpaid orders and avoid counting replacement fulfillment as a new sale. Count replacement quantities separately in the replacement-rate numerator.
- All chart results must reconcile to order lines, inventory balances, and replacement records. Use stable product/category/brand IDs for aggregation; display labels are not grouping keys.

## 6. API requirements

Use versioned JSON REST endpoints under `/api/v1`, consistent error envelopes, pagination, filtering, request validation, and OpenAPI documentation. Names below are logical resources, not a final URL contract.

| Domain | Required operation groups |
|---|---|
| Authentication | Customer signup/login/OTP verify/resend, staff login, password reset, staff invitation/setup, session/me/logout. |
| Public catalogue | Product list/search/suggestions/detail, category tree, filter facets, brands, deals, policies, product-guide recommendations. |
| Admin catalogue | Product CRUD/draft/publish/stop, category/subcategory/spec schema CRUD/reorder, brand create/edit/enable/disable, bulk import preview/commit. |
| Storefront content | Read active hero/categories; read/save drafts; upload media; request/verify email OTP; apply version. |
| Customer account | Profile read/update, verified email/phone changes, address CRUD/default, wishlist operations. |
| Cart/checkout | Cart read/add/update/remove, checkout preview, serviceability/shipping quote, order create with idempotency key. |
| Payments | Provider intent/session creation, verified webhook, payment status/retry/cancel. |
| Orders | Customer/admin list/detail, valid state transition, cancellation, invoice download, shipment create, tracking events. |
| Replacements | Customer create/list/detail; admin request-info/approve/reject; linked replacement order and shipment. |
| Inventory | Stock summary, ledger, adjustment, incoming purchase create/receive, alert list/transition, back-in-stock subscribe. |
| Customers/B2B | Authorized customer list/profile/order history, quotes create/list/detail/respond, B2B order filter. |
| Reviews | Eligible products, submit/edit per approved policy, media upload, admin moderation. |
| Marketing | Deals/coupons CRUD, validate coupon, abandoned/offered cart list/detail, make offer, broadcast preview/send, outcome metrics. |
| Support/AI | Conversation/message, recommendations, handoff/create ticket, ticket list/detail, add internal note, resolve, read-only transcript. |
| Knowledge sync | Current change preview, sync job create/status/retry, item-level results. |
| Staff/audit | Staff CRUD/activation/role assignments, staff activity search/detail. |
| Analytics/GST | Overview KPIs, Sales Insights charts/filters, GST period report, CSV/PDF exports. |

### API behavior requirements

- Use `400` for invalid input, `401` unauthenticated, `403` forbidden, `404` missing/unowned resource (avoid ID enumeration), `409` concurrency/state conflict, `422` business-rule violation, and `429` rate limit.
- Error shape should include stable machine code, safe user message, and request ID; never include stack traces or secrets.
- List endpoints use cursor or stable page pagination, maximum page size, explicit sort whitelist, and filter validation.
- Use `ETag`/version fields or `If-Match` for concurrent product/content edits.
- Mutating requests support idempotency keys where duplicate submissions could create orders, payments, offers, quotes, shipments, invoices, receipts, or replacement orders.
- Webhooks require provider signature verification, replay protection, event deduplication, and asynchronous retry handling.
- Sensitive exports are authorized, audited, time-limited, and avoid unnecessary customer PII.

## 7. Background jobs and events

Use a durable queue/outbox pattern for email/SMS/push, payment reconciliation, carrier updates, cart abandonment, deal activation/expiry, back-in-stock alerts, knowledge sync, invoice PDF generation, report export, and cleanup.

Recommended domain events include:

`ProductCreated`, `ProductUpdated`, `ProductSaleStarted`, `ProductSaleStopped`, `StockReserved`, `StockReleased`, `StockReceived`, `LowStockDetected`, `OrderPlaced`, `PaymentSucceeded`, `PaymentFailed`, `OrderCancelled`, `ShipmentCreated`, `ShipmentStatusChanged`, `OrderDelivered`, `ReplacementRequested`, `ReplacementApproved`, `TicketCreated`, `TicketResolved`, `DealActivated`, `CartAbandoned`, `CartOfferSent`, `StorefrontVersionApplied`, `KnowledgeSyncCompleted`.

Consumers must be idempotent. Use transactional outbox rows written in the same database transaction as the originating change. Retry transient failures with backoff; dead-letter and alert on persistent failures. Keep business state changes separate from notification-delivery state.

## 8. Security, privacy, and compliance

- Enforce TLS; secure headers; CSRF protection for cookie-authenticated mutations; strict CORS; request size limits; input/schema validation; parameterized SQL.
- Use least-privilege staff permissions and server-side object ownership checks.
- Passwords, OTPs, session tokens, setup links, webhook secrets, payment tokens, and signing keys must never appear in source control, logs, analytics, or the client bundle. Store secrets in deployment secret management.
- Rate-limit auth, OTP, AI, quote, upload, and payment endpoints. Apply abuse controls to public forms and AI costs.
- Encrypt sensitive data in transit and at rest; restrict access to GSTIN, addresses, phones, and support transcripts; redact where not needed.
- Payment card entry is delegated to Razorpay-hosted/tokenized flows; AeroPartHub must not store raw card data.
- Define retention/deletion rules for customer accounts, support transcripts, audit events, and uploaded media with legal review; retain order/invoice records according to applicable accounting requirements.
- Require consent and unsubscribe handling for marketing communications. WhatsApp/SMS/push delivery depends on provider contracts and applicable consent rules.
- Apply malware/image validation and signed URL/access policy for uploaded media.
- Maintain dependency patching, backups, restore testing, security monitoring, incident response, and audit access controls.

## 9. Non-functional requirements

Initial targets from the FRD, subject to load-test confirmation:

- Support 200 concurrent active sessions without material degradation.
- API p95 targets: read operations under 500 ms for ordinary catalogue/list requests; checkout/payment initiation under 2 seconds excluding third-party latency.
- Storefront LCP under 2.5 seconds on a representative 4G profile; initial page load under 3 seconds.
- Responsive support for 375px through 1920px clients; mobile API payloads avoid unnecessary fields.
- 99.9% monthly availability target for production after monitoring/operations are in place.
- Durable backups with documented recovery point/recovery time objectives approved by the business.
- All timestamps stored in UTC and presented in India Standard Time where appropriate.
- Observability: structured logs, metrics, tracing/request IDs, queue depth, provider failures, payment reconciliation, stock/order mismatch alerts, and security events.
- Accessibility and localization are primarily frontend requirements, but API validation/error messages must support stable translation keys.

## 10. Acceptance criteria and test scenarios

### Identity and permissions

- Staff cannot sign in with a phone number; customer account methods follow approved customer auth settings.
- Five invalid staff password attempts trigger the configured lock; the public error remains generic.
- Inventory Manager cannot call customer payment, staff management, or order-mutation endpoints.
- Support can read a linked ticket transcript/order context but cannot mutate the order or transcript.
- Admin privileges work without an Admin+Inventory composite role; multi-role union works for other assignments.
- Deactivated staff sessions are rejected; role change is reflected without relying on client-side role state.

### Catalogue and inventory

- Duplicate SKU is rejected case-insensitively.
- Category schema changes affect product validation and storefront facets without a code deployment.
- Product draft is not publicly purchasable; starting sale publishes it only after required-field validation.
- Stopping sale preserves order snapshots, reviews, and stock ledger while removing it from product discovery/recommendations.
- Product image reordering preserves one primary image and correct crop metadata.
- Concurrent checkouts cannot oversell stock; reservations and releases are exactly-once.
- Receiving the same incoming purchase twice does not increase stock twice.
- Alert progression and a later repeated threshold breach produce the correct separate alert lifecycle.
- Pre-order volume excludes products without incoming stock.

### Checkout, GST, and fulfillment

- Tampered client totals/prices/taxes are ignored; server reprices the cart.
- Repeating order creation with the same idempotency key returns the same order.
- Concurrent duplicate or delayed payment webhooks do not create duplicate paid orders or invoices.
- Intra-state and inter-state tax splits match approved test fixtures and invoice totals reconcile to line totals.
- Invoice numbers remain unique under concurrent orders.
- Payment timeout cancels according to approved timeout and releases reservation once; there is no On hold state.
- Order status cannot skip invalid transitions; repeated/out-of-order carrier events cannot regress status.
- Clicking Track Order returns the selected order detail and tracking timeline.
- Replacement approval creates one linked replacement order and never a return/refund record.
- Replacement request requires an eligible delivered order line.

### Marketing, support, CMS, analytics

- Coupon limits cannot be exceeded by concurrent redemptions.
- Deal activation/expiry uses server time and is correct at time boundaries.
- Make-an-offer preview matches the persisted discount and final cart value; send failures are visible and retryable.
- Customer cannot use an expired or another customer's recovery link.
- Hero/category draft save does not change active storefront content; only correct OTP applies the exact current draft.
- Product knowledge preview includes New/Updated/Removed items; failed sync does not claim success or remove the prior valid index.
- AI recommendation links resolve to active catalogue products; unsupported product info is not fabricated.
- Ticket resolution requires internal notes and records the actual staff actor/time; transcript is not editable.
- Only approved reviews count in the average; non-purchasers cannot create verified reviews.
- Sales Insights product quantity charts reconcile to order/replacement line records; zero-sales replacement rate is N/A.
- GST exports reflect applied filters and reconcile with invoice snapshots.
- Staff activity records successful and explicitly simulated operations accurately; failed mutations do not appear as successful actions.

## 11. External integrations and decisions to confirm

The following require business/provider decisions before production implementation. Do not invent credentials, rates, statutory interpretations, or operational policies.

1. **Database and hosting:** approved production database, region, backup, migration, and deployment strategy. Do not add a database to the demo.
2. **Customer auth:** final combination of email/mobile, OTP, passwordless/password, account recovery, and identity verification. Staff remains email-only.
3. **Email/SMS/WhatsApp/push:** provider, sender identities, templates, opt-in records, delivery webhooks, and retry/retention policy.
4. **Payment:** Razorpay account, supported methods, webhook signing, refund/reversal policy (if ever added), reconciliation schedule, and COD decision.
5. **Shipping:** DTDC contract/API access, serviceability, tracking webhooks, pickup/label flows, weight/dimension rules, shipping fee and free-shipping threshold.
6. **GST/invoicing:** seller GST registrations/address, HSN/rate master, price tax-inclusion policy, place-of-supply rules, invoice numbering scheme, financial year/report layout, and professional tax review.
7. **Replacement policy:** eligible reasons, evidence, submission window, review SLA, stock-wait behavior, equivalent-product consent, and who bears shipping cost.
8. **Deals/coupons:** stacking order, allocation across mixed-tax line items, usage limits, and behavior when sale price and coupon overlap.
9. **Abandoned cart:** exact abandonment threshold and offer expiry/retry limits.
10. **AI provider:** model, retrieval/index service, privacy/retention settings, content safety, prompt-injection controls, evaluation set, and escalation rules.
11. **Data governance:** user-data retention, deletion/anonymization, support transcript retention, audit retention, and authorized export policy.
12. **Category and media operations:** upload size/dimension limits, approved formats, and crop dimensions for category/subcategory and hero images.

## 12. Implementation sequence

1. Approve the open decisions and production/demo boundary.
2. Establish schema, migrations, access-control middleware, error envelope, audit/outbox patterns, and contract tests.
3. Implement identity and staff permissions; then catalogue/categories/media and inventory ledger.
4. Implement cart/checkout/order/payment/GST/invoice/shipment with concurrency and webhook tests.
5. Implement replacement-only workflows, customer accounts/reviews, B2B quotes, marketing recovery, and support.
6. Implement storefront draft/OTP publication, AI knowledge sync, analytics, GST reports, and exports.
7. Run security review, tax/accounting review, integration certification, load tests, restore tests, and end-to-end acceptance before production launch.

**Release gate:** No production launch until role checks are enforced server-side, order/payment/stock transitions are transactional and idempotent, GST/invoice behavior is professionally reviewed, third-party callbacks are verified, and all demo-only data/behavior is clearly separated from production records.
