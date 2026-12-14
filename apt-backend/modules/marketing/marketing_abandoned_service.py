"""Abandoned carts and 'Make an offer' recovery (FR-037).

A signed-in customer's active cart is flagged after a value-based inactivity threshold (above ₹10,000: 1 day, ₹5,000-10,000: 3 days,
below ₹5,000: 5 days). Staff review the list and send a one-time offer; the emailed link is signed, expiring and tied to that
customer, and the discount is re-computed server-side at checkout.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from config import AppConfig
from clients.db_client import UnitOfWork
from utils.id_util import new_id
from utils.security_util import AdminContext
from schemas.commerce_schema import AbandonedCart, CartOffer
from modules.audit.audit_service import AuditService
from modules.catalogue import catalogue_repo as q
from modules.checkout.checkout_pricing_service import amount_discount, percentage_discount
from modules.checkout.checkout_service import sign_preview
from modules.marketing.marketing_repo import MarketingRepo
from modules.notification.notification_service import NotificationService
from modules.marketing.marketing_exceptions import AbandonedCartNotFound, CartEmpty, CustomerOptedOut, InvalidDiscount, NotOfferable, NothingToRetry, OfferExists
from utils.exceptions import OfferExpired
from modules.marketing.marketing_dto import GetAbandonedOut
from modules.marketing.marketing_dto import PreviewOfferOut
from modules.marketing.marketing_dto import SendOfferOut
from modules.marketing.marketing_dto import RetryOfferOut

TEN_K = 10_000 * 100
FIVE_K = 5_000 * 100


def _now() -> datetime:
    return datetime.now(timezone.utc)


def threshold_hours(value_paise: int) -> int:
    cfg = AppConfig.get()
    if value_paise > TEN_K:
        return cfg.abandonment_hours_over_10k
    if value_paise >= FIVE_K:
        return cfg.abandonment_hours_5k_to_10k
    return cfg.abandonment_hours_under_5k


def cart_value(session: Session, cart_id: str) -> tuple[int, list[dict]]:
    items = MarketingRepo(session).cart_items(cart_id)
    rows = {r["id"]: r for r in q.rows_by_ids(session, [i.product_id for i in items])}
    lines, total = [], 0
    for it in items:
        r = rows.get(it.product_id)
        if not r:
            continue
        amount = int(r["price_paise"]) * it.quantity
        total += amount
        lines.append({"productId": it.product_id, "name": r["name"], "quantity": it.quantity, "unitPaise": int(r["price_paise"])})
    return total, lines


def detect_abandoned_carts() -> int:
    """Flag signed-in customers' idle carts. Idempotent; run from a scheduler (python -m cli detect-abandoned)."""
    flagged = 0
    with UnitOfWork() as uow:
        s = uow.session
        cfg = AppConfig.get()
        repo = MarketingRepo(s)
        shortest = min(cfg.abandonment_hours_over_10k, cfg.abandonment_hours_5k_to_10k, cfg.abandonment_hours_under_5k)
        candidates = repo.idle_carts(_now() - timedelta(hours=shortest))
        for cart in candidates:
            value, lines = cart_value(s, cart.id)
            if not lines:
                continue
            if cart.last_activity_at < _now() - timedelta(hours=threshold_hours(value)):
                repo.add_abandoned(AbandonedCart(id=new_id("abandoned"), cart_id=cart.id, customer_id=cart.customer_id, value_paise=value))
                flagged += 1
    return flagged


class AbandonedCartService:
    def __init__(self, ctx: AdminContext) -> None:
        self.ctx = ctx
        self.s: Session = ctx.uow.session
        self.repo = MarketingRepo(self.s)
        self.audit = AuditService(self.s)
        self.notify = NotificationService(self.s, ctx.uow)

    def _offer_view(self, o: CartOffer | None) -> dict | None:
        if o is None:
            return None
        state = "expired" if o.state in ("queued", "sent") and o.expires_at < _now() else o.state
        return {"id": o.id, "state": state, "discountType": o.discount_type, "value": float(o.value), "discountPaise": o.discount_paise, "discountedTotalPaise": o.discounted_total_paise, "expiresAt": o.expires_at, "createdAt": o.created_at}

    def _latest_offer(self, ab_id: str) -> CartOffer | None:
        return self.repo.latest_offer(ab_id)

    def _view(self, ab: AbandonedCart) -> dict[str, Any]:
        cust = self.repo.get_customer(ab.customer_id)
        cart = self.repo.get_cart(ab.cart_id)
        value, lines = cart_value(self.s, ab.cart_id)
        return {
            "id": ab.id, "cartId": ab.cart_id, "state": ab.state, "customer": {"id": cust.id, "name": cust.full_name, "email": cust.email}, "items": lines, "valuePaise": value,
            "firstAbandonedAt": ab.first_abandoned_at, "lastActivityAt": cart.last_activity_at, "recoveredOrderId": ab.recovered_order_id, "offer": self._offer_view(self._latest_offer(ab.id)),
        }

    def _get(self, ab_id: str) -> AbandonedCart:
        ab = self.repo.get_abandoned(ab_id)
        if not ab:
            raise AbandonedCartNotFound()
        return ab

    def list(self, state: str | None, limit: int, offset: int) -> tuple[list[dict], int]:
        rows = self.repo.abandoned_page(state, limit, offset)
        return [self._view(r) for r in rows[:limit]], len(rows)

    def get(self, ab_id: str) -> GetAbandonedOut:
        return GetAbandonedOut.of(GetAbandonedOut.of(self._view(self._get(ab_id))))

    def detect(self) -> int:
        self.s.flush()
        return detect_abandoned_carts()

    # ── offers ──
    def _discount(self, ab: AbandonedCart, discount_type: str, value: float) -> tuple[int, int]:
        value_now, lines = cart_value(self.s, ab.cart_id)
        if not lines:
            raise CartEmpty()
        if discount_type == "percentage" and not (0 < value < 100):
            raise InvalidDiscount(details=[{"field": "value", "code": "INVALID", "message": "0 < value < 100"}])
        if discount_type == "amount" and not (0 < value < value_now):
            raise InvalidDiscount("A flat offer must be above 0 and below the cart value.", details=[{"field": "value", "code": "INVALID", "message": f"0 < value < {value_now} paise"}])
        d = percentage_discount(value_now, value) if discount_type == "percentage" else amount_discount(value_now, value)
        return d, value_now - d

    def preview(self, ab_id: str, discount_type: str, value: float) -> PreviewOfferOut:
        ab = self._get(ab_id)
        self._assert_offerable(ab)
        d, total = self._discount(ab, discount_type, value)
        return PreviewOfferOut.of(PreviewOfferOut.of({"cartValuePaise": ab.value_paise, "discountPaise": d, "discountedTotalPaise": total, "validForHours": AppConfig.get().offer_valid_hours}))

    def _assert_offerable(self, ab: AbandonedCart) -> None:
        if ab.state in ("recovered", "expired"):
            raise NotOfferable(f"This cart is {ab.state}; an offer cannot be sent.")

    def send(self, ab_id: str, discount_type: str, value: float) -> SendOfferOut:
        ab = self._get(ab_id)
        self._assert_offerable(ab)
        live = self._latest_offer(ab.id)
        if live and live.state in ("queued", "sent") and live.expires_at > _now():
            raise OfferExists()
        d, total = self._discount(ab, discount_type, value)
        offer = CartOffer(
            id=new_id("offer"), abandoned_cart_id=ab.id, discount_type=discount_type, value=Decimal(str(value)), discount_paise=d, discounted_total_paise=total,
            state="queued", created_by=self.ctx.staff.id, expires_at=_now() + timedelta(hours=AppConfig.get().offer_valid_hours),
        )
        self.repo.add_offer(offer)
        self._queue_email(ab, offer)
        ab.state = "offered"
        self.audit.record(self.ctx, module="marketing", action="cart_offer.sent", entity_type="abandoned_cart", entity_id=ab.id, entity_ref=ab.id, after={"discountType": discount_type, "value": value, "discountPaise": d, "expiresAt": offer.expires_at.isoformat()})
        return SendOfferOut.of(SendOfferOut.of(self._offer_view(offer)))

    def _queue_email(self, ab: AbandonedCart, offer: CartOffer) -> None:
        cust = self.repo.get_customer(ab.customer_id)
        if not self.notify.consent.allowed(cust.id, "email") or self.notify.consent.is_suppressed(cust.email):
            raise CustomerOptedOut()
        token = sign_preview({"k": "offer", "o": offer.id, "u": cust.id, "exp": offer.expires_at.timestamp()})
        label = f"{float(offer.value):g}%" if offer.discount_type == "percentage" else f"₹{float(offer.value) / 100:,.0f}"
        items = [{"name": n, "quantity": qty} for n, qty in self.repo.cart_item_names(ab.cart_id)]
        store = AppConfig.get().store_base_url.rstrip("/")
        offer.notification_id = self.notify.enqueue_email(
            "cart_offer", cust.email, {"name": cust.full_name.split(" ")[0], "discount": label, "expiresOn": offer.expires_at.date().isoformat(), "offerId": offer.id,
                                       "url": f"{store}/cart?offer={token}", "cartUrl": f"{store}/cart", "items": items}, customer_id=cust.id,
        )
        if self.notify.has_device("customer", cust.id):  # FR-089: the reminder also reaches the phone, if they agreed to promotional push
            from modules.mobile.mobile_deeplink_util import deep_link

            self.notify.enqueue_push("customer", cust.id, f"{label} off your cart", "Your items are still waiting for you.", f"{store}/cart?offer={token}", category="marketing", deep_link=deep_link(f"cart?offer={token}"))

    def retry(self, ab_id: str) -> RetryOfferOut:
        ab = self._get(ab_id)
        offer = self._latest_offer(ab.id)
        if not offer or offer.state != "failed":
            raise NothingToRetry()
        if offer.expires_at < _now():
            raise OfferExpired("The offer has expired; send a new one.")
        offer.state = "queued"
        self.repo.flush()
        self._queue_email(ab, offer)
        self.audit.record(self.ctx, module="marketing", action="cart_offer.retried", entity_type="abandoned_cart", entity_id=ab.id, entity_ref=ab.id)
        return RetryOfferOut.of(RetryOfferOut.of(self._offer_view(offer)))


def abandoned_stats(session: Session, start: datetime, end: datetime, limit: int = 10) -> dict[str, Any]:
    """Abandoned-cart rate, recovery offers sent and converted, and what was left behind (FR-061).

    The abandonment rate is abandoned carts / (abandoned carts + sale orders placed) in the period. Emails opened are not tracked."""
    r = MarketingRepo(session).stats(start, end, limit)
    total = r["abandoned"] + r["placed"]
    return {
        "abandonedCarts": r["abandoned"], "abandonedValuePaise": r["abandonedValue"], "ordersPlaced": r["placed"], "abandonmentRatePercent": round(r["abandoned"] * 100 / total, 1) if total else None,
        "offersSent": r["offersSent"], "offersRedeemed": r["offersRedeemed"], "offerConversionRatePercent": round(r["offersRedeemed"] * 100 / r["offersSent"], 1) if r["offersSent"] else None,
        "emailsOpened": None, "emailsOpenedNote": "Email opens are not tracked yet.",
        "recoveredCarts": r["recovered"], "recoveredValuePaise": r["recoveredValue"],
        "productsLeftBehind": [{"productId": x.id, "sku": x.sku, "name": x.name, "carts": x.carts, "units": int(x.units)} for x in r["left"]],
    }
