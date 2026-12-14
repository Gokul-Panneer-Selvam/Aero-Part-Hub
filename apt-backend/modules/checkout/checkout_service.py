"""Checkout (FR-032, FR-038): server-calculated preview, then an atomic, idempotent order placement.

`place_order` runs in ONE transaction: reprice -> validate stock -> reserve -> redeem coupon -> persist order/line/address/tax
snapshots. Payment initiation is module M06; until then the order is `placed` with payment `pending` and a payment deadline after
which `expire_unpaid_orders` cancels it and gives the stock back.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from config import AppConfig
from clients.db_client import UnitOfWork
from utils.id_util import new_id
from schemas.auth_schema import Address
from schemas.commerce_schema import Cart, CouponRedemption, Order, OrderLine
from utils.india_util import is_valid_gstin
from modules.catalogue.catalogue_service import CatalogueService
from modules.checkout.checkout_cart_service import CartService, Computation
from modules.checkout.checkout_coupon_service import CartLineFacts, CouponService
from modules.checkout.checkout_pricing_service import PriceLineIn, PricedCart, price_cart
from modules.checkout.checkout_repo import CheckoutRepo
from modules.inventory.inventory_service import InventoryReservationService
from modules.order.order_notify_service import order_email
from modules.order.order_workflow_service import Actor, add_event, cancel_order_record
from clients.shipping_client import ShippingCarrierFactory, ShippingSettingsService, chargeable_weight_grams, delivery_window
from modules.checkout.checkout_exceptions import AddressNotFound, AddressNotServiceable, CartChanged, CartEmpty, IdempotencyConflict, ItemsUnavailable, PreviewStale, PriceChanged
from utils.exceptions import GstinInvalid
from utils.exceptions import AppException
from modules.checkout.checkout_exceptions import PreviewExpired, PreviewInvalid
from modules.checkout.checkout_dto import CheckoutPreviewOut

PREVIEW_TTL = timedelta(minutes=15)


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ───────────── signed preview token ─────────────
def sign_preview(payload: dict[str, Any]) -> str:
    body = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":"), default=str).encode()).decode().rstrip("=")
    sig = hmac.new(AppConfig.get().signing_secret.encode(), body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def read_preview(token: str, expired: type[AppException] = PreviewExpired, invalid: type[AppException] = PreviewInvalid) -> dict[str, Any]:
    try:
        body, sig = token.rsplit(".", 1)
        expected = hmac.new(AppConfig.get().signing_secret.encode(), body.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            raise ValueError
        data = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        if data["exp"] < _now().timestamp():
            raise expired()
        return data
    except AppException:
        raise
    except Exception:
        raise invalid("This link or token is not valid.")


def request_fingerprint(body: dict[str, Any]) -> str:
    keys = ("shippingAddressId", "billingAddressId", "gstin", "couponCode", "notes")
    return hashlib.sha256(json.dumps({k: body.get(k) for k in keys}, sort_keys=True).encode()).hexdigest()


def address_snapshot(a: Address) -> dict[str, Any]:
    return {"recipient": a.recipient, "phone": a.phone, "line1": a.line1, "line2": a.line2, "city": a.city, "state": a.state, "stateCode": a.state_code, "postalCode": a.postal_code, "type": a.type}


class CheckoutService:
    def __init__(self, uow: UnitOfWork, customer_id: str, channel: str = "web") -> None:
        self.uow = uow
        self.s: Session = uow.session
        self.repo = CheckoutRepo(self.s)
        self.cid = customer_id
        self.cfg = AppConfig.get()
        self.carts = CartService(self.s)
        self.catalogue = CatalogueService(self.s)
        self.channel = channel

    # ── shared calculation ───────────────────────────────────────────────────
    def _address(self, address_id: str | None, field: str) -> Address:
        a = self.repo.get_address(address_id) if address_id else None
        if not a or a.customer_id != self.cid or a.deleted_at is not None:
            raise AddressNotFound(details=[{"field": field, "code": "NOT_FOUND", "message": "Address not found."}])
        return a

    def _extras(self, product_ids: list[str]) -> dict[str, Any]:
        return self.repo.product_extras(product_ids)

    def _build(self, comp: Computation, shipping_address: Address, gstin: str | None) -> tuple[PricedCart, dict[str, Any], dict[str, Any]]:
        lines = comp.active_lines
        extras = self._extras([l.item.product_id for l in lines])
        missing_gst = [l.row["sku"] for l in lines if extras[l.item.product_id].gst_rate_percent is None]
        if missing_gst:
            raise ItemsUnavailable(details=[{"field": s, "code": "NO_GST_RATE", "message": "Item is not ready for sale"} for s in missing_gst])
        divisor = ShippingSettingsService(self.s).get()["volumetricDivisor"]
        weight = sum(  # the courier bills the larger of real and volumetric weight
            chargeable_weight_grams(extras[l.item.product_id].weight_grams or self.cfg.default_weight_grams, extras[l.item.product_id].length_cm, extras[l.item.product_id].width_cm, extras[l.item.product_id].height_cm, divisor) * l.quantity
            for l in lines
        )
        carrier = ShippingCarrierFactory.create(self.s)
        net_before_shipping = comp.subtotal_paise - comp.discount_paise
        quote = carrier.quote(weight_grams=weight, postal_code=shipping_address.postal_code, subtotal_paise=net_before_shipping)
        if not quote.serviceable:
            raise AddressNotServiceable(details=[{"field": "shippingAddressId", "code": quote.reason or "NOT_SERVICEABLE", "message": shipping_address.postal_code}])
        intra = shipping_address.state_code == self.cfg.seller_state_code
        priced = price_cart(
            [PriceLineIn(l.item.id, l.quantity, l.unit_paise, float(extras[l.item.product_id].gst_rate_percent), l.item.id in comp.eligible_keys) for l in lines],
            discount_paise=comp.discount_paise, intra_state=intra, inclusive=self.cfg.tax_inclusive_prices, shipping_paise=quote.paise, shipping_gst_percent=self.cfg.shipping_gst_rate_percent,
        )
        return priced, {"quote": quote, "weight": weight}, extras

    def _checks(self, comp: Computation) -> None:
        blocking = [w for w in comp.warnings if w["code"] in ("STOCK_CAPPED", "OUT_OF_STOCK", "UNAVAILABLE")]
        if blocking:
            raise CartChanged(details=[{"field": w.get("lineId", "cart"), "code": w["code"], "message": w["message"]} for w in blocking])
        if not comp.active_lines:
            raise CartEmpty()

    def _gstin(self, gstin: str | None) -> str | None:
        if not gstin:
            return None
        g = gstin.strip().upper()
        if not is_valid_gstin(g):
            raise GstinInvalid(details=[{"field": "gstin", "code": "INVALID", "message": "Check the GSTIN and try again."}])
        return g

    def _apply_body_coupon(self, cart: Cart, code: str | None) -> None:
        if code:
            self.carts.apply_coupon(cart, code, self.cid)

    # ── preview ──────────────────────────────────────────────────────────────
    def preview(self, body: dict[str, Any]) -> CheckoutPreviewOut:
        cart = self.carts.find(customer_id=self.cid)
        if cart is None:
            raise CartEmpty()
        self._apply_body_coupon(cart, body.get("couponCode"))
        ship = self._address(body.get("shippingAddressId"), "shippingAddressId")
        if body.get("billingAddressId"):
            self._address(body["billingAddressId"], "billingAddressId")
        gstin = self._gstin(body.get("gstin"))
        comp = self.carts.compute(cart, self.cid, business=bool(gstin))
        self.repo.flush()
        self._checks(comp)
        priced, info, extras = self._build(comp, ship, gstin)
        quote = info["quote"]
        summaries = {s.id: s for s in self.catalogue.summaries([l.row for l in comp.active_lines])}
        by_key = {l.key: l for l in priced.lines}
        expires = _now() + PREVIEW_TTL
        token = sign_preview({"c": cart.id, "u": self.cid, "t": priced.total_paise, "v": cart.version, "exp": expires.timestamp()})
        return CheckoutPreviewOut.of({
            "lines": [
                {
                    "lineId": l.item.id, "productId": l.item.product_id, "sku": l.row["sku"], "name": l.row["name"], "image": summaries[l.row["id"]].primary_image, "quantity": l.quantity,
                    "unitPaise": l.unit_paise, "discountPaise": by_key[l.item.id].discount_paise, "taxablePaise": by_key[l.item.id].taxable_paise, "gstRatePercent": by_key[l.item.id].gst_rate_percent,
                    "cgstPaise": by_key[l.item.id].cgst_paise, "sgstPaise": by_key[l.item.id].sgst_paise, "igstPaise": by_key[l.item.id].igst_paise, "linePaise": by_key[l.item.id].line_paise,
                    "preOrder": l.pre_order, "expectedAvailableOn": l.expected_on, "bulkTier": l.tier, "hsn": extras[l.item.product_id].hsn,
                }
                for l in comp.active_lines
            ],
            "supply": "intra_state" if priced.intra_state else "inter_state",
            "subtotalPaise": priced.subtotal_paise, "discountPaise": priced.discount_paise, "shippingPaise": priced.shipping_paise,
            "taxPaise": priced.tax_paise, "totalPaise": priced.total_paise, "taxInclusive": priced.inclusive, "gstBreakup": priced.breakup,
            "coupon": {"code": comp.coupon.coupon.code, "discountPaise": comp.discount_paise} if comp.coupon else None,
            "offer": {"id": comp.offer.id, "discountPaise": comp.discount_paise} if comp.offer else None,
            "shipping": {"carrier": quote.carrier, "serviceable": True, "free": quote.free, "etaDays": {"min": quote.eta_min, "max": quote.eta_max}, "estimatedDelivery": delivery_window(quote.eta_min, quote.eta_max), "weightGrams": info["weight"], "single_option": True},
            "b2b": bool(gstin), "hasPreOrder": any(l.pre_order for l in comp.active_lines), "warnings": comp.warnings,
            "previewToken": token, "expiresAt": expires,
        })

    # ── place order ──────────────────────────────────────────────────────────
    def _existing(self, key: str) -> Order | None:
        return self.repo.order_by_key(self.cid, key)

    def place_order(self, body: dict[str, Any], idempotency_key: str) -> tuple[dict[str, Any], bool]:
        """Returns (order view, created). A repeated key with the same request replays the original order."""
        fp = request_fingerprint(body)
        prior = self._existing(idempotency_key)
        if prior is not None:
            return self._replay(prior, fp)
        try:
            return self._place(body, idempotency_key, fp), True
        except IntegrityError:  # concurrent request with the same key won the race
            self.repo.rollback()
            prior = self._existing(idempotency_key)
            if prior is None:
                raise
            return self._replay(prior, fp)

    def _replay(self, order: Order, fp: str) -> tuple[dict[str, Any], bool]:
        if order.request_hash != fp:
            raise IdempotencyConflict()
        return self.order_view(order), False

    def _place(self, body: dict[str, Any], key: str, fp: str) -> dict[str, Any]:
        token = read_preview(body["previewToken"])
        cart = self.carts.find(customer_id=self.cid)
        if cart is None or token.get("c") != cart.id or token.get("u") != self.cid:
            raise PreviewStale()
        self._apply_body_coupon(cart, body.get("couponCode"))
        ship = self._address(body.get("shippingAddressId"), "shippingAddressId")
        bill = self._address(body["billingAddressId"], "billingAddressId") if body.get("billingAddressId") else ship
        gstin = self._gstin(body.get("gstin"))
        comp = self.carts.compute(cart, self.cid, business=bool(gstin))
        self.repo.flush()
        self._checks(comp)
        priced, info, extras = self._build(comp, ship, gstin)
        if priced.total_paise != token["t"]:
            raise PriceChanged(details=[{"field": "previewToken", "code": "PRICE_CHANGED", "message": f"Now ₹{priced.total_paise / 100:,.2f}"}])

        order_id = new_id("order")
        seq = self.repo.next_order_number()
        number = f"ZP-{seq}"
        deadline = _now() + timedelta(minutes=self.cfg.payment_window_minutes)
        order = Order(
            id=order_id, order_number=number, customer_id=self.cid, status="placed", payment_status="pending", supply_type="intra_state" if priced.intra_state else "inter_state",
            shipping_address=address_snapshot(ship), billing_address=address_snapshot(bill), gstin=gstin, is_b2b=bool(gstin), has_preorder=any(l.pre_order for l in comp.active_lines),
            subtotal_paise=priced.subtotal_paise, discount_paise=priced.discount_paise, shipping_paise=priced.shipping_paise, shipping_taxable_paise=priced.shipping_taxable_paise,
            taxable_paise=priced.taxable_paise, cgst_paise=priced.cgst_paise, sgst_paise=priced.sgst_paise, igst_paise=priced.igst_paise, tax_paise=priced.tax_paise, total_paise=priced.total_paise,
            coupon_id=comp.coupon.coupon.id if comp.coupon else None, coupon_code=comp.coupon.coupon.code if comp.coupon else None, offer_id=comp.offer.id if comp.offer else None,
            notes=(body.get("notes") or "")[:500], channel=self.channel, idempotency_key=key, request_hash=fp, payment_deadline=deadline,
        )
        self.repo.add_flush(order)
        add_event(self.s, order, None, "placed", Actor("customer", self.cid))

        # 1) stock: reserve every non-pre-order line (locks stock rows in a fixed order -> no oversell, no deadlock)
        wants: dict[str, int] = {}
        for l in comp.active_lines:
            if not l.pre_order:
                wants[l.item.product_id] = wants.get(l.item.product_id, 0) + l.quantity
        InventoryReservationService(self.s).reserve(order_id, wants, self.cfg.payment_window_minutes)

        # 2) coupon: re-check under a row lock so the usage limits hold under concurrency
        if comp.coupon:
            facts = [CartLineFacts(l.item.id, l.item.product_id, l.row["category_path"], l.amount_paise, bool(l.row.get("deal_id"))) for l in comp.active_lines]
            CouponService(self.s).evaluate(comp.coupon.coupon.code, facts, self.cid, lock=True)
            self.repo.add(CouponRedemption(id=new_id("redemption"), coupon_id=comp.coupon.coupon.id, customer_id=self.cid, order_id=order_id, discount_paise=priced.discount_paise))
            comp.coupon.coupon.used_count += 1

        # 3) immutable line snapshots
        by_key = {l.key: l for l in priced.lines}
        images = self.catalogue._images([l.item.product_id for l in comp.active_lines], only_primary=True)
        specs = self.catalogue._specs([l.item.product_id for l in comp.active_lines], limit=None)
        for l in comp.active_lines:
            pl, ex = by_key[l.item.id], extras[l.item.product_id]
            img = (images.get(l.item.product_id) or [None])[0]
            self.repo.add(OrderLine(
                id=new_id("order_line"), order_id=order_id, product_id=l.item.product_id, sku=l.row["sku"], name=l.row["name"], image_url=img.url if img else None,
                spec_snapshot=[s.model_dump(mode="json") for s in specs.get(l.item.product_id, [])], hsn=ex.hsn, gst_rate_percent=ex.gst_rate_percent, quantity=l.quantity,
                unit_paise=l.unit_paise, discount_paise=pl.discount_paise, taxable_paise=pl.taxable_paise, cgst_paise=pl.cgst_paise, sgst_paise=pl.sgst_paise, igst_paise=pl.igst_paise,
                line_paise=pl.line_paise, pre_order=l.pre_order, expected_on=l.expected_on, weight_grams=ex.weight_grams or self.cfg.default_weight_grams, replacement_window_days=ex.replacement_window_days,
            ))

        # 4) side effects of a successful placement
        if comp.offer:
            comp.offer.state = "redeemed"
            ab = self.repo.get_abandoned(comp.offer.abandoned_cart_id)
            if ab:
                ab.state, ab.recovered_order_id = "recovered", order_id
        else:
            ab = self.repo.abandoned_flag(cart.id)
            if ab:
                ab.state, ab.recovered_order_id = "recovered", order_id
        cart.status = "converted"  # the next add-to-cart starts a fresh cart
        if gstin:  # FR-028: a GST purchase tags the account as a Business Buyer
            from modules.user.user_service import AccountService

            AccountService(self.s, self.cid).record_gst_purchase(gstin)
        self.repo.flush()
        return self.order_view(order)

    # ── views ────────────────────────────────────────────────────────────────
    def order_view(self, o: Order) -> dict[str, Any]:
        lines = self.repo.order_lines(o.id)
        return {
            "id": o.id, "orderNumber": o.order_number, "status": o.status, "paymentStatus": o.payment_status, "placedAt": o.placed_at, "itemCount": sum(l.quantity for l in lines),
            "hasPreOrder": o.has_preorder, "b2b": o.is_b2b, "supply": o.supply_type,
            "totals": {"subtotalPaise": o.subtotal_paise, "discountPaise": o.discount_paise, "shippingPaise": o.shipping_paise, "taxPaise": o.tax_paise, "totalPaise": o.total_paise,
                       "taxablePaise": o.taxable_paise, "cgstPaise": o.cgst_paise, "sgstPaise": o.sgst_paise, "igstPaise": o.igst_paise},
            "totalPaise": o.total_paise, "coupon": o.coupon_code, "gstin": o.gstin, "shippingAddress": o.shipping_address, "billingAddress": o.billing_address,
            "paymentDeadline": o.payment_deadline,
            "lines": [{"id": l.id, "productId": l.product_id, "sku": l.sku, "name": l.name, "image": l.image_url, "quantity": l.quantity, "unitPaise": l.unit_paise, "discountPaise": l.discount_paise,
                       "taxablePaise": l.taxable_paise, "cgstPaise": l.cgst_paise, "sgstPaise": l.sgst_paise, "igstPaise": l.igst_paise, "linePaise": l.line_paise, "preOrder": l.pre_order, "expectedAvailableOn": l.expected_on}
                      for l in lines],
            "payment": None,  # start one with POST /orders/{orderNumber}/payments
        }


def expire_unpaid_orders(limit: int = 200) -> int:
    """Cancel orders whose payment window passed: release reserved stock and the coupon use, free the offer. Safe to re-run."""
    n = 0
    cfg = AppConfig.get()
    with UnitOfWork() as uow:
        s = uow.session
        due = CheckoutRepo(s).unpaid_orders_due(_now(), _now() - timedelta(minutes=cfg.payment_grace_minutes), limit)
        for o in due:
            cancel_order_record(s, o, Actor.system(), reason="payment_timeout", payment_status="expired")
            order_email(uow, "order_cancelled", o, reason="payment_timeout")
            n += 1
    return n
