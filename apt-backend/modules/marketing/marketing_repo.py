"""Database access for marketing (ORM): coupons, deals, abandoned carts and recovery offers."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from schemas.auth_schema import Customer
from schemas.catalogue_schema import Category, Deal, Product
from schemas.commerce_schema import AbandonedCart, Cart, CartItem, CartOffer, Coupon, CouponEligibility, CouponRedemption, Order


class MarketingRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    def flush(self) -> None:
        self.s.flush()

    # ── lookups shared by coupons, deals and offers ──
    def get_product(self, product_id: str) -> Product | None:
        return self.s.get(Product, product_id)

    def get_category(self, category_id: str) -> Category | None:
        return self.s.get(Category, category_id)

    def get_customer(self, customer_id: str) -> Customer | None:
        return self.s.get(Customer, customer_id)

    # ── coupons ──
    def get_coupon(self, coupon_id: str) -> Coupon | None:
        return self.s.get(Coupon, coupon_id)

    def coupons(self) -> list[Coupon]:
        return list(self.s.execute(select(Coupon).order_by(Coupon.created_at.desc(), Coupon.id)).scalars())

    def add_coupon(self, coupon: Coupon) -> None:
        """Insert and flush; raises IntegrityError when the code is taken."""
        self.s.add(coupon)
        self.s.flush()

    def eligibility(self, coupon_id: str) -> list[CouponEligibility]:
        return list(self.s.execute(select(CouponEligibility).where(CouponEligibility.coupon_id == coupon_id)).scalars())

    def replace_eligibility(self, coupon_id: str, category_ids: list[str], product_ids: list[str]) -> None:
        for e in self.eligibility(coupon_id):
            self.s.delete(e)
        self.s.flush()
        for cid in dict.fromkeys(category_ids):
            self.s.add(CouponEligibility(coupon_id=coupon_id, target_type="category", target_id=cid))
        for pid in dict.fromkeys(product_ids):
            self.s.add(CouponEligibility(coupon_id=coupon_id, target_type="product", target_id=pid))

    def redemptions(self, coupon_id: str) -> list[tuple[CouponRedemption, str]]:
        stmt = (
            select(CouponRedemption, Customer.email).join(Customer, Customer.id == CouponRedemption.customer_id)
            .where(CouponRedemption.coupon_id == coupon_id).order_by(CouponRedemption.redeemed_at.desc())
        )
        return [(r, email) for r, email in self.s.execute(stmt).all()]

    # ── deals ──
    def get_deal(self, deal_id: str) -> Deal | None:
        return self.s.get(Deal, deal_id)

    def deals(self) -> list[Deal]:
        return list(self.s.execute(select(Deal).order_by(Deal.starts_at.desc(), Deal.id)).scalars())

    def add_deal(self, deal: Deal) -> None:
        self.s.add(deal)
        self.s.flush()

    def delete_deal(self, deal: Deal) -> None:
        self.s.delete(deal)
        self.s.flush()

    def overlapping_todays_deal(self, starts: datetime, ends: datetime, exclude_id: str | None) -> str | None:
        row = self.s.execute(select(Deal.id).where(Deal.placement == "todays_deal", Deal.active.is_(True), Deal.starts_at < ends, Deal.ends_at > starts, Deal.id != (exclude_id or ""))).first()
        return row[0] if row else None

    # ── abandoned carts ──
    def cart_items(self, cart_id: str) -> list[CartItem]:
        return list(self.s.execute(select(CartItem).where(CartItem.cart_id == cart_id)).scalars())

    def idle_carts(self, before: datetime) -> list[Cart]:
        """Signed-in customers' active carts idle since `before` that have not been flagged yet."""
        stmt = select(Cart).where(Cart.status == "active", Cart.customer_id.is_not(None), Cart.last_activity_at < before).where(~Cart.id.in_(select(AbandonedCart.cart_id)))
        return list(self.s.execute(stmt).scalars())

    def add_abandoned(self, row: AbandonedCart) -> None:
        self.s.add(row)

    def get_abandoned(self, ab_id: str) -> AbandonedCart | None:
        return self.s.get(AbandonedCart, ab_id)

    def get_cart(self, cart_id: str) -> Cart | None:
        return self.s.get(Cart, cart_id)

    def abandoned_page(self, state: str | None, limit: int, offset: int) -> list[AbandonedCart]:
        stmt = select(AbandonedCart).order_by(AbandonedCart.first_abandoned_at.desc(), AbandonedCart.id)
        if state:
            stmt = stmt.where(AbandonedCart.state == state)
        return list(self.s.execute(stmt.limit(limit + 1).offset(offset)).scalars())

    def latest_offer(self, ab_id: str) -> CartOffer | None:
        return self.s.execute(select(CartOffer).where(CartOffer.abandoned_cart_id == ab_id).order_by(CartOffer.created_at.desc())).scalars().first()

    def add_offer(self, offer: CartOffer) -> None:
        self.s.add(offer)
        self.s.flush()

    def cart_item_names(self, cart_id: str) -> list[tuple[str, int]]:
        stmt = select(Product.name, CartItem.quantity).join(CartItem, CartItem.product_id == Product.id).where(CartItem.cart_id == cart_id).order_by(CartItem.added_at, CartItem.id)
        return [(n, q) for n, q in self.s.execute(stmt).all()]

    def stats(self, start: datetime, end: datetime, limit: int) -> dict[str, Any]:
        """Raw figures for the abandoned-cart report in [start, end)."""
        in_range = (AbandonedCart.first_abandoned_at >= start, AbandonedCart.first_abandoned_at < end)
        ab = self.s.execute(select(func.count(), func.coalesce(func.sum(AbandonedCart.value_paise), 0)).where(*in_range)).one()
        placed = self.s.execute(select(func.count()).select_from(Order).where(Order.kind == "sale", Order.placed_at >= start, Order.placed_at < end)).scalar_one()
        offers = self.s.execute(
            select(func.count().filter(CartOffer.state.in_(("sent", "redeemed", "expired"))), func.count().filter(CartOffer.state == "redeemed")).where(CartOffer.created_at >= start, CartOffer.created_at < end)
        ).one()
        rec = self.s.execute(
            select(func.count(), func.coalesce(func.sum(Order.total_paise), 0)).select_from(AbandonedCart).join(Order, Order.id == AbandonedCart.recovered_order_id).where(AbandonedCart.state == "recovered", *in_range)
        ).one()
        carts, units = func.count(distinct(AbandonedCart.id)).label("carts"), func.sum(CartItem.quantity).label("units")
        left = self.s.execute(
            select(Product.id, Product.name, Product.sku, carts, units).select_from(AbandonedCart).join(CartItem, CartItem.cart_id == AbandonedCart.cart_id).join(Product, Product.id == CartItem.product_id)
            .where(AbandonedCart.state.in_(("abandoned", "offered")), *in_range).group_by(Product.id, Product.name, Product.sku).order_by(carts.desc(), units.desc(), Product.name).limit(limit)
        ).all()
        return {"abandoned": ab[0], "abandonedValue": int(ab[1]), "placed": placed, "offersSent": offers[0], "offersRedeemed": offers[1], "recovered": rec[0], "recoveredValue": int(rec[1]), "left": left}
