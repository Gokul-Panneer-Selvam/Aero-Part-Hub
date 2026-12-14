"""Server-owned shopping cart (FR-030, FR-036, FR-033) for guests (opaque token) and customers.

Money is never taken from the client: every view re-reads current price, deal and stock. Quantities are capped to what can be
sold (stock, or the pre-order limit) and the cap is reported as a warning (“Only X left in stock”).
"""
from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from config import AppConfig
from utils.id_util import new_id
from schemas.commerce_schema import Cart, CartItem, CartOffer
from modules.b2b.b2b_service import is_business, price_line, tiers_by_product
from modules.catalogue import catalogue_repo as q
from modules.catalogue.catalogue_service import CatalogueService
from modules.checkout.checkout_dto import CartOut
from modules.checkout.checkout_coupon_service import CartLineFacts, CouponOutcome, CouponService, normalise_code
from modules.checkout.checkout_pricing_service import amount_discount, percentage_discount
from modules.checkout.checkout_repo import CheckoutRepo
from clients.shipping_client import ShippingSettingsService
from modules.checkout.checkout_exceptions import CartEmpty, CartLineNotFound, OfferApplied, OutOfStock
from utils.exceptions import ProductNotFound
from utils.exceptions import AppException


def _now() -> datetime:
    return datetime.now(timezone.utc)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@dataclass
class LineView:
    item: CartItem
    row: dict | None  # None => product is no longer sold
    quantity: int
    max_quantity: int
    unit_paise: int
    pre_order: bool
    expected_on: Any = None
    tier: dict | None = None  # bulk price tier applied to this line (FR-076)

    @property
    def amount_paise(self) -> int:
        return self.unit_paise * self.quantity if self.row else 0


@dataclass
class Computation:
    cart: Cart
    lines: list[LineView]
    warnings: list[dict] = field(default_factory=list)
    coupon: CouponOutcome | None = None
    offer: CartOffer | None = None
    discount_paise: int = 0
    eligible_keys: set[str] = field(default_factory=set)

    @property
    def active_lines(self) -> list[LineView]:
        return [l for l in self.lines if l.row]

    @property
    def subtotal_paise(self) -> int:
        return sum(l.amount_paise for l in self.active_lines)


def max_sellable(row: dict) -> tuple[int, bool]:
    """(max quantity for one line, is_pre_order)."""
    cfg = AppConfig.get()
    if row["availability_state"] == "pre_order":
        return min(cfg.preorder_max_quantity, cfg.max_quantity_per_line), True
    return min(max(row["available"], 0), cfg.max_quantity_per_line), False


class CartService:
    def __init__(self, session: Session) -> None:
        self.s = session
        self.repo = CheckoutRepo(session)
        self.catalogue = CatalogueService(session)
        self.coupons = CouponService(session)

    # ── ownership ────────────────────────────────────────────────────────────
    def find(self, *, customer_id: str | None = None, guest_token: str | None = None) -> Cart | None:
        if customer_id:
            return self.repo.active_cart_of_customer(customer_id)
        if guest_token:
            return self.repo.active_cart_by_guest(token_hash(guest_token))
        return None

    def get_or_create(self, *, customer_id: str | None = None, guest_token: str | None = None) -> tuple[Cart, str | None]:
        """Returns (cart, newly_issued_guest_token)."""
        cart = self.find(customer_id=customer_id, guest_token=guest_token)
        if cart:
            return cart, None
        if customer_id:
            cart = Cart(id=new_id("cart"), customer_id=customer_id)
            self.repo.add_flush(cart)
            return cart, None
        token = secrets.token_urlsafe(32)
        cart = Cart(id=new_id("cart"), guest_token_hash=token_hash(token))
        self.repo.add_flush(cart)
        return cart, token

    # ── computation ──────────────────────────────────────────────────────────
    def compute(self, cart: Cart, customer_id: str | None, *, adjust: bool = True, business: bool = False) -> Computation:
        items = self.repo.cart_items(cart.id, ordered=True)
        rows = {r["id"]: r for r in q.rows_by_ids(self.s, [i.product_id for i in items])}
        comp = Computation(cart=cart, lines=[])
        tiers = tiers_by_product(self.s, [i.product_id for i in items]) if is_business(self.s, customer_id, gstin_given=business) else {}
        for it in items:
            row = rows.get(it.product_id)
            if row is None:
                comp.warnings.append({"lineId": it.id, "code": "UNAVAILABLE", "message": "This item is no longer available and was left out of your total."})
                comp.lines.append(LineView(it, None, it.quantity, 0, 0, False))
                continue
            cap, pre = max_sellable(row)
            qty = it.quantity
            if cap == 0:
                comp.warnings.append({"lineId": it.id, "code": "OUT_OF_STOCK", "message": "Out of stock", "available": 0})
                comp.lines.append(LineView(it, None, it.quantity, 0, int(row["price_paise"]), False))
                continue
            if qty > cap:
                comp.warnings.append({"lineId": it.id, "code": "STOCK_CAPPED", "message": f"Only {cap} left in stock" if not pre else f"Pre-orders are limited to {cap} per order", "available": cap})
                qty = cap
                if adjust:
                    it.quantity = cap
            unit, tier = price_line(int(row["selling_paise"]), int(row["price_paise"]), tiers.get(it.product_id, []), qty)
            comp.lines.append(LineView(it, row, qty, cap, unit, pre, row["pre_order_expected_on"] if pre else None, tier))
        self._apply_discount(comp, customer_id, adjust)
        return comp

    def _apply_discount(self, comp: Computation, customer_id: str | None, adjust: bool) -> None:
        cart = comp.cart
        active = comp.active_lines
        if not active:
            return
        facts = [CartLineFacts(l.item.id, l.item.product_id, l.row["category_path"], l.amount_paise, bool(l.row.get("deal_id"))) for l in active]
        if cart.offer_id:
            offer = self.repo.get_offer(cart.offer_id)
            if offer and offer.state == "sent" and offer.expires_at > _now():
                total = sum(f.amount_paise for f in facts)
                off = percentage_discount(total, offer.value) if offer.discount_type == "percentage" else amount_discount(total, offer.value)
                comp.offer, comp.discount_paise, comp.eligible_keys = offer, min(off, total), {f.key for f in facts}
                if cart.coupon_code and adjust:
                    cart.coupon_code = None  # an offer replaces a coupon
                return
            comp.warnings.append({"code": "OFFER_EXPIRED", "message": "Your special offer is no longer valid."})
            if adjust:
                cart.offer_id = None
        if cart.coupon_code:
            try:
                out = self.coupons.evaluate(cart.coupon_code, facts, customer_id)
                comp.coupon, comp.discount_paise, comp.eligible_keys = out, out.discount_paise, out.eligible_keys
            except AppException as exc:
                comp.warnings.append({"code": "COUPON_REMOVED", "message": f"Coupon {cart.coupon_code} was removed: {exc.message}", "reason": exc.code})
                if adjust:
                    cart.coupon_code = None

    # ── view ─────────────────────────────────────────────────────────────────
    def view(self, cart: Cart, customer_id: str | None) -> CartOut:
        return CartOut.of(self._view_dict(cart, customer_id))

    def _view_dict(self, cart: Cart, customer_id: str | None) -> dict[str, Any]:
        comp = self.compute(cart, customer_id)
        self.repo.flush()
        summaries = {s.id: s for s in self.catalogue.summaries([l.row for l in comp.lines if l.row])}
        settings = ShippingSettingsService(self.s).get()
        threshold = settings["freeShippingThresholdPaise"]
        net = comp.subtotal_paise - comp.discount_paise
        items = []
        for l in comp.lines:
            base = {"id": l.item.id, "quantity": l.quantity, "unitPaise": l.unit_paise, "linePaise": l.amount_paise, "maxQuantity": l.max_quantity, "unavailable": l.row is None}
            if l.row:
                base.update(product=summaries[l.row["id"]], preOrder=l.pre_order, expectedAvailableOn=l.expected_on, bulkTier=l.tier)
            else:
                base["productId"] = l.item.product_id
            items.append(base)
        return {
            "id": cart.id,
            "items": items,
            "coupon": {"code": cart.coupon_code, "applied": comp.coupon is not None, "discountPaise": comp.discount_paise} if cart.coupon_code else None,
            "offer": {"id": comp.offer.id, "discountType": comp.offer.discount_type, "value": float(comp.offer.value), "expiresAt": comp.offer.expires_at, "discountPaise": comp.discount_paise} if comp.offer else None,
            "totals": {
                "itemCount": sum(l.quantity for l in comp.active_lines), "subtotalPaise": comp.subtotal_paise, "discountPaise": comp.discount_paise, "totalPaise": net,
                "freeShippingRemainingPaise": max(threshold - net, 0) if threshold > 0 else None, "taxInclusive": AppConfig.get().tax_inclusive_prices,
            },
            "hasPreOrder": any(l.pre_order for l in comp.active_lines),
            "warnings": comp.warnings,
            "updatedAt": cart.last_activity_at,
        }

    # ── mutations ────────────────────────────────────────────────────────────
    def _touch(self, cart: Cart) -> None:
        cart.last_activity_at = _now()
        cart.version += 1
        # new activity: a previously abandoned cart is live again
        ab = self.repo.abandoned_flag(cart.id, "abandoned")
        if ab:
            self.repo.delete(ab)

    def _row(self, product_id: str) -> dict:
        row = q.fetch_row(self.s, product_id, public=True)
        if row is None:
            raise ProductNotFound("This product is not available.")
        return row

    def add_item(self, cart: Cart, product_id: str, quantity: int, customer_id: str | None) -> CartOut:
        row = self._row(product_id)
        cap, pre = max_sellable(row)
        if cap == 0:
            raise OutOfStock(details=[{"field": "productId", "code": "OUT_OF_STOCK", "message": "Out of stock"}])
        item = self.repo.locked_cart_item(cart.id, row["id"])
        want = (item.quantity if item else 0) + quantity
        if item:
            item.quantity = min(want, cap)
        else:
            item = CartItem(id=new_id("cart_item"), cart_id=cart.id, product_id=row["id"], quantity=min(want, cap))
            self.repo.add(item)
        self._touch(cart)
        self.repo.flush()
        return CartOut.of(self._with_cap_warning(self._view_dict(cart, customer_id), item.id, want, cap, pre))

    def update_item(self, cart: Cart, line_id: str, quantity: int, customer_id: str | None) -> CartOut:
        item = self.repo.cart_item(line_id)
        if not item or item.cart_id != cart.id:
            raise CartLineNotFound()
        if quantity <= 0:
            self.repo.delete(item)
            self._touch(cart)
            self.repo.flush()
            return self.view(cart, customer_id)
        row = q.fetch_row(self.s, item.product_id, public=True)
        cap, pre = max_sellable(row) if row else (0, False)
        item.quantity = min(quantity, cap) if cap else item.quantity
        self._touch(cart)
        self.repo.flush()
        return CartOut.of(self._with_cap_warning(self._view_dict(cart, customer_id), item.id, quantity, cap, pre))

    @staticmethod
    def _with_cap_warning(view: dict, line_id: str, wanted: int, cap: int, pre: bool) -> dict:
        if wanted > cap and not any(w.get("lineId") == line_id and w["code"] == "STOCK_CAPPED" for w in view["warnings"]):
            view["warnings"].append({"lineId": line_id, "code": "STOCK_CAPPED", "message": f"Only {cap} left in stock" if not pre else f"Pre-orders are limited to {cap} per order", "available": cap})
        return view

    def remove_item(self, cart: Cart, line_id: str, customer_id: str | None) -> CartOut:
        return self.update_item(cart, line_id, 0, customer_id)

    def clear(self, cart: Cart, customer_id: str | None) -> CartOut:
        for it in self.repo.cart_items(cart.id):
            self.repo.delete(it)
        cart.coupon_code = cart.offer_id = None
        self._touch(cart)
        self.repo.flush()
        return self.view(cart, customer_id)

    def apply_coupon(self, cart: Cart, code: str, customer_id: str | None) -> CartOut:
        code = normalise_code(code)
        applied = self.repo.get_offer(cart.offer_id) if cart.offer_id else None
        if applied and applied.state == "sent":
            raise OfferApplied()
        comp = self.compute(cart, customer_id, adjust=False)
        if not comp.active_lines:
            raise CartEmpty("Add items before applying a coupon.")
        facts = [CartLineFacts(l.item.id, l.item.product_id, l.row["category_path"], l.amount_paise, bool(l.row.get("deal_id"))) for l in comp.active_lines]
        self.coupons.evaluate(code, facts, customer_id)  # raises 422 coupon_* when it cannot be used
        cart.coupon_code = code
        self._touch(cart)
        self.repo.flush()
        return self.view(cart, customer_id)

    def remove_coupon(self, cart: Cart, customer_id: str | None) -> CartOut:
        cart.coupon_code = None
        self._touch(cart)
        self.repo.flush()
        return self.view(cart, customer_id)

    # ── sign-in merge ────────────────────────────────────────────────────────
    def merge(self, customer_id: str, guest_token: str) -> CartOut:
        """Sum quantities of the guest cart into the customer's cart (capped by stock); never double counts a line."""
        guest = self.find(guest_token=guest_token)
        mine, _ = self.get_or_create(customer_id=customer_id)
        if guest and guest.id != mine.id:
            existing = {i.product_id: i for i in self.repo.cart_items(mine.id)}
            for gi in self.repo.cart_items(guest.id):
                row = q.fetch_row(self.s, gi.product_id, public=True)
                cap, _pre = max_sellable(row) if row else (0, False)
                if not cap:
                    continue
                if gi.product_id in existing:
                    existing[gi.product_id].quantity = min(existing[gi.product_id].quantity + gi.quantity, cap)
                else:
                    self.repo.add(CartItem(id=new_id("cart_item"), cart_id=mine.id, product_id=gi.product_id, quantity=min(gi.quantity, cap)))
            if guest.coupon_code and not mine.coupon_code:
                mine.coupon_code = guest.coupon_code
            guest.status = "merged"  # keeps its token hash (the cart must always have an owner) but is no longer addressable
            self._touch(mine)
            self.repo.flush()
        return self.view(mine, customer_id)
