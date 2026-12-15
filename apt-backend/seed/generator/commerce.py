"""Order domain: coupons and the full order history (lines, payments, invoices, shipments, stock reservations, replacements,
verified reviews).

Money is never computed here by hand: lines go through the same `price_cart`, coupon arithmetic and rate card as checkout, and
invoices are built by `InvoiceService`. Rows are inserted directly (the services stamp "now" and send mail, so they cannot
write history). `plan_orders` is a pure function of the configuration, so it can be run once to total up stock and ratings and
again to write the rows.
"""
from __future__ import annotations

import bisect
import itertools
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace

from config import Settings
from clients.shipping_client import chargeable_weight_grams
from clients.storage_client import asset_url
from modules.checkout.checkout_pricing_service import PriceLineIn, amount_discount, percentage_discount, price_cart
from modules.order.order_invoice_service import IST, InvoiceService, financial_year
from schemas import catalogue_schema as cs, commerce_schema as co, order_schema as os_
from schemas.auth_schema import Notification
from schemas.payment_schema import Payment, PaymentEvent

from seed.generator.accounts import Accounts, CustomerRec
from seed.generator.catalogue import Catalogue, ProductRec, spec_snapshot
from seed.generator.config import SeedConfig, sid
from seed.generator.people_fixtures import RATING_WEIGHTS, REVIEW_TEXT

CARRIER = "courier"
INVOICE_PREFIX = "SD"  # its own series: generated invoices never touch the real counter or its numbers
ORDER_NUMBER_BASE, REPLACEMENT_ORDER_BASE, REFERENCE_BASE = 900_000, 800_000, 900_000  # far above the application's sequences


# ───────────── coupons ─────────────
@dataclass
class CouponDef:
    id: str
    code: str
    discount_type: str
    value: int
    max_discount: int | None = None
    min_order: int = 0
    usage_limit: int | None = None
    per_customer: int | None = None
    starts_on: date | None = None
    expires_on: date | None = None
    active: bool = True
    target: tuple[str, str, str] | None = None  # (category|product, id, category path)
    random_use: bool = True

    def valid_on(self, day: date) -> bool:
        return self.active and (not self.starts_on or day >= self.starts_on) and (not self.expires_on or day <= self.expires_on)


def coupons(cfg: SeedConfig, cat: Catalogue) -> list[CouponDef]:
    today, start = cfg.reference_date, cfg.window_start.date()
    later = today + timedelta(days=90)
    top_path = cat.subs[0].path[: cat.subs[0].path.rstrip("/").rfind("/") + 1]
    top_id = top_path.rstrip("/").rsplit("/", 1)[-1]
    product = next(p for p in cat.products if p.publication == "on_sale" and not p.pre_order and p.role == "normal")

    def make(code: str, kind: str, value: int, **kw) -> CouponDef:
        kw.setdefault("starts_on", start)
        kw.setdefault("expires_on", later)
        return CouponDef(sid("coupon", code), code, kind, value, **kw)

    fixed = [
        make("SDWELCOME10", "percentage", 10, max_discount=50_000, per_customer=1),
        make("SDFLAT250", "amount", 25_000, min_order=200_000),
        make("SDEXPIRED15", "percentage", 15, expires_on=today - timedelta(days=60)),
        make("SDFUTURE20", "percentage", 20, starts_on=today + timedelta(days=30), expires_on=later + timedelta(days=30), random_use=False),
        make("SDLIMIT1", "amount", 10_000, usage_limit=1, random_use=False),  # used up by one generated order
        make("SDBIGORDER", "percentage", 12, min_order=5_000_000, max_discount=1_000_000),
        make("SDPAUSED", "percentage", 25, active=False, random_use=False),
        make("SDCATEGORY5", "percentage", 5, target=("category", top_id, top_path)),
        make("SDPRODUCT100", "amount", 10_000, target=("product", product.id, "")),
    ]
    out = fixed[: cfg.profile.coupons]
    for i in range(len(out), cfg.profile.coupons):
        r = cfg.rng(f"coupon:{i}")
        begins = start + timedelta(days=r.randrange(0, 300))
        ends = begins + timedelta(days=r.randrange(20, 200))
        if r.random() < 0.5:
            out.append(make(f"SDSAVE{i:03d}", "percentage", r.choice((5, 8, 10)), max_discount=r.choice((20_000, 40_000, 80_000)), min_order=r.choice((0, 100_000)), starts_on=begins, expires_on=ends))
        else:
            out.append(make(f"SDOFF{i:03d}", "amount", r.choice((5_000, 10_000, 20_000)), min_order=r.choice((100_000, 300_000)), usage_limit=r.choice((None, 500)), starts_on=begins, expires_on=ends))
    return out


def coupon_rows(cfg: SeedConfig, defs: list[CouponDef], used: dict[str, int], staff_id: str):
    for c in defs:
        yield co.Coupon, {"id": c.id, "code": c.code, "discount_type": c.discount_type, "value": Decimal(c.value), "max_discount_paise": c.max_discount, "min_order_paise": c.min_order,
                          "usage_limit": c.usage_limit, "per_customer_limit": c.per_customer, "used_count": used.get(c.id, 0), "starts_on": c.starts_on, "expires_on": c.expires_on,
                          "active": c.active, "created_by": staff_id, "created_at": cfg.window_start, "updated_at": cfg.window_start}
        if c.target:
            yield co.CouponEligibility, {"coupon_id": c.id, "target_type": c.target[0], "target_id": c.target[1]}


# ───────────── order history ─────────────
@dataclass
class Scenario:
    name: str
    status: str = ""  # empty = decided by the order's age
    payment: str = ""  # none | failed | pending (only for unpaid orders)
    age_days: float = 0
    replacement: str = ""
    coupon: str = ""
    cancel: str = ""  # timeout | customer | staff
    review_reason: str | None = None


EDGES = (
    Scenario("pending_no_attempt", "placed", "none", 0.012),
    Scenario("pending_after_failure", "placed", "failed", 0.015),
    Scenario("pending_at_gateway", "placed", "pending", 0.009),
    Scenario("paid_awaiting_processing", "paid", age_days=0.2),
    Scenario("processing", "processing", age_days=1.1),
    Scenario("packed", "packed", age_days=1.7),
    Scenario("shipped", "shipped", age_days=3),
    Scenario("replacement_requested", "delivered", age_days=5, replacement="requested"),
    Scenario("replacement_approved", "delivered", age_days=7, replacement="approved"),
    Scenario("replacement_fulfilled", "delivered", age_days=15, replacement="fulfilled"),
    Scenario("cancelled_unpaid_timeout", "cancelled", age_days=9, cancel="timeout"),
    Scenario("cancelled_by_customer", "cancelled", age_days=10, cancel="customer"),
    Scenario("cancelled_paid_refunded_at_gateway", "cancelled", age_days=11, cancel="staff", review_reason="refunded_at_provider"),
    Scenario("multi_line_bulk", "delivered", age_days=13),
    Scenario("coupon_limit_reached", "delivered", age_days=20, coupon="SDLIMIT1"),
)
REPLACEMENT_STATES = ("requested", "information_needed", "approved", "fulfilled", "rejected")


@dataclass
class Totals:
    """What the order history implies for rows outside it."""

    moves: dict[int, list] = field(default_factory=lambda: defaultdict(list))  # product -> [(at, delta, type, actor, note)]
    reserved: dict[int, int] = field(default_factory=lambda: defaultdict(int))
    sold_30d: dict[int, int] = field(default_factory=lambda: defaultdict(int))
    ratings: dict[int, list] = field(default_factory=lambda: defaultdict(lambda: [0, 0]))  # published (sum, count)
    coupon_uses: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    verified_reviews: int = 0
    scenarios: dict[str, str] = field(default_factory=dict)  # edge name -> order number


@dataclass
class Context:
    cfg: SeedConfig
    settings: Settings
    cat: Catalogue
    accounts: Accounts
    coupons: list[CouponDef]
    carrier: object  # rate card used by checkout
    volumetric_divisor: int


class _Picker:
    """Weighted choice in O(log n)."""

    def __init__(self, items: list, weights: list[float]) -> None:
        self.items, self.cum = items, list(itertools.accumulate(weights))

    def pick(self, r):
        return self.items[bisect.bisect_left(self.cum, r.random() * self.cum[-1])]


class _SnapshotRepo:
    """Gives InvoiceService the lines and buyer of an order that is still in memory."""

    def __init__(self, lines: list[dict], customer: CustomerRec) -> None:
        self._lines = [SimpleNamespace(**line) for line in lines]
        self._customer = SimpleNamespace(full_name=customer.name, email=customer.email)

    def lines(self, _order_id):
        return self._lines

    def get_customer(self, _customer_id):
        return self._customer


def _schedule(cfg: SeedConfig) -> list[tuple[datetime, Scenario]]:
    total = cfg.profile.orders
    edges = EDGES[:total]
    out = [(cfg.now - timedelta(days=s.age_days), s) for s in edges]
    regular = total - len(edges)
    r = cfg.rng("order-times")
    for _ in range(regular):
        age = 365 * (1 - r.random() ** 0.75)  # business grows: recent days are busier
        out.append((cfg.now - timedelta(days=max(age, 0.05)), Scenario("regular")))
    return sorted(out, key=lambda pair: pair[0])


def _regular_outcome(r, age_days: float) -> Scenario:
    x = r.random()
    if age_days < 0.5:
        return Scenario("regular", "paid") if x < 0.7 else Scenario("regular", "placed", r.choice(("none", "failed")))
    if age_days < 3:
        return Scenario("regular", "processing" if x < 0.6 else "packed")
    if age_days < 7:
        return Scenario("regular", "shipped" if x < 0.55 else ("delivered" if x < 0.85 else "packed"))
    if x < 0.92:
        return Scenario("regular", "delivered", replacement=r.choice(REPLACEMENT_STATES) if r.random() < 0.03 else "")
    if x < 0.93:
        return Scenario("regular", "shipped")  # stuck in transit
    return Scenario("regular", "cancelled", cancel="timeout" if x < 0.965 else ("customer" if x < 0.985 else "staff"))


def plan_orders(ctx: Context, totals: Totals):
    """Yields (table class, row) for every order in the order they were placed, accumulating `totals` as it goes."""
    cfg, settings, cat = ctx.cfg, ctx.settings, ctx.cat
    buyers = [c for c in ctx.accounts.customers if c.order_weight > 0 and c.addresses]
    buyer_picker = _Picker(buyers, [c.order_weight for c in buyers])
    sellable = [p for p in cat.products if p.publication in ("on_sale", "stopped") and not p.pre_order]
    rank = cfg.rng("popularity")
    product_picker = _Picker(sellable, [1 / (1 + rank.randrange(len(sellable))) ** 0.6 for _ in sellable])
    preorder = next((p for p in cat.products if p.pre_order), None)
    reviews_cap = cfg.profile.reviews * 6 // 10
    coupon_by_code = {c.code: c for c in ctx.coupons}
    open_coupons = [c for c in ctx.coupons if c.random_use]
    per_customer: dict[tuple[str, str], int] = defaultdict(int)
    invoices: dict[str, int] = defaultdict(int)
    order_staff, order_staff_name = ctx.accounts.staff_of("order_manager")
    staff = ("staff", order_staff, order_staff_name)
    replacements = 0

    for n, (placed, sc) in enumerate(_schedule(cfg)):
        r = cfg.rng(f"order:{n}")
        edge = sc.name
        if edge == "regular":
            sc = _regular_outcome(r, (cfg.now - placed).total_seconds() / 86400)
        oid, number = sid("order", n), f"ZP-{ORDER_NUMBER_BASE + n}"
        if edge != "regular":
            totals.scenarios[edge] = number
        customer = buyer_picker.pick(r)
        live = [a for a in customer.addresses if a.deleted_at is None]
        ship = live[0] if r.random() < 0.8 else r.choice(live)
        business = customer.account_type == "b2b"

        # ── what was bought ──
        if edge == "multi_line_bulk":
            count = min(6, len(sellable))
        else:
            count = r.choices((1, 2, 3, 4), (60, 24, 11, 5))[0]
        picked: dict[int, ProductRec] = {}
        while len(picked) < count and len(picked) < len(sellable):
            p = product_picker.pick(r)
            if p.publication == "stopped" and (cfg.now - placed).days < 90:
                continue
            picked[p.index] = p
        goods = list(picked.values())
        if preorder and sc.status in ("paid", "processing"):
            goods.append(preorder)
        cheapest = min(goods, key=lambda p: p.price)
        lines_in = []
        for k, p in enumerate(goods):
            passive = p.sub.family.icon in ("resistor", "capacitor", "inductor", "diode", "connector")
            qty = r.randint(1, 20) if passive else r.choices((1, 2, 3), (86, 10, 4))[0]
            if edge == "multi_line_bulk" and p is cheapest:
                qty = settings.max_quantity_per_line
            if p.pre_order:
                qty = 1
            if business and p.role == "bulk_tiers":
                qty = min(qty, 9)  # stays below the first price tier, so the list price applies
            lines_in.append((sid("order_line", n, k), p, qty))

        # ── coupon (same eligibility rules and arithmetic as checkout) ──
        subtotal = sum(p.price * q for _, p, q in lines_in)
        day = placed.astimezone(IST).date()
        coupon, discount, eligible = None, 0, set()
        candidates = [coupon_by_code[sc.coupon]] if sc.coupon in coupon_by_code else []
        if not sc.coupon and open_coupons and r.random() < 0.18:
            candidates = r.sample(open_coupons, min(3, len(open_coupons)))
        for c in candidates:
            if not c.valid_on(day) or subtotal < c.min_order:
                continue
            if (c.usage_limit is not None and totals.coupon_uses[c.id] >= c.usage_limit) or (c.per_customer is not None and per_customer[(c.id, customer.id)] >= c.per_customer):
                continue
            keys = {lid for lid, p, _q in lines_in if not c.target or (c.target[0] == "product" and p.id == c.target[1]) or (c.target[0] == "category" and p.sub.path.startswith(c.target[2]))}
            amount = sum(p.price * q for lid, p, q in lines_in if lid in keys)
            if amount <= 0:
                continue
            coupon, eligible = c, keys
            discount = percentage_discount(amount, c.value, c.max_discount) if c.discount_type == "percentage" else amount_discount(amount, c.value)
            break

        # ── totals ──
        weight = sum(chargeable_weight_grams(p.weight or settings.default_weight_grams, *(p.dims or (None, None, None)), ctx.volumetric_divisor) * q for _, p, q in lines_in)
        quote = ctx.carrier.quote(weight_grams=weight, postal_code=ship.postal_code, subtotal_paise=subtotal - discount)
        intra = ship.state_code == settings.seller_state_code
        priced = price_cart(
            [PriceLineIn(lid, q, p.price, float(p.gst), lid in eligible) for lid, p, q in lines_in], discount_paise=discount, intra_state=intra,
            inclusive=settings.tax_inclusive_prices, shipping_paise=quote.paise, shipping_gst_percent=settings.shipping_gst_rate_percent,
        )

        # ── timeline ──
        paid = sc.status in ("paid", "processing", "packed", "shipped", "delivered") or sc.cancel == "staff"
        path = {"placed": [], "paid": ["paid"], "processing": ["paid", "processing"], "packed": ["paid", "processing", "packed"], "shipped": ["paid", "processing", "packed", "shipped"],
                "delivered": ["paid", "processing", "packed", "shipped", "delivered"], "cancelled": (["paid"] if paid else []) + ["cancelled"]}[sc.status]
        hours = {"paid": lambda: r.uniform(0.03, 0.3), "processing": lambda: r.uniform(1, 12), "packed": lambda: r.uniform(1, 8), "shipped": lambda: r.uniform(2, 14), "delivered": lambda: r.uniform(24, 90),
                 "cancelled": lambda: {"timeout": (settings.payment_window_minutes + settings.payment_grace_minutes + 1) / 60, "customer": r.uniform(0.05, 0.4), "staff": r.uniform(2, 20)}[sc.cancel]}
        steps = [hours[name]() for name in path]
        room = (cfg.now - timedelta(minutes=1) - placed).total_seconds() / 3600
        squeeze = min(1.0, room / sum(steps)) if steps else 1.0
        at: dict[str, datetime] = {"placed": placed}
        clock = placed
        for name, length in zip(path, steps):
            clock += timedelta(hours=length * squeeze)
            at[name] = clock

        status = "placed" if sc.status == "paid" else sc.status
        payment_status = "paid" if paid else ("expired" if sc.status == "cancelled" else "pending")
        reason = {"timeout": "payment_timeout", "customer": "Ordered by mistake", "staff": "Cancelled at the customer's request"}.get(sc.cancel)
        order = {
            "id": oid, "order_number": number, "customer_id": customer.id, "kind": "sale", "replaces_order_id": None, "status": status, "payment_status": payment_status,
            "supply_type": "intra_state" if priced.intra_state else "inter_state", "shipping_address": ship.snapshot(), "billing_address": live[0].snapshot(),
            "gstin": customer.gstin, "is_b2b": bool(customer.gstin), "has_preorder": any(p.pre_order for _, p, _q in lines_in),
            "subtotal_paise": priced.subtotal_paise, "discount_paise": priced.discount_paise, "shipping_paise": priced.shipping_paise, "shipping_taxable_paise": priced.shipping_taxable_paise,
            "taxable_paise": priced.taxable_paise, "cgst_paise": priced.cgst_paise, "sgst_paise": priced.sgst_paise, "igst_paise": priced.igst_paise, "tax_paise": priced.tax_paise,
            "total_paise": priced.total_paise, "coupon_id": coupon.id if coupon else None, "coupon_code": coupon.code if coupon else None, "offer_id": None, "notes": "",
            "channel": r.choices(("web", "android", "ios"), (70, 20, 10))[0], "idempotency_key": f"seed-order-{n}", "request_hash": f"seed-order-{n}",
            "payment_deadline": placed + timedelta(minutes=settings.payment_window_minutes), "cancel_reason": reason, "placed_at": placed,
            "paid_at": at.get("paid"), "delivered_at": at.get("delivered"), "cancelled_at": at.get("cancelled"), "version": 1 + len(path),
        }
        yield co.Order, order

        by_key = {line.key: line for line in priced.lines}
        line_rows = []
        for lid, p, q in lines_in:
            pl = by_key[lid]
            row = {
                "id": lid, "order_id": oid, "product_id": p.id, "sku": p.sku, "name": p.name, "image_url": asset_url(p.primary_image), "spec_snapshot": spec_snapshot(p), "hsn": p.hsn,
                "gst_rate_percent": Decimal(p.gst), "quantity": q, "unit_paise": p.price, "discount_paise": pl.discount_paise, "taxable_paise": pl.taxable_paise, "cgst_paise": pl.cgst_paise,
                "sgst_paise": pl.sgst_paise, "igst_paise": pl.igst_paise, "line_paise": pl.line_paise, "pre_order": p.pre_order, "expected_on": p.expected_on,
                "weight_grams": p.weight or settings.default_weight_grams, "replacement_window_days": 7,
            }
            line_rows.append(row)
            yield co.OrderLine, row

        # timeline events
        previous = None
        actor_of = {"placed": ("customer", customer.id, customer.name), "processing": staff, "packed": staff, "shipped": staff, "delivered": ("system", None, None),
                    "cancelled": {"customer": ("customer", customer.id, customer.name), "staff": staff}.get(sc.cancel, ("system", None, None))}
        for step, name in enumerate(["placed", *[s for s in path if s != "paid"]]):
            kind, actor_id, actor_name = actor_of[name]
            yield os_.OrderEvent, {"id": sid("order_event", n, step), "order_id": oid, "from_status": previous, "to_status": name, "actor_type": kind, "actor_id": actor_id,
                                   "actor_name": actor_name, "note": reason if name == "cancelled" else "", "at": at[name]}
            previous = name

        # payment attempts
        def payment(attempt: int, state: str, when: datetime, **extra):
            pid = sid("payment", n, attempt)
            return {"id": pid, "order_id": oid, "provider": "mock", "provider_order_id": sid("order", "gateway", n, attempt), "provider_payment_id": None if state == "created" else sid("payment", "gateway", n, attempt),
                    "amount_paise": priced.total_paise, "currency": "INR", "status": state, "method": None, "failure_code": None, "failure_message": None, "attempt": attempt,
                    "review_reason": None, "created_at": when, "updated_at": when, "paid_at": None, **extra}

        failed = dict(failure_code="BAD_REQUEST_ERROR", failure_message="The bank declined the payment (sample).")
        method = r.choices(("upi", "card", "netbanking", "wallet"), (55, 25, 12, 8))[0]
        attempts = []
        if paid:
            first = 1
            if r.random() < 0.08:
                attempts.append(payment(1, "failed", placed + timedelta(seconds=20), method=method, **failed))
                first = 2
            attempts.append(payment(first, "paid", at["paid"] - timedelta(seconds=30), method=method, paid_at=at["paid"], review_reason=sc.review_reason))
        elif sc.payment == "failed" or (sc.cancel == "timeout" and r.random() < 0.5):
            attempts.append(payment(1, "failed", placed + timedelta(seconds=40), method=method, **failed))
        elif sc.payment == "pending":
            attempts.append(payment(1, "pending", placed + timedelta(seconds=40), method=method))
        for row in attempts:
            yield Payment, row
            if row["status"] in ("paid", "failed"):
                event = "payment.captured" if row["status"] == "paid" else "payment.failed"
                yield PaymentEvent, {"id": sid("payment_event", n, row["attempt"]), "provider": "mock", "event_id": sid("payment_event", "gateway", n, row["attempt"]), "event_type": event, "payment_id": row["id"],
                                     "payload": {"event": event, "payment": {"amount": priced.total_paise, "currency": "INR", "status": row["status"], "method": row["method"]}},
                                     "result": row["status"], "received_at": row["paid_at"] or row["created_at"]}

        # shipment and tracking
        def shipment(order_id: str, key: object, shipped: datetime, delivered: datetime | None):
            shid = sid("shipment", key)
            status_now = "delivered" if delivered else "in_transit"
            yield os_.Shipment, {"id": shid, "order_id": order_id, "kind": "forward", "carrier": CARRIER, "awb": f"SDAWB-{key}", "tracking_url": None, "status": status_now,
                                 "packages": [{"weightGrams": weight, "lengthCm": None, "widthCm": None, "heightCm": None}], "created_by": order_staff, "created_at": shipped}
            gap = ((delivered or cfg.now) - shipped) / 3
            stops = [("shipped", shipped, "Bengaluru hub"), ("in_transit", shipped + gap, "Transit hub")]
            if delivered:
                stops += [("out_for_delivery", shipped + 2 * gap, ship.city), ("delivered", delivered, ship.city)]
            for j, (state, when, place) in enumerate(stops):
                yield os_.ShipmentEvent, {"id": sid("shipment_event", key, j), "shipment_id": shid, "status": state, "location": place, "note": "", "source": "manual" if j == 0 else "carrier",
                                          "source_event_id": sid("shipment_event", "carrier", key, j), "occurred_at": when, "recorded_at": when}

        if "shipped" in at:
            yield from shipment(oid, n, at["shipped"], at.get("delivered"))

        issue_at = settings.invoice_issue_at
        if paid and sc.status != "cancelled" and issue_at in at:
            issued = at[issue_at]
            year = financial_year(issued)
            invoices[year] += 1
            invoice_number = f"{INVOICE_PREFIX}/{year}/{invoices[year]:06d}"
            service = InvoiceService(None)
            service.repo = _SnapshotRepo(line_rows, customer)
            yield os_.Invoice, {"id": sid("invoice", n), "number": invoice_number, "order_id": oid, "financial_year": year, "total_paise": priced.total_paise,
                                "snapshot": service._snapshot(SimpleNamespace(**order), invoice_number, issued), "issued_at": issued}

        # stock
        wants: dict[int, int] = defaultdict(int)
        for _lid, p, q in lines_in:
            if not (p.pre_order and "packed" not in at):
                wants[p.index] += q
        for k, (index, q) in enumerate(wants.items()):
            state = "dispatched" if "shipped" in at else "released" if sc.status == "cancelled" else "committed" if paid else "held"
            yield co.StockReservation, {"id": sid("reservation", n, k), "order_id": oid, "product_id": cat.products[index].id, "quantity": q, "state": state,
                                        "expires_at": order["payment_deadline"], "created_at": placed}
            if state == "dispatched":
                totals.moves[index].append((at["shipped"], -q, "dispatch", order_staff, number))
            elif state in ("held", "committed"):
                totals.reserved[index] += q
        if paid and sc.status != "cancelled" and at["paid"] >= cfg.now - timedelta(days=30):
            for _lid, p, q in lines_in:
                totals.sold_30d[p.index] += q

        if coupon:
            cancelled = at.get("cancelled")
            yield co.CouponRedemption, {"id": sid("redemption", n), "coupon_id": coupon.id, "customer_id": customer.id, "order_id": oid, "discount_paise": priced.discount_paise,
                                        "released_at": cancelled, "redeemed_at": placed}
            if not cancelled:
                totals.coupon_uses[coupon.id] += 1
                per_customer[(coupon.id, customer.id)] += 1

        # the e-mails this history would have produced, already marked sent so the dispatcher never picks them up
        for template, moment in (("order_confirmed", "paid"), ("order_shipped", "shipped"), ("order_cancelled", "cancelled")):
            if moment in at:
                yield Notification, {"id": sid("notification", n, template), "template": template, "channel": "email", "recipient": customer.email,
                                     "params": {"name": customer.name, "orderNumber": number, "total": f"Rs. {priced.total_paise / 100:,.2f}"}, "status": "sent", "attempts": 1,
                                     "category": "transactional", "customer_id": customer.id, "created_at": at[moment], "sent_at": at[moment]}

        # verified reviews of delivered lines
        if status == "delivered":
            for line, (_lid, p, _q) in zip(line_rows, lines_in):
                if p.role in ("no_reviews", "draft") or totals.verified_reviews >= reviews_cap or r.random() > 0.55:
                    continue
                written = at["delivered"] + timedelta(hours=r.uniform(2, 300))
                if written >= cfg.now:
                    written = at["delivered"] + (cfg.now - at["delivered"]) / 2
                totals.verified_reviews += 1
                yield cs.Review, _review(r, totals, p, sid("review", "verified", line["id"]), written, customer.id, line["id"], customer.name)

        # replacement request, and the zero-value order that fulfils it
        if not sc.replacement or "delivered" not in at:
            continue
        line, (_lid, product, _q) = line_rows[0], lines_in[0]
        replacements += 1
        rid, state = sid("replacement", n), sc.replacement
        requested = at["delivered"] + min(timedelta(days=1), (cfg.now - at["delivered"]) / 2)
        decided = requested + min(timedelta(hours=20), (cfg.now - requested) / 2)
        history = [{"status": "requested", "at": requested.isoformat(), "actor": "customer", "message": ""}]
        message = {"information_needed": "Please tell us which connector is loose.", "rejected": "This is outside the replacement terms.", "approved": "Your replacement is approved.", "fulfilled": "Your replacement is on its way."}.get(state, "")
        replacement_order = sid("order", "replacement", n) if state in ("approved", "fulfilled") else None
        if state != "requested":
            history.append({"status": "approved" if state == "fulfilled" else state, "at": decided.isoformat(), "actor": "staff", "message": message})
        if replacement_order:
            new_number = f"ZP-{REPLACEMENT_ORDER_BASE + n}"
            shipped_at = decided + (cfg.now - decided) / 3 if state == "fulfilled" else None
            yield co.Order, {
                **order, "id": replacement_order, "order_number": new_number, "kind": "replacement", "replaces_order_id": oid, "status": "shipped" if shipped_at else "processing",
                "payment_status": "not_required", "subtotal_paise": 0, "discount_paise": 0, "shipping_paise": 0, "shipping_taxable_paise": 0, "taxable_paise": 0, "cgst_paise": 0,
                "sgst_paise": 0, "igst_paise": 0, "tax_paise": 0, "total_paise": 0, "coupon_id": None, "coupon_code": None, "has_preorder": False, "channel": "admin",
                "idempotency_key": f"repl:{rid}:{replacement_order}", "request_hash": f"repl:{rid}:{replacement_order}", "payment_deadline": decided, "placed_at": decided,
                "paid_at": None, "delivered_at": None, "cancelled_at": None, "cancel_reason": None, "version": 4 if shipped_at else 1,
            }
            yield co.OrderLine, {**line, "id": sid("order_line", "replacement", n), "order_id": replacement_order, "quantity": 1, "unit_paise": 0, "discount_paise": 0, "taxable_paise": 0,
                                 "cgst_paise": 0, "sgst_paise": 0, "igst_paise": 0, "line_paise": 0, "pre_order": False, "expected_on": None}
            steps_done = [("processing", decided)] + ([("packed", decided + (shipped_at - decided) / 2), ("shipped", shipped_at)] if shipped_at else [])
            before = None
            for step, (name, when) in enumerate(steps_done):
                yield os_.OrderEvent, {"id": sid("order_event", "replacement", n, step), "order_id": replacement_order, "from_status": before, "to_status": name, "actor_type": "staff",
                                       "actor_id": order_staff, "actor_name": order_staff_name, "note": f"Replacement RPL-{REFERENCE_BASE + n}" if step == 0 else "", "at": when}
                before = name
            yield co.StockReservation, {"id": sid("reservation", "replacement", n), "order_id": replacement_order, "product_id": product.id, "quantity": 1,
                                        "state": "dispatched" if shipped_at else "committed", "expires_at": decided, "created_at": decided}
            if shipped_at:
                totals.moves[product.index].append((shipped_at, -1, "replacement_dispatch", order_staff, new_number))
                yield from shipment(replacement_order, f"r{n}", shipped_at, None)
            else:
                totals.reserved[product.index] += 1
        yield os_.ReplacementRequest, {
            "id": rid, "reference": f"RPL-{REFERENCE_BASE + n}", "order_id": oid, "order_line_id": line["id"], "customer_id": customer.id, "quantity": 1,
            "reason": "wrong_item" if n % 2 else "other_eligible", "description": "The item received does not match what was ordered (sample request).", "status": state,
            "customer_message": message, "internal_note": "", "history": history, "replacement_order_id": replacement_order,
            "reviewed_by": order_staff if state != "requested" else None, "decided_at": decided if state in ("approved", "fulfilled", "rejected") else None, "created_at": requested,
        }


def _review(r, totals: Totals, product: ProductRec, review_id: str, written: datetime, customer_id: str | None, line_id: str | None, author: str) -> dict:
    stars = r.choices((1, 2, 3, 4, 5), RATING_WEIGHTS)[0]
    title, body = r.choice(REVIEW_TEXT[stars])
    status = r.choices(("published", "pending", "rejected"), (90, 6, 4))[0]
    if status == "published":
        entry = totals.ratings[product.index]
        entry[0] += stars
        entry[1] += 1
    return {"id": review_id, "product_id": product.id, "customer_id": customer_id, "order_line_id": line_id, "author_name": author, "rating": stars, "title": title, "body": body,
            "verified_purchase": line_id is not None, "status": status, "created_at": written, "published_at": written if status == "published" else None}


def unverified_reviews(ctx: Context, totals: Totals):
    """The rest of the review target: reviews without a purchase behind them (no customer, not marked verified)."""
    cfg = ctx.cfg
    reviewable = [p for p in ctx.cat.products if p.publication == "on_sale" and p.role not in ("no_reviews", "many_reviews") and not p.pre_order]
    popular = next((p for p in ctx.cat.products if p.role == "many_reviews"), None)
    remaining = cfg.profile.reviews - totals.verified_reviews
    heavy = min(remaining // 5, 300) if popular else 0
    names = [c.name.split()[0] for c in ctx.accounts.customers]
    for i in range(remaining):
        r = cfg.rng(f"review:{i}")
        product = popular if i < heavy else r.choice(reviewable)
        written = cfg.window_start + (cfg.now - cfg.window_start) * r.random()
        yield cs.Review, _review(r, totals, product, sid("review", i), written, None, None, f"{r.choice(names)} {chr(65 + r.randrange(26))}.")
