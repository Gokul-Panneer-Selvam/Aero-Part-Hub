# AeroPartHub — Class Design (backend)

Object design for the AeroPartHub backend, written in TypeScript terms but framework-agnostic (Express/Fastify/NestJS all fit). It turns the API contract ([`../api`](../api/README.md)) and data model ([`er-diagram.md`](./er-diagram.md)) into classes, using established design patterns where they remove real coupling — most importantly **Factory** for the integrations that change (payments, messaging, shipping, storage) and a **Singleton** for the database connection pool.

## 1. Principles

| Principle | How it shows up |
|---|---|
| **Layering** | `Controller → Service → Repository → Database`. Controllers parse/validate HTTP only; services own business rules and transactions; repositories own SQL; nothing skips a layer |
| **Dependency inversion** | Services depend on interfaces (`PaymentGateway`, `ShippingCarrier`, `NotificationChannel`, `Repository`), never on Razorpay/DTDC/SES SDKs. Concrete classes are wired in one place (the composition root / DI container) |
| **Open/closed** | Adding Stripe, a new courier, SMS, or a new GST rule means adding a class and registering it, not editing services |
| **Single responsibility** | One reason to change per class: e.g. `OrderStateMachine` only decides transitions; `InventoryService` only mutates stock; `InvoiceBuilder` only builds invoices |
| **Liskov / interface segregation** | Small interfaces (`PaymentGateway` has 5 methods); every implementation, including mocks, is substitutable in tests and in `mock` mode |
| **Transactions at the service boundary** | A service method = one unit of work. The domain event (outbox) and audit row are written in the same transaction |
| **Immutability where the law says so** | Invoices, ledger, audit: classes expose only `create/append`, no update methods |
| **Fail closed** | Factories throw on unknown provider keys; webhooks reject on bad signature; policies default to deny |

### Pattern map (what is used where)

| Pattern | Applied to | Why |
|---|---|---|
| **Singleton** | `Database` (connection pool), `AppConfig`, `Logger` | Exactly one pool per process; shared, lazily created, closed on shutdown |
| **Factory** (+ registry) | `PaymentGatewayFactory`, `NotificationChannelFactory`, `ShippingCarrierFactory`, `StorageProviderFactory` | Choose provider by config/channel at runtime; keep SDKs out of business code |
| **Adapter** | `RazorpayGateway`, `DtdcCarrier`, `EmailChannel`, `WhatsAppChannel`, `S3Storage` | Wrap vendor APIs behind our interfaces and map vendor errors to ours |
| **Strategy** | `TaxStrategy` (intra/inter-state), `DiscountStrategy`, `ChannelSelector`, `PermissionPolicy` | Swap algorithms without conditionals |
| **State** | `OrderState` subclasses + `OrderStateMachine`, replacement/payment/shipment machines | Legal transitions live with the state, illegal ones throw `409` |
| **Template Method** | `AbstractWebhookHandler` (verify → dedupe → parse → process) | Common security/idempotency pipeline, provider-specific steps |
| **Observer / Pub-Sub** | `OutboxEventBus` + `EventHandler`s | Decouple "order paid" from emails, invoices, analytics |
| **Repository** | `ProductRepository`, `OrderRepository`, … | Isolate persistence; testable with in-memory fakes |
| **Unit of Work** | `UnitOfWork` / `TransactionManager` | One transaction across several repositories |
| **Facade** | `CheckoutFacade`, `OrderFulfilmentFacade` | Simple entry points over several services |
| **Builder** | `InvoiceBuilder`, `CheckoutPreviewBuilder` | Assemble complex immutable snapshots step by step |
| **Decorator** | `AuditingRepository`, `CachingCatalogueRepository`, `IdempotentHandler` | Add audit/caching/idempotency without touching the wrapped class |
| **Chain of Responsibility** | HTTP middleware (`requestId → auth → csrf → rateLimit → validate`) and `ReplacementEligibilityChain` | Ordered, composable checks |
| **Dependency Injection** | `Container` / composition root | Single wiring point; swap mocks in `mock` mode |

---

## 2. Layered architecture overview

```mermaid
classDiagram
    direction LR
    class Controller {
        <<abstract>>
        #validate(schema, input) T
        #respond(res, data) void
    }
    class ProductController
    class OrderController
    class AdminOrderController
    class WebhookController

    class Service {
        <<abstract>>
        #uow UnitOfWork
        #events OutboxEventBus
        #audit AuditService
    }
    class CatalogueService
    class CartService
    class CheckoutFacade
    class OrderService
    class PaymentService
    class ShippingService
    class InventoryService
    class NotificationService
    class ReplacementService

    class Repository~T~ {
        <<interface>>
        +findById(id) T
        +save(entity) T
        +list(query) Page~T~
    }
    class UnitOfWork {
        +run(work) T
    }
    class Database {
        <<singleton>>
    }
    class Container {
        +resolve(token) T
        +register(token, provider) void
    }

    Controller <|-- ProductController
    Controller <|-- OrderController
    Controller <|-- AdminOrderController
    Controller <|-- WebhookController
    Service <|-- CatalogueService
    Service <|-- CartService
    Service <|-- OrderService
    Service <|-- PaymentService
    Service <|-- ShippingService
    Service <|-- InventoryService
    Service <|-- NotificationService
    Service <|-- ReplacementService
    ProductController --> CatalogueService
    OrderController --> CheckoutFacade
    OrderController --> OrderService
    AdminOrderController --> OrderService
    AdminOrderController --> ShippingService
    WebhookController --> PaymentService
    CheckoutFacade --> CartService
    CheckoutFacade --> OrderService
    CheckoutFacade --> PaymentService
    OrderService --> InventoryService
    Service --> UnitOfWork
    UnitOfWork --> Database
    Repository~T~ ..> Database
    Container ..> Service : wires
    Container ..> Controller : wires
```

Request path: `Router → middleware chain → Controller → Service (in a UnitOfWork) → Repositories → Database`. Services publish events to the outbox inside the same transaction.

---

## 3. Singleton — database connection pool

One `Database` per process owns the pool. Repositories never create connections; they receive a `Queryable` (either the pool or the active transaction client) from the `UnitOfWork`.

```mermaid
classDiagram
    class Database {
        <<singleton>>
        -instance Database$
        -pool Pool
        -closed boolean
        -Database(config DbConfig)
        +getInstance() Database$
        +query(sql, params) QueryResult
        +acquire() PoolClient
        +withTransaction(work, options) T
        +healthCheck() boolean
        +close() void
    }
    class DbConfig {
        +connectionString string
        +minConnections int
        +maxConnections int
        +idleTimeoutMs int
        +statementTimeoutMs int
        +ssl boolean
    }
    class Queryable {
        <<interface>>
        +query(sql, params) QueryResult
    }
    class TransactionContext {
        -client PoolClient
        +query(sql, params) QueryResult
        +savepoint(name) void
    }
    class UnitOfWork {
        -db Database
        +run(work, options) T
        +current() Queryable
    }
    class BaseRepository~T~ {
        <<abstract>>
        #uow UnitOfWork
        #table string
        #db() Queryable
        #mapRow(row) T
    }
    class ProductRepository
    class OrderRepository
    class InventoryRepository {
        +lockLevel(productId) InventoryLevel
    }
    class StockLedgerRepository {
        +append(entry) LedgerEntry
    }
    class AuditingRepository~T~ {
        <<decorator>>
        -inner Repository~T~
        -audit AuditService
    }
    class AppConfig {
        <<singleton>>
        -instance AppConfig$
        +getInstance() AppConfig$
        +get(key) string
        +paymentProvider() string
        +shippingCarrier() string
    }
    class Logger {
        <<singleton>>
        -instance Logger$
        +getInstance() Logger$
        +info(msg, ctx) void
        +error(msg, err, ctx) void
    }

    Database *-- DbConfig
    Database ..> AppConfig : reads
    Queryable <|.. Database
    Queryable <|.. TransactionContext
    Database ..> TransactionContext : creates
    UnitOfWork --> Database
    UnitOfWork ..> TransactionContext : opens
    BaseRepository --> UnitOfWork
    BaseRepository <|-- ProductRepository
    BaseRepository <|-- OrderRepository
    BaseRepository <|-- InventoryRepository
    BaseRepository <|-- StockLedgerRepository
    AuditingRepository o-- BaseRepository : wraps
```

Rules
- **Lazy, thread-safe singleton**: `getInstance()` builds the pool on first use from `AppConfig`; the constructor is private. In Node there is one event loop per process, so a module-scoped instance is sufficient; with worker threads each worker gets its own pool (sized `max / workers`).
- **Pool sizing**: `min 2`, `max` from config (default 20); `statement_timeout` and `idle_in_transaction_session_timeout` are set per connection; connections are validated on checkout.
- **Transactions**: `UnitOfWork.run(work)` acquires one client, `BEGIN`, exposes it as `current()` to every repository during `work`, then `COMMIT` / `ROLLBACK` and always releases. Nested calls reuse the outer transaction (savepoints for partial rollback).
- **Isolation**: default `READ COMMITTED`; stock and sequence updates use `SELECT … FOR UPDATE`; invoice numbering uses a row-locked sequence.
- **Shutdown**: `SIGTERM → stop accepting requests → drain → Database.close()`.
- **Testing**: tests call `Database.__resetForTests(config)` (test-only) or inject a `Queryable` fake into repositories — the singleton is never imported directly by services, only by `UnitOfWork` and the composition root.

---

## 4. Factory — payments

`PaymentService` asks the factory for a `PaymentGateway` and only ever talks to the interface. Razorpay is the production adapter; `MockGateway` powers `mock` mode and tests; adding Stripe/PayU is one class + one registration.

```mermaid
classDiagram
    class PaymentGateway {
        <<interface>>
        +createOrder(req CreatePaymentOrder) GatewayOrder
        +verifySignature(payload) boolean
        +fetchPayment(providerPaymentId) GatewayPayment
        +capture(providerPaymentId, amountPaise) GatewayPayment
        +refund(providerPaymentId, amountPaise, reason) GatewayRefund
        +parseWebhook(rawBody, headers) GatewayEvent
    }
    class RazorpayGateway {
        -client RazorpayClient
        -keyId string
        -keySecret string
        -webhookSecret string
        +createOrder(req) GatewayOrder
        +verifySignature(payload) boolean
        +fetchPayment(id) GatewayPayment
        +capture(id, amount) GatewayPayment
        +refund(id, amount, reason) GatewayRefund
        +parseWebhook(rawBody, headers) GatewayEvent
        -mapError(err) PaymentError
    }
    class MockGateway {
        -store Map
        +createOrder(req) GatewayOrder
        +simulateCapture(orderId) void
    }
    class PaymentGatewayFactory {
        <<factory>>
        -registry Map
        +register(key, creator) void
        +create(key) PaymentGateway
        +createDefault() PaymentGateway
    }
    class PaymentService {
        -gateways PaymentGatewayFactory
        -payments PaymentRepository
        -orders OrderRepository
        +startPayment(order) PaymentSession
        +retryPayment(orderNumber) PaymentSession
        +verifyClientPayment(dto) Payment
        +handleCaptured(event) void
        +handleFailed(event) void
        +expireStalePayments() int
        +refund(order, amountPaise, reason) Refund
    }
    class PaymentRepository
    class Payment {
        +id string
        +status PaymentStatus
        +amountPaise int
        +markPaid(at) void
        +markFailed(code) void
        +expire() void
    }
    class PaymentStatusMachine {
        +canTransition(from, to) boolean
        +assert(from, to) void
    }
    class AppConfig {
        <<singleton>>
    }

    PaymentGateway <|.. RazorpayGateway
    PaymentGateway <|.. MockGateway
    PaymentGatewayFactory ..> PaymentGateway : creates
    PaymentGatewayFactory ..> RazorpayGateway
    PaymentGatewayFactory ..> MockGateway
    PaymentGatewayFactory --> AppConfig : provider key
    PaymentService --> PaymentGatewayFactory
    PaymentService --> PaymentRepository
    PaymentService --> PaymentStatusMachine
    PaymentRepository --> Payment
```

Factory behaviour
- `create(key)` looks up the registered creator (`"razorpay"`, `"mock"`); unknown key → `ConfigurationError` at boot (fail fast). Instances are cached (stateless adapters).
- Selection: `PAYMENT_PROVIDER` env/`AppConfig`; `mock` is refused when `NODE_ENV=production`.
- Secrets come from `AppConfig` (secret manager), never from callers.
- All amounts cross the interface in **paise**; the adapter converts to the provider's unit.
- Webhook verification is a gateway responsibility (`parseWebhook` verifies HMAC over the raw body and returns a normalized `GatewayEvent`), so `WebhookController` stays provider-agnostic.

---

## 5. Factory — messaging (email / WhatsApp / SMS)

Notifications are channel-agnostic: callers say *what* to send (a template + params) and the preference; the factory yields the right `NotificationChannel`, and each channel hides its provider.

```mermaid
classDiagram
    class NotificationChannel {
        <<interface>>
        +channel() ChannelType
        +send(message OutboundMessage) SendResult
        +supportsTemplate(template) boolean
        +parseReceipt(rawBody, headers) DeliveryReceipt
    }
    class EmailChannel {
        -provider EmailProvider
        -from string
        +send(message) SendResult
        +parseReceipt(rawBody, headers) DeliveryReceipt
    }
    class WhatsAppChannel {
        -client WhatsAppClient
        -templates TemplateRegistry
        +send(message) SendResult
        +parseReceipt(rawBody, headers) DeliveryReceipt
    }
    class SmsChannel {
        -client SmsClient
        +send(message) SendResult
    }
    class ConsoleChannel {
        +send(message) SendResult
    }
    class NotificationChannelFactory {
        <<factory>>
        -registry Map
        +register(type, creator) void
        +create(type) NotificationChannel
        +available() ChannelType[]
    }
    class ChannelSelector {
        <<strategy>>
        +select(customer, template) ChannelType[]
    }
    class PreferenceChannelSelector
    class TransactionalFallbackSelector
    class NotificationService {
        -factory NotificationChannelFactory
        -selector ChannelSelector
        -renderer TemplateRenderer
        -repo NotificationRepository
        -consent ConsentService
        +notifyCustomer(customerId, template, params) void
        +notifyStaff(staffId, template, params) void
        +sendOtp(recipient, code, channel) void
        +applyReceipt(provider, receipt) void
    }
    class TemplateRenderer {
        +render(template, params, channel) RenderedMessage
    }
    class NotificationRepository
    class ConsentService {
        +canSendMarketing(customerId, channel) boolean
        +isSuppressed(address) boolean
    }

    NotificationChannel <|.. EmailChannel
    NotificationChannel <|.. WhatsAppChannel
    NotificationChannel <|.. SmsChannel
    NotificationChannel <|.. ConsoleChannel
    NotificationChannelFactory ..> NotificationChannel : creates
    ChannelSelector <|.. PreferenceChannelSelector
    ChannelSelector <|.. TransactionalFallbackSelector
    NotificationService --> NotificationChannelFactory
    NotificationService --> ChannelSelector
    NotificationService --> TemplateRenderer
    NotificationService --> NotificationRepository
    NotificationService --> ConsentService
```

Behaviour
- **Selection (Strategy)**: `PreferenceChannelSelector` returns the customer's preferred channel (`whatsapp`/`email`); `TransactionalFallbackSelector` appends the other channel as fallback for transactional templates (OTP, order, shipping) when the first send fails. Marketing templates never fall back and require consent.
- **Idempotent sends**: a notification row (`status=queued`) is written in the business transaction; a worker sends via the channel and updates provider id/status. Retries are safe because the worker claims rows.
- **Receipts**: `POST /webhooks/notifications/{provider}` → `NotificationService.applyReceipt` updates `delivered/opened/clicked/bounced`; hard bounces call `ConsentService` to suppress the address.
- `ConsoleChannel` logs messages in dev/mock.

---

## 6. Factory — shipping

```mermaid
classDiagram
    class ShippingCarrier {
        <<interface>>
        +code() CarrierCode
        +checkServiceability(postalCode) Serviceability
        +quote(req ShipmentQuoteRequest) ShippingQuote
        +createShipment(req CreateShipmentRequest) CarrierShipment
        +getLabel(awb) LabelDocument
        +track(awb) TrackingEvent[]
        +cancelShipment(awb) void
        +parseWebhook(rawBody, headers) TrackingUpdate
    }
    class DtdcCarrier {
        -http DtdcHttpClient
        -apiKey string
        -customerCode string
        +createShipment(req) CarrierShipment
        +track(awb) TrackingEvent[]
        -mapStatus(code) ShipmentStatus
    }
    class ManualCarrier {
        +createShipment(req) CarrierShipment
        +track(awb) TrackingEvent[]
    }
    class MockCarrier {
        +createShipment(req) CarrierShipment
        +advance(awb) void
    }
    class ShippingCarrierFactory {
        <<factory>>
        -registry Map
        +register(code, creator) void
        +create(code) ShippingCarrier
        +forOrder(order) ShippingCarrier
    }
    class ShippingService {
        -carriers ShippingCarrierFactory
        -shipments ShipmentRepository
        -orders OrderService
        +checkServiceability(postalCode) Serviceability
        +calculateShipping(cart, address) int
        +createShipment(orderNumber, packages) Shipment
        +refreshTracking(shipmentId) Shipment
        +applyTrackingUpdate(update) void
        +markManually(shipmentId, status, note) Shipment
        +pollOpenShipments() int
    }
    class Shipment {
        +awb string
        +status ShipmentStatus
        +addEvent(event) boolean
    }
    class ShipmentStatusMachine {
        +assert(from, to) void
    }
    class TrackingStatusMapper {
        +toOrderEffect(status) OrderTransition
    }

    ShippingCarrier <|.. DtdcCarrier
    ShippingCarrier <|.. ManualCarrier
    ShippingCarrier <|.. MockCarrier
    ShippingCarrierFactory ..> ShippingCarrier : creates
    ShippingService --> ShippingCarrierFactory
    ShippingService --> ShipmentStatusMachine
    ShippingService --> TrackingStatusMapper
    ShippingService --> Shipment
```

Behaviour
- `forOrder` picks the carrier (v1: always DTDC; the seam exists for per-pincode/weight rules or a second courier).
- `ManualCarrier` supports the documented **carrier-outage fallback** (staff enters an AWB and marks delivered/RTO with a note).
- `applyTrackingUpdate` dedupes on `(awb, status, carrier_at)`, appends a `shipment_event`, and, via `TrackingStatusMapper`, asks `OrderService` to move `shipped → delivered` (state machine decides legality).
- The same interface serves **replacement shipments** (no payment, no invoice).

---

## 7. Factory — media storage (and other provider seams)

```mermaid
classDiagram
    class StorageProvider {
        <<interface>>
        +createUploadTarget(key, contentType, sizeBytes) UploadTarget
        +head(key) ObjectInfo
        +read(key) Stream
        +write(key, data, contentType) void
        +delete(key) void
        +publicUrl(key, variant) string
    }
    class S3Storage
    class LocalDiskStorage
    class StorageProviderFactory {
        <<factory>>
        +create(kind) StorageProvider
    }
    class MediaService {
        -storage StorageProvider
        -scanner ImageValidator
        -processor ImageProcessor
        +createUpload(purpose, contentType, size) UploadTarget
        +complete(uploadId) MediaAsset
        +purgeOrphans() int
    }
    class ImageValidator {
        +validate(bytes, declaredType) void
    }
    class ImageProcessor {
        +stripExif(bytes) bytes
        +variants(bytes) Variant[]
    }
    class AssistantProvider {
        <<interface>>
        +reply(context, userText) AssistantReply
    }
    class AssistantProviderFactory {
        <<factory>>
        +create(kind) AssistantProvider
    }

    StorageProvider <|.. S3Storage
    StorageProvider <|.. LocalDiskStorage
    StorageProviderFactory ..> StorageProvider : creates
    MediaService --> StorageProvider
    MediaService --> ImageValidator
    MediaService --> ImageProcessor
    AssistantProviderFactory ..> AssistantProvider : creates
```

The same factory shape is reused for any external provider (invoice PDF renderer, AI assistant model), so every integration has a mock for local development and tests.

---

## 8. Pricing, tax and invoicing (Strategy + Builder + Facade)

Money logic is server-side only. Tax and discount rules are strategies so GST rule changes or new promotion types do not touch checkout code.

```mermaid
classDiagram
    class CheckoutFacade {
        -cart CartService
        -pricing PricingEngine
        -orders OrderService
        -payments PaymentService
        -addresses AddressService
        +preview(customer, dto) CheckoutPreview
        +placeOrder(customer, dto, idempotencyKey) PlacedOrder
    }
    class PricingEngine {
        -discounts DiscountResolver
        -tax TaxStrategyFactory
        -shipping ShippingService
        +price(cart, address, gstin, coupon, offer) PricedCart
    }
    class DiscountStrategy {
        <<interface>>
        +apply(basePaise, rule) int
    }
    class PercentageDiscount
    class FixedAmountDiscount
    class DiscountResolver {
        +resolve(line, deals, coupon, offer) DiscountBreakdown
    }
    class TaxStrategy {
        <<interface>>
        +calculate(taxablePaise, ratePercent) TaxSplit
    }
    class IntraStateTax {
        +calculate(taxablePaise, rate) TaxSplit
    }
    class InterStateTax {
        +calculate(taxablePaise, rate) TaxSplit
    }
    class TaxStrategyFactory {
        <<factory>>
        +forSupply(sellerState, placeOfSupplyState) TaxStrategy
    }
    class CouponService {
        +validate(code, cart, customer) CouponValidation
        +redeem(coupon, order, customer) void
    }
    class CheckoutPreviewBuilder {
        +withLines(lines) CheckoutPreviewBuilder
        +withTax(split) CheckoutPreviewBuilder
        +withShipping(quote) CheckoutPreviewBuilder
        +build() CheckoutPreview
    }
    class InvoiceBuilder {
        +fromOrder(order) InvoiceBuilder
        +withSeller(snapshot) InvoiceBuilder
        +withBuyer(snapshot) InvoiceBuilder
        +withNumber(number) InvoiceBuilder
        +build() Invoice
    }
    class InvoiceService {
        -numbers InvoiceNumberSequence
        -invoices InvoiceRepository
        -renderer InvoiceRenderer
        +issueForOrder(orderId) Invoice
        +getPdf(orderNumber) bytes
    }
    class InvoiceNumberSequence {
        +next(financialYear) string
    }
    class GstReportService {
        +report(period, filters) GstReport
        +exportCsv(period, view) bytes
    }

    DiscountStrategy <|.. PercentageDiscount
    DiscountStrategy <|.. FixedAmountDiscount
    TaxStrategy <|.. IntraStateTax
    TaxStrategy <|.. InterStateTax
    TaxStrategyFactory ..> TaxStrategy : creates
    CheckoutFacade --> PricingEngine
    CheckoutFacade --> CheckoutPreviewBuilder
    PricingEngine --> DiscountResolver
    PricingEngine --> TaxStrategyFactory
    DiscountResolver --> DiscountStrategy
    DiscountResolver --> CouponService
    InvoiceService --> InvoiceBuilder
    InvoiceService --> InvoiceNumberSequence
    GstReportService ..> InvoiceService : reads invoices only
```

Rules
- `TaxStrategyFactory.forSupply` compares seller state code with the place-of-supply (shipping address state): same → `IntraStateTax` (CGST+SGST halves, rounding remainder to SGST), different → `InterStateTax` (IGST).
- Rounding is done **per line in paise**; totals are sums of rounded lines (so invoice lines always reconcile with the GST report).
- `CheckoutFacade.placeOrder` re-prices and compares with the preview token; mismatch → `price_changed`.
- `InvoiceBuilder` consumes only the **order snapshot**; `InvoiceService.issueForOrder` runs on `order.packed` and is idempotent (one invoice per order).
- `GstReportService` reads `invoices`/`invoice_lines` exclusively.

---

## 9. Order domain (State pattern + inventory)

```mermaid
classDiagram
    class Order {
        +id string
        +orderNumber string
        +status OrderStatus
        +paymentStatus PaymentStatus
        +lines OrderLine[]
        +totalPaise int
        +version int
        +allowedTransitions() OrderStatus[]
    }
    class OrderLine {
        +productId string
        +sku string
        +quantity int
        +unitPaise int
    }
    class OrderState {
        <<interface>>
        +name() OrderStatus
        +allowed() OrderStatus[]
        +onEnter(order, ctx) void
        +canCancel() boolean
    }
    class PlacedState
    class ProcessingState
    class PackedState
    class ShippedState
    class DeliveredState
    class CancelledState
    class OrderStateMachine {
        -states Map
        +transition(order, to, actor, note) Order
        +assertAllowed(from, to) void
    }
    class OrderService {
        -machine OrderStateMachine
        -orders OrderRepository
        -inventory InventoryService
        -invoices InvoiceService
        -payments PaymentService
        +create(draft) Order
        +transition(orderNumber, to, actor, note) Order
        +cancel(orderNumber, reason, actor) Order
        +onPaymentSucceeded(orderId) void
        +onDelivered(orderId) void
    }
    class OrderRepository
    class OrderEventRepository {
        +append(event) void
    }
    class InventoryService {
        -levels InventoryRepository
        -ledger StockLedgerRepository
        -alerts StockAlertService
        +reserve(lines, orderId) void
        +release(orderId) void
        +commit(orderId) void
        +adjust(productId, delta, reason, actor) LedgerEntry
        +receive(incomingId, quantity, actor) void
    }
    class StockAlertService {
        +evaluate(productId) void
        +markOrdered(alertId, incomingId) void
        +fulfil(productId) void
    }
    class ReservationSweeper {
        +releaseExpired() int
    }

    OrderState <|.. PlacedState
    OrderState <|.. ProcessingState
    OrderState <|.. PackedState
    OrderState <|.. ShippedState
    OrderState <|.. DeliveredState
    OrderState <|.. CancelledState
    OrderStateMachine o-- OrderState
    OrderStateMachine ..> Order : mutates
    Order *-- OrderLine
    OrderService --> OrderStateMachine
    OrderService --> OrderRepository
    OrderService --> OrderEventRepository
    OrderService --> InventoryService
    InventoryService --> StockAlertService
    ReservationSweeper --> InventoryService
```

State table (enforced by the states): `placed → processing | cancelled` · `processing → packed | cancelled` · `packed → shipped | cancelled` · `shipped → delivered` · `delivered`, `cancelled` terminal. There is no on-hold state. `processing` additionally requires `paymentStatus = paid` (a guard in `ProcessingState.onEnter`).

Side effects live in `onEnter` hooks and publish events (not direct calls): `PackedState` → `order.packed` (invoice issue), `CancelledState` → release reservation + refund when paid, `DeliveredState` → opens replacement/review windows.

The same State pattern is used for **ReplacementRequest** (`requested`, `information_needed`, `approved`, `rejected`, `stock_waiting`, `fulfilled`), **Payment**, **Shipment**, **StockAlert**, **Ticket** (`new → resolved`), **CartOffer**, and **StaffMember** (`invited → active ⇄ deactivated`) — each with its own small machine class.

---

## 10. Events and webhooks (Observer + Template Method)

```mermaid
classDiagram
    class DomainEvent {
        +id string
        +type string
        +version int
        +aggregateType string
        +aggregateId string
        +actor Actor
        +requestId string
        +occurredAt Date
        +data object
    }
    class OutboxEventBus {
        -outbox OutboxRepository
        -handlers Map
        +publish(event) void
        +subscribe(type, handler) void
        +dispatchPending(batch) int
    }
    class EventHandler {
        <<interface>>
        +handles() string[]
        +handle(event) void
    }
    class SendOrderNotificationHandler
    class IssueInvoiceHandler
    class ReleaseStockHandler
    class BackInStockHandler
    class SearchIndexHandler
    class KnowledgeStaleHandler
    class AnalyticsRollupHandler
    class OutboxRepository {
        +insert(event) void
        +claimPending(limit) DomainEvent[]
        +markPublished(id) void
        +markDead(id) void
    }

    class AbstractWebhookHandler {
        <<abstract>>
        +handle(req RawRequest) WebhookResult
        #verify(req) void
        #extractEventId(req) string
        #parse(req) ProviderEvent
        #process(event) void
        -dedupe(provider, eventId) boolean
    }
    class RazorpayWebhookHandler {
        -gateway PaymentGateway
        -payments PaymentService
        #verify(req) void
        #process(event) void
    }
    class DtdcWebhookHandler {
        -carrier ShippingCarrier
        -shipping ShippingService
        #verify(req) void
        #process(event) void
    }
    class NotificationWebhookHandler {
        -notifications NotificationService
        #verify(req) void
        #process(event) void
    }
    class WebhookInboxRepository {
        +insertIfNew(provider, eventId, payload) boolean
        +markProcessed(id) void
        +markFailed(id, error) void
    }
    class WebhookHandlerFactory {
        <<factory>>
        +forProvider(provider) AbstractWebhookHandler
    }
    class WebhookController {
        +receive(provider, req) Response
    }

    EventHandler <|.. SendOrderNotificationHandler
    EventHandler <|.. IssueInvoiceHandler
    EventHandler <|.. ReleaseStockHandler
    EventHandler <|.. BackInStockHandler
    EventHandler <|.. SearchIndexHandler
    EventHandler <|.. KnowledgeStaleHandler
    EventHandler <|.. AnalyticsRollupHandler
    OutboxEventBus --> OutboxRepository
    OutboxEventBus o-- EventHandler : notifies
    OutboxEventBus ..> DomainEvent
    AbstractWebhookHandler <|-- RazorpayWebhookHandler
    AbstractWebhookHandler <|-- DtdcWebhookHandler
    AbstractWebhookHandler <|-- NotificationWebhookHandler
    AbstractWebhookHandler --> WebhookInboxRepository
    WebhookController --> WebhookHandlerFactory
    WebhookHandlerFactory ..> AbstractWebhookHandler : creates
```

- **Outbox**: `publish` only inserts into `outbox_events` inside the caller's transaction. A worker (`dispatchPending`) claims rows with `FOR UPDATE SKIP LOCKED`, calls handlers, marks `published`; failures back off and end as `dead` (alerted). Handlers must be idempotent (dedupe on `event.id`).
- **Webhook template** `handle()`: `verify` (signature/secret, replay window) → `extractEventId` → `dedupe` via `insertIfNew` (unique `(provider, event_id)`; duplicate → `200`) → `parse` → respond `200` → `process` asynchronously. Subclasses implement only the provider-specific steps.
- Unknown event types are stored and acknowledged, never errored.

---

## 11. Authentication, authorization and audit

```mermaid
classDiagram
    class AuthService {
        -customers CustomerRepository
        -staff StaffRepository
        -sessions SessionService
        -otp OtpService
        -hasher PasswordHasher
        +registerCustomer(dto) OtpChallenge
        +verifyOtp(dto) Session
        +loginCustomer(dto) Session
        +loginStaff(dto) Session
        +completeProfile(customerId, dto) Customer
        +forgotPassword(email) void
        +resetPassword(token, password) void
        +setupStaff(token, password) Session
    }
    class SessionService {
        +create(subject, client, ip, ua) SessionTokens
        +resolve(token) Session
        +revoke(sessionId) void
        +revokeAll(subjectId) void
    }
    class OtpService {
        +issue(purpose, subject, channel) OtpChallenge
        +verify(challengeId, code) void
        +resend(challengeId) OtpChallenge
    }
    class PasswordHasher {
        <<interface>>
        +hash(plain) string
        +verify(plain, hash) boolean
    }
    class Argon2Hasher
    class LoginThrottle {
        +recordFailure(subject) void
        +isLocked(subject) boolean
        +reset(subject) void
    }
    class AuthMiddleware {
        +authenticate(realm) Handler
    }
    class CsrfMiddleware {
        +protect() Handler
    }
    class PermissionPolicy {
        <<interface>>
        +can(user, permission) boolean
    }
    class RolePermissionPolicy {
        -matrix Map
        +can(user, permission) boolean
        +permissionsFor(roles) string[]
    }
    class RequirePermission {
        +check(permission) Handler
    }
    class OwnershipGuard {
        +assertOwns(customerId, resource) void
    }
    class AuditService {
        +record(event AuditEntry) void
        +search(query) Page
    }
    class AuditInterceptor {
        +around(handler, meta) Handler
    }
    class AuditEntry {
        +actor StaffRef
        +module string
        +action string
        +entity EntityRef
        +before object
        +after object
        +outcome string
    }

    PasswordHasher <|.. Argon2Hasher
    PermissionPolicy <|.. RolePermissionPolicy
    AuthService --> SessionService
    AuthService --> OtpService
    AuthService --> PasswordHasher
    AuthService --> LoginThrottle
    AuthMiddleware --> SessionService
    RequirePermission --> PermissionPolicy
    AuditInterceptor --> AuditService
    AuditService ..> AuditEntry
```

- **Realms**: `AuthMiddleware.authenticate("customer" | "staff")` resolves the opaque token (hash lookup) and rejects cross-realm use. Mobile sends `Authorization: Bearer`, web uses the cookie plus `CsrfMiddleware`.
- **RBAC**: `RolePermissionPolicy` holds the role → permission matrix from the README; `RequirePermission("catalog.write")` is declared on each admin route. Default deny. Support has no `orders.*`; it receives only the minimized context inside ticket queries.
- **Ownership**: customer routes pass the session user to repositories (`WHERE customer_id = $1`); a miss returns `404`, not `403`.
- **Audit**: `AuditInterceptor` wraps every admin mutation; the entry (before/after diff, request id, IP) is written **in the same unit of work**, so a rolled-back change never leaves an audit row and a committed change never lacks one. Failed attempts are recorded with `outcome = failed` in a separate transaction.

---

## 12. Admin and storefront services (remaining aggregates)

```mermaid
classDiagram
    class CatalogueService {
        +search(filters) Page~ProductSummary~
        +getBySlug(slug) ProductDetail
        +facets(filters) Facets
    }
    class ProductAdminService {
        +create(dto) Product
        +update(id, dto, version) Product
        +startSale(id) Product
        +stopSale(id) Product
        +importPreview(file) ImportPreview
        +importCommit(previewId) ImportResult
    }
    class ProductReadinessChecker {
        +check(product) Readiness
    }
    class CsvProductImporter {
        +parse(file) Row[]
        +validate(rows) RowResult[]
    }
    class CategoryService
    class BrandService
    class StorefrontService {
        +getActive() StorefrontHome
        +saveDraft(type, content, version) Draft
        +requestApplyOtp(type, staff) OtpChallenge
        +apply(type, challenge, code, draftVersion) int
    }
    class PolicyService
    class CartService {
        +get(owner) Cart
        +addItem(owner, productId, qty) Cart
        +merge(guest, customer) Cart
        +applyCoupon(owner, code) Cart
    }
    class AbandonedCartService {
        +detect() int
        +previewOffer(id, dto) OfferPreview
        +makeOffer(id, dto, staff) CartOffer
        +retry(id) CartOffer
    }
    class DealService {
        +create(dto) Deal
        +activate(id) Deal
        +refreshStates() int
    }
    class CouponAdminService
    class BroadcastService {
        +preview(dto) BroadcastPreview
        +send(dto) Broadcast
        +dispatchDue() int
    }
    class ReplacementService {
        -eligibility ReplacementEligibilityChain
        +create(customer, dto) ReplacementRequest
        +requestInformation(ref, msg) ReplacementRequest
        +approve(ref, note) ReplacementRequest
        +reject(ref, reason) ReplacementRequest
        +fulfil(ref, packages) ReplacementRequest
        +resumeStockWaiting() int
    }
    class ReplacementEligibilityChain {
        +check(customer, orderLine) void
    }
    class ReviewService
    class QuoteService
    class SupportService {
        +createFromOrder(customer, order, dto) Ticket
        +createFromAssistant(conversation) Ticket
        +addNote(ref, staff, text) void
        +resolve(ref, staff, note) Ticket
    }
    class AssistantService {
        -provider AssistantProvider
        +reply(conversationId, text) AssistantMessage
        +handoff(conversationId) Ticket
    }
    class KnowledgeSyncService {
        +preview() SyncPreview
        +start(catalogueVersion) KnowledgeSyncJob
        +retry(jobId) KnowledgeSyncJob
    }
    class AnalyticsService {
        +overview(period) OverviewKpis
        +salesInsights(range) SalesInsights
    }
    class StaffService {
        +invite(dto) Staff
        +updateRoles(id, roles) Staff
        +deactivate(id) Staff
    }

    ProductAdminService --> ProductReadinessChecker
    ProductAdminService --> CsvProductImporter
    ProductAdminService --> CategoryService
    ReplacementService --> ReplacementEligibilityChain
    AbandonedCartService --> CartService
    AbandonedCartService --> NotificationService
    BroadcastService --> NotificationService
    SupportService --> AssistantService
    AssistantService --> CatalogueService
    KnowledgeSyncService --> CatalogueService
```

(`NotificationService` is defined in §5.) `ReplacementEligibilityChain` runs ordered checks — *owned by customer → delivered → inside window → no open request → evidence present for the reason* — and the first failing link throws a typed error that maps to the API error code.

---

## 13. Collaboration: place an order and pay

```mermaid
sequenceDiagram
    autonumber
    actor C as Customer
    participant OC as OrderController
    participant CF as CheckoutFacade
    participant PE as PricingEngine
    participant OS as OrderService
    participant INV as InventoryService
    participant UOW as UnitOfWork
    participant PS as PaymentService
    participant PF as PaymentGatewayFactory
    participant GW as RazorpayGateway
    participant BUS as OutboxEventBus
    participant WH as RazorpayWebhookHandler
    participant NS as NotificationService

    C->>OC: POST /orders (Idempotency-Key)
    OC->>CF: placeOrder(customer, dto, key)
    CF->>PE: price(cart, address, coupon)
    PE-->>CF: PricedCart (server totals)
    CF->>UOW: run(...)
    UOW->>OS: create(draft)
    OS->>INV: reserve(lines)
    INV-->>OS: reserved (ledger + level locked)
    OS->>BUS: publish(order.placed)
    UOW-->>CF: commit
    CF->>PS: startPayment(order)
    PS->>PF: createDefault()
    PF-->>PS: PaymentGateway
    PS->>GW: createOrder(amountPaise)
    GW-->>PS: providerOrderId
    PS-->>C: 201 order + PaymentSession
    C->>GW: pay in Razorpay Checkout
    GW-->>WH: webhook payment.captured (signed)
    WH->>WH: verify, dedupe, parse
    WH->>PS: handleCaptured(event)
    PS->>OS: onPaymentSucceeded(orderId)
    OS->>BUS: publish(payment.succeeded)
    BUS->>NS: handler sends confirmation (channel factory)
```

Key points: the order and stock reservation commit atomically; the gateway call happens **after** commit (a failure there leaves a `placed/pending` order that the retry endpoint or timeout sweeper resolves); payment truth arrives only through the signed webhook; side effects (email/WhatsApp, invoice) are event handlers, not inline calls.

---

## 14. Suggested module layout

```
src/
  main.ts                    process entry; graceful shutdown
  container.ts               composition root: builds singletons, factories, services
  config/                    AppConfig (singleton), env schema (zod)
  infra/
    db/                      Database (singleton), UnitOfWork, migrations
    logging/                 Logger (singleton)
    events/                  OutboxEventBus, OutboxRepository, handlers/
    http/                    middleware chain, error mapper, Controller base
    payments/                PaymentGateway, RazorpayGateway, MockGateway, PaymentGatewayFactory
    messaging/               NotificationChannel, Email/WhatsApp/Sms, NotificationChannelFactory
    shipping/                ShippingCarrier, DtdcCarrier, ManualCarrier, ShippingCarrierFactory
    storage/                 StorageProvider, S3Storage, StorageProviderFactory
  modules/
    auth/ catalogue/ inventory/ cart/ checkout/ orders/ payments/ shipping/
    invoicing/ replacements/ reviews/ marketing/ storefront/ support/
    assistant/ quotes/ staff/ analytics/ audit/ notifications/
      (each: controller, service, repository, state machine, dto, tests)
  webhooks/                  AbstractWebhookHandler + provider handlers
  jobs/                      scheduled jobs (see webhooks-and-events.md)
```

Dependency rule: `modules/*` may depend on `infra/*` **interfaces**, never on concrete provider classes; only `container.ts` imports concrete adapters. A lint rule (`no-restricted-imports`) enforces this.

## 15. Testing seams

| Seam | Production | Test / mock mode |
|---|---|---|
| `Database` | Postgres pool | Test container; transaction-per-test rollback |
| `PaymentGateway` | `RazorpayGateway` | `MockGateway` (`simulateCapture`) |
| `ShippingCarrier` | `DtdcCarrier` | `MockCarrier` (`advance`) |
| `NotificationChannel` | Email/WhatsApp providers | `ConsoleChannel` / in-memory outbox |
| `StorageProvider` | `S3Storage` | `LocalDiskStorage` |
| `Clock` (injected) | system time | fixed clock (OTP expiry, deal windows, payment timeout) |
| `IdGenerator` (injected) | ULID | deterministic sequence |

## 16. Open design decisions

1. **Framework**: NestJS (decorators + built-in DI) vs Fastify + a small container. The class design above works with both; NestJS maps `Container` to its module system.
2. **Event transport**: DB-polling outbox (v1, simple, transactional) vs a broker (SQS/Kafka) later — `OutboxEventBus` is the only class that changes.
3. **Background jobs**: in-process scheduler with advisory locks vs a queue (BullMQ/pg-boss). Jobs are written against a `JobRunner` interface to keep this open.
4. **ORM vs query builder**: repositories hide it; recommendation is a typed query builder (Kysely) to keep SQL explicit for the locking/ledger code.
