# Webhooks, events & background jobs

> **Read with README §1.5–§2.3.** Bodies shown in this file are the inner `data` payload: on the wire every answer is wrapped in the response envelope (`success`, `message`, `data`, `meta`, `error`). Error codes are UPPER_SNAKE_CASE, auth is a 15-minute JWT access token plus a rotating refresh token (no CSRF token, no session cookie), and file endpoints answer with a signed link instead of the file. `openapi.generated.json` is exact.

## 1. Inbound webhooks

All webhook routes are unauthenticated by session but **authenticated by signature**. They live under `/api/v1/webhooks/*`, accept raw bodies (signature is computed over the exact bytes), and are not rate-limited by user (only by provider IP allow-list where published).

Common pipeline for every inbound webhook:

1. Read the raw body; reject `>1 MB` (`413`).
2. Verify signature/secret (constant-time compare). Fail → `401`, nothing stored except a security log line.
3. Check timestamp/replay window (≤ 5 min where the provider supplies a timestamp).
4. Insert into `webhook_inbox (provider, event_id, received_at, payload, status)` with a **unique key on `(provider, event_id)`**. Duplicate → `200` immediately (idempotent).
5. Respond `200` quickly; processing is asynchronous via the outbox worker. Unknown event types are stored and acknowledged, never errored.
6. Processing is idempotent and **order-tolerant** (state only moves forward; late events never regress a state).
7. Failures retry with backoff (1 m, 5 m, 30 m, 2 h, 6 h, then dead-letter + alert).

### 1.1 Razorpay — `POST /webhooks/razorpay`

Header `X-Razorpay-Signature` = HMAC-SHA256(rawBody, webhookSecret). Event ID from `X-Razorpay-Event-Id`.

| Event | Effect |
|---|---|
| `payment.authorized` | Record `pending`; capture if auto-capture is off |
| `payment.captured` / `order.paid` | Verify `amount`, `currency`, and `order_id` match our Payment; mark `paid`; order → payment `paid`, move to `processing` queue, emit `payment.succeeded`, send confirmation |
| `payment.failed` | Mark attempt `failed` with `failureCode`; order stays `placed` until `retryUntil` |
| `refund.processed` | Mark refund done; notify customer |
| `refund.failed` | Mark failed; alert staff (reconcile) |

Safety rules: amount mismatch → do **not** mark paid; flag `payment.amount_mismatch` for manual review. A late capture on an order already cancelled for timeout triggers an automatic refund and a staff alert. The client-side `/payments/{id}/verify` call is advisory; if it and the webhook disagree, the provider fetch decides.

### 1.2 DTDC — `POST /webhooks/dtdc`

Authentication: shared secret header `X-AeroPartHub-Webhook-Key` (rotated quarterly) + source-IP allow-list if DTDC provides one. Fallback: scheduled poller (every 30 min for open shipments) so tracking works even if webhooks fail.

| Status from carrier | Shipment status | Order effect |
|---|---|---|
| booked / pickup scheduled | `created` | — |
| picked up | `picked_up` | `shipped` already set at shipment creation |
| in transit / at hub | `in_transit` | — |
| out for delivery | `out_for_delivery` | — |
| delivered | `delivered` | order → `delivered`; starts the replacement + review windows |
| undelivered / exception | `exception` | alert in Orders view |
| RTO initiated / delivered to origin | `rto` | staff alert; no automatic refund (replacement-only policy; handled manually) |

Events are keyed by `(awb, status, carrierTimestamp)` for dedupe and appended to `shipment_events`.

### 1.3 Notification providers (email / WhatsApp)

`POST /webhooks/notifications/{provider}` — delivery receipts (`delivered`, `opened`, `clicked`, `bounced`, `failed`, `complained`). Provider signature verified per provider. Updates `notification.status` and broadcast / cart-offer metrics. Hard bounce or complaint suppresses that address from marketing sends.

## 2. Outbound events (domain events)

Every state change writes a domain event to the **transactional outbox** in the same DB transaction. A worker publishes events to internal consumers (notifications, search index, analytics, knowledge sync, reservations). Events are at-least-once; consumers dedupe on `eventId`.

Envelope:
```json
{ "eventId": "evt_01J…", "type": "order.shipped", "version": 1, "occurredAt": "…",
  "actor": { "type": "staff|customer|system", "id": "…" }, "aggregate": { "type": "order", "id": "ord_…" },
  "requestId": "req_…", "data": { … } }
```

| Domain | Events |
|---|---|
| Customer | `customer.registered`, `customer.verified`, `customer.profile_completed`, `customer.deleted_requested` |
| Catalogue | `product.created`, `product.updated`, `product.sale_started`, `product.sale_stopped`, `product.price_changed`, `category.updated`, `brand.updated` |
| Inventory | `stock.adjusted`, `stock.reserved`, `stock.released`, `stock.received`, `stock.low`, `stock.out`, `stock.replenished`, `alert.opened`, `alert.ordered`, `alert.fulfilled` |
| Order | `order.placed`, `order.processing`, `order.packed`, `order.shipped`, `order.delivered`, `order.cancelled`, `invoice.issued` |
| Payment | `payment.created`, `payment.succeeded`, `payment.failed`, `payment.expired`, `refund.created`, `refund.processed`, `payment.amount_mismatch` |
| Shipment | `shipment.created`, `shipment.updated`, `shipment.exception`, `shipment.rto` |
| After-sales | `replacement.requested`, `replacement.information_needed`, `replacement.approved`, `replacement.rejected`, `replacement.stock_waiting`, `replacement.fulfilled` |
| Reviews | `review.submitted`, `review.published`, `review.rejected` |
| Marketing | `deal.activated`, `deal.expired`, `coupon.redeemed`, `cart.abandoned`, `cart_offer.sent`, `cart_offer.redeemed`, `broadcast.sent` |
| Support | `ticket.created`, `ticket.noted`, `ticket.resolved` |
| Staff | `staff.invited`, `staff.activated`, `staff.roles_changed`, `staff.deactivated`, `staff.login_failed`, `staff.locked` |
| Storefront | `storefront.draft_saved`, `storefront.applied`, `policy.published` |
| Knowledge | `knowledge_sync.requested`, `knowledge_sync.completed`, `knowledge_sync.failed` |

Key consumer reactions:

- `order.placed` → email/WhatsApp confirmation, reserve stock (already done in tx), start payment-timeout timer.
- `payment.succeeded` → confirmation + invoice number reservation, staff queue.
- `order.packed` → issue **invoice** from the order snapshot (immutable).
- `order.delivered` → open review eligibility and replacement window.
- `stock.received` → back-in-stock notifications, resume `stock_waiting` replacements, close alert.
- `product.*` → search index + "knowledge catalogue is stale" flag.

## 3. Background jobs

| Job | Schedule / trigger | Behaviour |
|---|---|---|
| `outbox.publish` | continuous | Drain outbox, retry with backoff |
| `webhook.process` | on insert | Process inbox rows |
| `payment.expire` | every minute | Expire unpaid attempts past `retryUntil`; cancel order; release stock |
| `reservation.sweep` | every 5 min | Safety net: release reservations of cancelled/expired orders |
| `shipment.poll` | every 30 min | Poll DTDC for open shipments |
| `cart.detect_abandoned` | every 15 min | Mark carts idle ≥ threshold (default 2 h) |
| `cart_offer.expire` | hourly | Expire offers |
| `deal.state` | every minute | Activate/expire deals by schedule |
| `broadcast.dispatch` | per minute | Send due scheduled broadcasts in batches with per-provider rate limits |
| `otp.cleanup`, `session.cleanup` | daily | Purge expired OTPs/sessions |
| `media.purge_orphans` | hourly | Delete unreferenced uploads > 24 h |
| `staff.invite_expire` | hourly | Expire setup links > 72 h |
| `analytics.rollup` | hourly | Pre-aggregate KPIs (Asia/Kolkata days) |
| `knowledge.sync` | on request | Index catalogue snapshot |
| `invoice.render` | on issue | Render and store PDF from the snapshot |
| `audit.archive` | monthly | Move > 18-month events to cold storage (still searchable) |

All jobs are idempotent, take advisory locks to avoid double running, record runs (`job_runs`) and alert after N consecutive failures.

## 4. Notification templates

Transactional (always sent): OTP, order placed, payment failed/retry, packed, shipped (AWB + link), delivered, cancelled, refund processed, replacement requested/information needed/approved/rejected/shipped, staff invite, staff reset. Marketing (opt-in, unsubscribe link): cart offer, broadcast, back-in-stock. Channel follows the customer's preference (WhatsApp or email); email is the fallback; failures are retried once on the other channel for transactional messages.
