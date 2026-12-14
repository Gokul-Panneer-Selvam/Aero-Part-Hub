# Schemas

> **Read with README §1.5–§2.3.** Bodies shown in this file are the inner `data` payload: on the wire every answer is wrapped in the response envelope (`success`, `message`, `data`, `meta`, `error`). Error codes are UPPER_SNAKE_CASE, auth is a 15-minute JWT access token plus a rotating refresh token (no CSRF token, no session cookie), and file endpoints answer with a signed link instead of the file. `openapi.generated.json` is exact.

All amounts are integer **paise** (`…Paise`). Timestamps are UTC ISO‑8601. `?` marks an optional/nullable field. Customer and admin views of the same resource are shown separately where they differ — admin views are supersets and are only returned on `/admin/**`.

## Contents

[Common](#common) · [Identity](#identity) · [Catalogue](#catalogue) · [Storefront content](#storefront-content) · [Cart & checkout](#cart--checkout) · [Orders, payments, shipments, invoices](#orders-payments-shipments-invoices) · [Replacements & reviews](#replacements--reviews) · [Inventory](#inventory) · [Marketing](#marketing) · [Quotes, support, assistant](#quotes-support-assistant) · [Staff & audit](#staff--audit) · [Analytics & GST](#analytics--gst)

---

## Common

```jsonc
// Page
{ "limit": 25, "nextCursor": "…", "hasMore": true, "total": 48, "totalIsEstimate": false }

// Address (customer-owned) — orders store an immutable snapshot (OrderAddress)
{
  "id": "adr_01J…", "recipient": "Arjun Mehta", "phone": "+919876543210",
  "line1": "34/2, Indiranagar 2nd Stage", "line2": "", "city": "Bengaluru",
  "state": "Karnataka", "stateCode": "29", "postalCode": "560038",
  "type": "home",            // home | office | warehouse | other
  "isDefault": true
}

// MediaRef
{ "id": "med_01J…", "url": "https://cdn.aeroparthub.co/…/w800.webp", "alt": "…",
  "variants": { "thumb": "…", "w400": "…", "w800": "…", "w1600": "…" },
  "width": 1600, "height": 1200, "isPrimary": true, "sortOrder": 0 }
```

## Identity

```jsonc
// Session (returned by login / GET /auth/session)
{
  "realm": "customer",                       // customer | staff
  "accessToken": "…",                        // 15-minute JWT; send as Authorization: Bearer
  "refreshToken": "…",                       // native clients only (X-Client: mobile); web gets an HttpOnly cookie instead
  "tokenType": "Bearer", "expiresIn": 900,
  "expiresAt": "2026-11-15T10:42:00Z",
  "user": CustomerUser | StaffUser
}

// CustomerUser
{ "id": "usr_01J…", "fullName": "Arjun Mehta", "email": "arjun.m@example.in", "emailVerified": true,
  "phone": "+919876543210", "phoneVerified": true, "alternatePhone": "",
  "accountType": "b2c",                      // b2c | b2b (derived from GSTIN history)
  "gstin": null, "memberSince": "2024-01-12T00:00:00Z",
  "preferences": { "notificationChannel": "whatsapp" },   // whatsapp | email
  "avatarUrl": null }

// StaffUser  (never contains permissions the caller could edit)
{ "id": "stf_01J…", "fullName": "Kavya Nair", "email": "kavya@aeroparthub.co",
  "roles": ["owner_admin"],                  // owner_admin | inventory_manager | order_manager | support
  "permissions": ["dashboard.read", "…"],    // effective set, informational only — server never trusts it back
  "permissions": ["…"] }

// OtpChallenge
{ "challengeId": "otc_01J…", "channel": "email", "maskedRecipient": "a***@example.in",
  "expiresAt": "…", "resendAvailableAt": "…" }
```

## Catalogue

```jsonc
// ProductSummary — list/card view (public)
{
  "id": "prd_01J…", "slug": "voltedge-4s-1500mah-lipo-battery", "sku": "VE-4S-1500",
  "name": "VoltEdge 4S 1500mAh LiPo Battery",
  "brand": { "id": "brd_01J…", "name": "VoltEdge" },
  "category": { "id": "cat_01J…", "name": "Batteries", "slug": "batteries",
                "path": ["Batteries", "LiPo Batteries", "FPV"] },
  "primaryImage": MediaRef,
  "price": Price,
  "rating": { "average": 4.7, "count": 86 },
  "availability": Availability,
  "badges": ["best_seller", "deal"],          // best_seller | pre_order | deal | new
  "specHighlights": [ { "key": "capacity", "label": "Capacity", "value": "1500mAh" } ]   // first 3
}

// Price  (tax-inclusion policy is open — §11.6 — so the flag is explicit)
{
  "sellingPaise": 249000,                     // what the customer pays per unit
  "mrpPaise": 299000,                         // omitted if no strike-through
  "discountPercent": 17,
  "taxInclusive": true,
  "gstRatePercent": 18,
  "activeDeal": { "dealId": "dl_01J…", "name": "Battery week", "endsAt": "…" }   // optional
}

// Availability — derived from inventory, never stored
{ "state": "low_stock",                       // in_stock | low_stock | out_of_stock | pre_order
  "available": 3, "expectedAvailableOn": null }

// ProductDetail = ProductSummary +
{
  "description": "…", "useCase": "…", "modelNumber": "…", "mpn": "…",
  "images": [MediaRef], "specs": [ SpecValue ],
  "complianceNotes": "Check current DGCA guidance…",
  "hsn": "8507", "replacementWindowDays": 7,
  "taxBreakdown": {                            // computed server-side for display ("where it can be calculated")
    "basePaise": 211017, "gstTotalPaise": 37983,
    "intraState": { "cgstPaise": 18992, "sgstPaise": 18991 },
    "interState": { "igstPaise": 37983 }
  },
  "relatedProductIds": ["prd_…"],
  "bulkPriceTiers": [ { "minQuantity": 10, "discountType": "percentage", "value": 5 } ],
  "canonicalUrl": "https://aeroparthub.co/products/voltedge-4s-1500mah-lipo-battery"
}

SpecValue = { "key": "motor_kv", "label": "Motor KV", "value": "1750KV", "numeric": 1750, "unit": "KV" }

// ProductAdmin = ProductDetail +
{ "publication": "draft",                      // draft | on_sale | stopped
  "costPaise": 180000,                         // only with catalog.write + cost permission
  "bestSeller": true, "preOrder": false, "preOrderExpectedOn": null,
  "inventory": { "onHand": 6, "reserved": 1, "available": 5, "threshold": 8 },
  "readiness": { "canStartSale": false, "missing": ["images", "hsn"] },
  "version": 7, "createdBy": StaffRef, "updatedBy": StaffRef, "updatedAt": "…" }

// Category (tree node)
{ "id": "cat_…", "name": "Batteries", "slug": "batteries", "image": MediaRef, "sortOrder": 3,
  "enabled": true, "parentId": null, "children": [Category],
  "specFields": [ { "key": "capacity", "label": "Capacity", "unit": "mAh", "required": true,
                    "filterable": true, "sortOrder": 0 } ] }

// Brand
{ "id": "brd_…", "name": "VoltEdge", "enabled": true, "productCount": 12, "updatedAt": "…" }

// Facets (returned by GET /products?include=facets)
{ "categories": [ { "value": "Batteries", "count": 12 } ],
  "brands": [ { "id": "brd_…", "name": "VoltEdge", "count": 8 } ],
  "availability": [ { "value": "in_stock", "count": 30 } ],
  "price": { "minPaise": 49000, "maxPaise": 1899000 },
  "specs": [ { "key": "capacity", "label": "Capacity", "type": "numeric", "unit": "mAh", "min": 1300, "max": 3000 },
             { "key": "connector", "label": "Connector", "type": "enum",
               "options": [ { "value": "XT60", "count": 9 } ] } ] }

// Review
{ "id": "rev_…", "author": { "displayName": "Arjun M.", "initials": "AM" }, "rating": 5,
  "title": "…", "body": "…", "verifiedPurchase": true, "createdAt": "…",
  "media": [ { "id": "med_…", "type": "image", "url": "…", "alt": "…" } ] }
```

## Storefront content

```jsonc
// HeroCard
{ "id": "hrc_…", "eyebrow": "Innovation takes flight", "headline": "Explore. Discover.", "accent": "Innovate.",
  "description": "…", "ctaLabel": "Shop the collection",
  "destination": { "type": "category", "value": "all" },     // all | deals | category | product | url
  "image": MediaRef, "cardTemplate": "overlay", "enabled": true, "sortOrder": 0 }

// HeroConfig
{ "sectionTemplate": "classic", "cards": [HeroCard] }

// HomeCategoryTile
{ "id": "hct_…", "categoryId": "cat_…", "label": "Brushless Motors", "image": MediaRef,
  "destination": { "type": "category", "value": "brushless-motors" }, "enabled": true, "sortOrder": 0 }

// StorefrontHome  (GET /storefront/home — one call for the home page)
{ "version": 12,
  "hero": HeroConfig, "categories": [HomeCategoryTile],
  "todaysDeal": { "deal": DealPublic, "product": ProductSummary } | null,
  "weekDeals": [ { "deal": DealPublic, "product": ProductSummary } ],
  "benefits": [ { "icon": "truck", "title": "Fast Dispatch", "text": "…" } ] }

DealPublic = { "id": "dl_…", "name": "…", "placement": "todays_deal", "discountType": "percentage",
               "value": 17, "endsAt": "…" }

// NavigationCategory  (GET /storefront/navigation)
{ "name": "Batteries", "slug": "batteries", "imageKey": "battery",
  "subcategories": [ { "group": "LiPo Batteries", "label": "FPV", "slug": "lipo-batteries-fpv" } ] }

// Policy
{ "key": "shipping", "title": "Shipping policy", "summary": "…", "points": ["…"],
  "version": 4, "publishedAt": "…" }
```

## Cart & checkout

```jsonc
// Cart
{
  "id": "crt_…", "items": [ CartLine ], "coupon": { "code": "BUILD10", "applied": true } | null,
  "totals": CartTotals, "warnings": [ { "lineId": "cli_…", "code": "low_stock", "message": "Only 3 left", "available": 3 } ],
  "updatedAt": "…"
}
CartLine = { "id": "cli_…", "product": ProductSummary, "quantity": 2,
             "unitPaise": 249000, "linePaise": 498000, "maxQuantity": 34 }
CartTotals = { "itemCount": 3, "subtotalPaise": 747000, "discountPaise": 74700,
               "shippingPaise": 0, "taxPaise": 121122, "totalPaise": 793422, "freeShippingRemainingPaise": 0 }

// CheckoutPreview (POST /checkout/preview) — authoritative, server calculated
{
  "lines": [ { "productId": "prd_…", "sku": "…", "name": "…", "quantity": 1,
               "unitPaise": 249000, "discountPaise": 0, "taxablePaise": 211017,
               "gstRatePercent": 18, "cgstPaise": 18992, "sgstPaise": 18991, "igstPaise": 0, "linePaise": 249000 } ],
  "supply": "intra_state",                        // intra_state | inter_state (from place-of-supply rules)
  "subtotalPaise": 249000, "discountPaise": 0, "shippingPaise": 0, "taxPaise": 37983, "totalPaise": 249000,
  "shipping": { "carrier": "dtdc", "serviceable": true, "etaDays": { "min": 3, "max": 6 } },
  "b2b": false, "warnings": [ … ], "expiresAt": "…"    // preview token validity
}

// Serviceability (POST /checkout/serviceability)
{ "postalCode": "560038", "serviceable": true, "city": "Bengaluru", "state": "Karnataka",
  "etaDays": { "min": 3, "max": 6 }, "shippingPaise": 0 }
```

## Orders, payments, shipments, invoices

```jsonc
// OrderSummary (list)
{ "id": "ord_…", "orderNumber": "ZP-240831", "status": "shipped", "paymentStatus": "paid",
  "placedAt": "…", "totalPaise": 2148000, "itemCount": 2, "b2b": false,
  "thumbnail": MediaRef, "headline": "AeroForge X5 FPV Racing Drone + 1 more",
  "tracking": { "carrier": "dtdc", "awb": "D12374820", "status": "in_transit" } | null }

// OrderDetail (customer view)
{
  ...OrderSummary,
  "lines": [ { "id": "orl_…", "productId": "prd_…", "sku": "…", "name": "…", "specSnapshot": [SpecValue],
               "image": MediaRef, "quantity": 1, "unitPaise": 1899000, "linePaise": 1899000,
               "canReview": true, "reviewId": null, "canRequestReplacement": true,
               "replacementDeadline": "2026-11-21T00:00:00Z" } ],
  "totals": { "subtotalPaise": …, "discountPaise": …, "shippingPaise": …, "taxPaise": …, "totalPaise": … },
  "shippingAddress": OrderAddress, "billingAddress": OrderAddress,
  "gstin": null, "payment": { "id": "pay_…", "method": "upi", "status": "paid", "paidAt": "…", "totalPaise": … },
  "shipments": [ Shipment ], "timeline": [ { "status": "placed", "at": "…", "note": "" } ],
  "invoice": { "number": "ZP/2026-27/000412", "issuedAt": "…", "downloadUrl": "/api/v1/me/orders/ZP-240831/invoice" } | null,
  "replacementRequests": [ ReplacementRequest ], "supportTicketRef": "TKT-2081" | null
}

// OrderAdmin = OrderDetail +
{ "customer": { "id": "usr_…", "fullName": "…", "email": "…", "phone": "…", "type": "b2c" },
  "payments": [ Payment ], "events": [ OrderEvent ], "allowedTransitions": ["packed", "cancelled"],
  "channel": "web", "version": 4 }

OrderEvent = { "id": "ore_…", "from": "processing", "to": "packed", "actor": StaffRef | "system", "note": "", "at": "…" }

// Payment
{ "id": "pay_…", "orderId": "ord_…", "provider": "razorpay", "providerOrderId": "order_Nx…",
  "providerPaymentId": "pay_Nx…", "amountPaise": 2148000, "currency": "INR",
  "status": "pending",                          // created | pending | paid | failed | expired
  "method": "upi", "failureCode": null, "attempt": 2, "retryUntil": "…", "createdAt": "…" }

// PaymentSession (POST /orders/{id}/payments) — what the client needs to open Razorpay Checkout
{ "paymentId": "pay_…", "provider": "razorpay", "keyId": "rzp_live_…", "providerOrderId": "order_Nx…",
  "amountPaise": 2148000, "currency": "INR", "prefill": { "name": "…", "email": "…", "contact": "…" } }

// Shipment
{ "id": "shp_…", "orderId": "ord_…", "carrier": "dtdc", "awb": "D12374820", "trackingUrl": "…",
  "status": "in_transit", "labelUrl": "…" /* admin only */, "packages": [ { "weightGrams": 800, "lines": [ { "orderLineId": "orl_…", "quantity": 1 } ] } ],
  "events": [ { "id": "she_…", "status": "picked_up", "location": "Bengaluru", "at": "…" } ],
  "estimatedDeliveryOn": "2026-11-18" }

// Invoice  (immutable after issue)
{ "number": "…", "orderId": "ord_…", "issuedAt": "…",
  "seller": { "name": "…", "gstin": "…", "address": OrderAddress },
  "buyer": { "name": "…", "gstin": "…", "address": OrderAddress, "placeOfSupplyStateCode": "29" },
  "supply": "intra_state",
  "lines": [ { "description": "…", "hsn": "8507", "quantity": 1, "taxablePaise": …, "gstRatePercent": 18,
               "cgstPaise": …, "sgstPaise": …, "igstPaise": 0, "totalPaise": … } ],
  "totals": { "taxablePaise": …, "cgstPaise": …, "sgstPaise": …, "igstPaise": …, "grandTotalPaise": … },
  "documentUrl": "…" }
```

## Replacements & reviews

```jsonc
// ReplacementRequest
{
  "id": "rpl_…", "reference": "RR-483920", "orderNumber": "ZP-240831", "orderLineId": "orl_…",
  "productName": "…", "reason": "damaged_on_arrival",     // damaged_on_arrival | product_fault | wrong_item | other_eligible
  "description": "…", "media": [ { "id": "med_…", "type": "image", "url": "…" } ],
  "status": "requested", "customerMessage": null,           // customer-facing note from staff
  "replacementOrderNumber": "ZP-R-483920" | null,
  "submittedAt": "…", "decidedAt": null
}
// ReplacementAdmin = ReplacementRequest + { "internalNote": "…", "reviewedBy": StaffRef, "customer": {…}, "originalOrder": OrderSummary, "invoiceNumber": "…" }

// ReviewEligibility  (GET /me/reviews/eligible)
{ "orderNumber": "ZP-240811", "orderLineId": "orl_…", "product": ProductSummary, "deliveredAt": "…" }
```

## Inventory

```jsonc
// InventoryItem
{ "productId": "prd_…", "sku": "VE-6S-2200", "name": "…", "onHand": 3, "reserved": 0, "available": 3,
  "threshold": 6, "state": "low_stock", "openAlertId": "alr_…" | null, "incomingQuantity": 20, "version": 5 }

// LedgerEntry (immutable)
{ "id": "led_…", "productId": "prd_…", "type": "receipt",   // receipt | reservation | reservation_release | adjustment | replacement_dispatch | correction
  "delta": 20, "balanceAfter": 23, "reference": { "type": "incoming_purchase", "id": "inp_…" },
  "reason": "", "actor": StaffRef | "system", "at": "…" }

// IncomingPurchase
{ "id": "inp_…", "reference": "PO-1042", "productId": "prd_…", "sku": "…", "quantityOrdered": 20,
  "expectedArrivalOn": "2026-11-20", "status": "ordered",    // ordered | received | cancelled
  "alertId": "alr_…" | null, "receivedAt": null, "receivedBy": null, "supplier": "VoltEdge Distribution" }

// StockAlert
{ "id": "alr_…", "productId": "prd_…", "state": "action_needed", "thresholdSnapshot": 6, "availableSnapshot": 3,
  "incomingPurchaseId": null, "openedAt": "…", "fulfilledAt": null }

// DemandRow
{ "productId": "prd_…", "sku": "…", "available": 3, "salesVelocityPerDay": 1.8, "wishlistCount": 47,
  "preOrderVolume": 18, "daysOfCover": 2, "reorderSuggestion": 40 }
```

## Marketing

```jsonc
// Deal
{ "id": "dl_…", "name": "Today’s Deal · FPV racer", "placement": "todays_deal",   // todays_deal | week_deal | other
  "productId": "prd_…", "sku": "AF-X5-01", "discountType": "percentage",          // percentage | amount
  "value": 17, "startsAt": "…", "endsAt": "…", "state": "active",                 // scheduled | active | expired | inactive
  "createdBy": StaffRef, "updatedAt": "…", "version": 2 }

// Coupon
{ "id": "cpn_…", "code": "BUILD10", "discountType": "percentage", "value": 10, "minOrderPaise": 200000,
  "usageLimit": 500, "perCustomerLimit": 1, "usedCount": 128, "expiresOn": "2026-12-31",
  "eligibility": { "categoryIds": [], "productIds": [] }, "active": true, "version": 3 }

// CouponValidation  (POST /cart/coupon)
{ "valid": true, "code": "BUILD10", "discountPaise": 74700, "message": "10% off applied" }

// AbandonedCart
{ "id": "acr_…", "cartId": "crt_…", "state": "abandoned",                     // abandoned | offered | recovered | expired
  "customer": { "id": "usr_…", "name": "Priya Kulkarni", "email": "…" },
  "items": [ { "productId": "prd_…", "name": "…", "quantity": 2 } ], "valuePaise": 498000,
  "firstAbandonedAt": "…", "lastActivityAt": "…", "offer": CartOffer | null }

// CartOffer
{ "id": "cof_…", "abandonedCartId": "acr_…", "discountType": "percentage", "value": 10,
  "discountPaise": 49800, "discountedTotalPaise": 448200, "expiresAt": "…", "state": "sent",   // queued | sent | failed | expired | redeemed
  "notification": { "channel": "email", "status": "delivered", "sentAt": "…", "openedAt": null, "clickedAt": null, "error": null },
  "createdBy": StaffRef }

// BroadcastPreview / Broadcast
{ "id": "bcs_…", "channels": ["email"], "audience": { "type": "all_customers", "filters": {} },
  "audienceSize": 4, "subject": "…", "message": "…", "state": "sent",    // draft | scheduled | sending | sent | failed
  "scheduledFor": null, "sentAt": "…", "metrics": { "sent": 4, "delivered": 4, "opened": 2, "clicked": 1, "failed": 0 } }
```

## Quotes, support, assistant

```jsonc
// QuoteRequest (public create body) — response adds id/reference/status
{ "company": "Skybound Robotics LLP", "contactName": "Nikhil Rao", "phone": "+919845022148",
  "email": "nikhil@skybound.in", "gstin": "27AARCS1384J1Z8",
  "productId": "prd_…" | null, "customBuild": false, "quantity": 24,
  "timeline": "within_1_month",                // within_2_weeks | within_1_month | within_3_months | flexible
  "deliveryLocation": "Indiranagar, Bengaluru · Karnataka", "notes": "…" }

// QuoteAdmin
{ "id": "bqt_…", "reference": "BQ-1048", "status": "new",      // new | quoted | closed
  ...QuoteRequest, "productName": "…", "createdAt": "…",
  "response": { "unitPricePaise": 1599000, "quantity": 24, "validUntil": "2026-12-05", "terms": "…",
                "respondedBy": StaffRef, "respondedAt": "…" } | null }

// Ticket (list)
{ "id": "tkt_…", "reference": "TKT-2081", "status": "new", "category": "order",
  "customer": { "name": "Arjun Mehta" }, "orderNumber": "ZP-240831", "issue": "Battery connector compatibility",
  "createdAt": "…", "assignedTo": StaffRef | null }
// TicketDetail (Support/Owner) — read-only context, minimized PII
{ ...Ticket, "customer": { "name": "…", "email": "…", "phone": "…" },
  "orderContext": { "orderNumber": "…", "status": "shipped", "paymentStatus": "paid", "placedAt": "…",
                    "lines": [ { "name": "…", "quantity": 1 } ], "totalPaise": … },
  "transcript": [ { "role": "customer|assistant", "text": "…", "at": "…", "productIds": ["prd_…"] } ],
  "internalNotes": [ { "id": "tkn_…", "text": "…", "by": StaffRef, "at": "…" } ],
  "resolution": { "note": "…", "resolvedBy": StaffRef, "resolvedAt": "…" } | null }

// AssistantMessage (response)
{ "id": "msg_…", "role": "assistant", "text": "Here are the closest matches…",
  "products": [ ProductSummary ],              // 1–3, validated, saleable, with canonical links
  "ticketRef": null | "TKT-2084" }              // set when the assistant escalated
```

## Staff & audit

```jsonc
// StaffMember (admin view)
{ "id": "stf_…", "fullName": "Dev Shah", "email": "dev@aeroparthub.co", "roles": ["inventory_manager", "order_manager"],
  "state": "active",                            // invited | active | deactivated
  "invitedBy": StaffRef, "invitedAt": "…", "passwordSetAt": "…", "lastActiveAt": "…", "version": 2 }

StaffRef = { "id": "stf_…", "name": "Kavya Nair", "email": "kavya@aeroparthub.co" }

// AuditEvent (append-only)
{ "id": "aud_…", "at": "…", "actor": StaffRef, "roleAtTime": ["owner_admin"], "module": "inventory",
  "action": "stock.adjusted", "entity": { "type": "product", "id": "prd_…", "reference": "VE-6S-2200" },
  "outcome": "success",                         // success | failed
  "before": { "onHand": 3 }, "after": { "onHand": 13 }, "requestId": "req_…", "ip": "203.0.113.4", "device": "…" }
```

## Analytics & GST

```jsonc
// OverviewKpis (GET /admin/analytics/overview) — each KPI vs the equivalent previous period
{ "period": { "from": "…", "to": "…" }, "previous": { "from": "…", "to": "…" },
  "revenue":   { "valuePaise": 18432000, "previousPaise": 16340000, "deltaPercent": 12.8, "link": "/admin/orders?…" },
  "orders":    { "value": 47, "previous": 43, "deltaPercent": 9.3 },
  "newCustomers": { "value": 23, "previous": 21, "deltaPercent": 9.5 },
  "lowStock":  { "value": 8, "link": "/admin/inventory?state=low_stock" },
  "pendingOrders": { "value": 12, "link": "/admin/orders?status=placed,processing" } }

// SalesInsights (GET /admin/analytics/sales-insights)
{ "range": { "from": "…", "to": "…" },
  "topProducts":      [ { "productId": "prd_…", "name": "…", "units": 184 } ],
  "stockVsSold":      [ { "productId": "prd_…", "name": "…", "available": 6, "unitsSold": 46 } ],
  "replacementRate":  [ { "productId": "prd_…", "name": "…", "replacementUnits": 2, "unitsSold": 46, "ratePercent": 4.3 },
                        { "productId": "prd_…", "name": "…", "replacementUnits": 0, "unitsSold": 0, "ratePercent": null } ],   // null = N/A, never 0
  "unitsByCategory":  [ { "categoryId": "cat_…", "name": "Batteries", "units": 312 } ],
  "unitsByBrand":     [ { "brandId": "brd_…", "name": "VoltEdge", "units": 280 } ] }

// GstReport (GET /admin/gst-reports) — from issued invoice lines only
{ "period": { "type": "month", "from": "2026-10-01", "to": "2026-10-31" },
  "filters": { "customerType": "all", "hsn": null, "ratePercent": null },
  "totals": { "taxablePaise": …, "cgstPaise": …, "sgstPaise": …, "igstPaise": …, "invoiceTotalPaise": …, "invoiceCount": 118 },
  "byInvoice": [ { "invoiceNumber": "…", "orderNumber": "…", "date": "…", "customer": "…", "gstin": null,
                   "taxablePaise": …, "cgstPaise": …, "sgstPaise": …, "igstPaise": …, "totalPaise": … } ],
  "byHsn": [ { "hsn": "8507", "ratePercent": 18, "taxablePaise": …, "cgstPaise": …, "sgstPaise": …, "igstPaise": … } ],
  "reconciliation": { "matchesInvoiceLines": true, "differencePaise": 0 } }

// StorefrontDraft
{ "type": "hero", "version": 5, "content": HeroConfig | [HomeCategoryTile],
  "editedBy": StaffRef, "updatedAt": "…", "activeVersion": 12, "differsFromActive": true }

// KnowledgeSyncPreview
{ "catalogueVersion": 481, "counts": { "new": 3, "updated": 5, "removed": 1 },
  "items": [ { "productId": "prd_…", "sku": "…", "name": "…", "change": "updated", "changedFields": ["description", "specs.capacity"] } ] }

// KnowledgeSyncJob
{ "id": "ksj_…", "status": "running", "requestedBy": StaffRef, "startedAt": "…", "finishedAt": null,
  "catalogueVersion": 481, "counts": { "indexed": 120, "failed": 0, "total": 232 }, "error": null }
```
