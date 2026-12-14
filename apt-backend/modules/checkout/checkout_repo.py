"""Database access for the cart and checkout (ORM): carts, coupons and redemptions, and order placement."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Sequence, exists, func, select
from sqlalchemy.orm import Session

from schemas.auth_schema import Address
from schemas.catalogue_schema import Category, Product
from schemas.commerce_schema import AbandonedCart, Cart, CartItem, CartOffer, Coupon, CouponEligibility, CouponRedemption, Order, OrderLine
from schemas.payment_schema import Payment

order_number_seq = Sequence("order_number_seq")


class CheckoutRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    def flush(self) -> None:
        self.s.flush()

    def rollback(self) -> None:
        self.s.rollback()

    # ── carts ──
    def active_cart_of_customer(self, customer_id: str) -> Cart | None:
        return self.s.execute(select(Cart).where(Cart.customer_id == customer_id, Cart.status == "active")).scalar_one_or_none()

    def active_cart_by_guest(self, token_hash: str) -> Cart | None:
        return self.s.execute(select(Cart).where(Cart.guest_token_hash == token_hash, Cart.status == "active")).scalar_one_or_none()

    def add(self, row: object) -> None:
        self.s.add(row)

    def add_flush(self, row: object) -> None:
        self.s.add(row)
        self.s.flush()

    def delete(self, row: object) -> None:
        self.s.delete(row)

    def cart_items(self, cart_id: str, ordered: bool = False) -> list[CartItem]:
        stmt = select(CartItem).where(CartItem.cart_id == cart_id)
        if ordered:
            stmt = stmt.order_by(CartItem.added_at, CartItem.id)
        return list(self.s.execute(stmt).scalars())

    def cart_item(self, item_id: str) -> CartItem | None:
        return self.s.get(CartItem, item_id)

    def locked_cart_item(self, cart_id: str, product_id: str) -> CartItem | None:
        return self.s.execute(select(CartItem).where(CartItem.cart_id == cart_id, CartItem.product_id == product_id).with_for_update()).scalar_one_or_none()

    def abandoned_flag(self, cart_id: str, state: str | None = None) -> AbandonedCart | None:
        stmt = select(AbandonedCart).where(AbandonedCart.cart_id == cart_id)
        if state:
            stmt = stmt.where(AbandonedCart.state == state)
        return self.s.execute(stmt).scalar_one_or_none()

    def get_abandoned(self, ab_id: str) -> AbandonedCart | None:
        return self.s.get(AbandonedCart, ab_id)

    def get_offer(self, offer_id: str) -> CartOffer | None:
        return self.s.get(CartOffer, offer_id)

    # ── coupons ──
    def coupon_by_code(self, code: str, lock: bool = False) -> Coupon | None:
        stmt = select(Coupon).where(Coupon.code == code)
        return self.s.execute(stmt.with_for_update() if lock else stmt).scalar_one_or_none()

    def coupon_targets(self, coupon_id: str) -> list[CouponEligibility]:
        return list(self.s.execute(select(CouponEligibility).where(CouponEligibility.coupon_id == coupon_id)).scalars())

    def category_paths(self, category_ids: list[str]) -> list[str]:
        return [c.path for c in self.s.execute(select(Category).where(Category.id.in_(category_ids))).scalars()]

    def redemption_count(self, coupon_id: str, customer_id: str | None = None) -> int:
        stmt = select(func.count()).select_from(CouponRedemption).where(CouponRedemption.coupon_id == coupon_id, CouponRedemption.released_at.is_(None))
        if customer_id:
            stmt = stmt.where(CouponRedemption.customer_id == customer_id)
        return self.s.execute(stmt).scalar_one()

    # ── checkout ──
    def get_address(self, address_id: str) -> Address | None:
        return self.s.get(Address, address_id)

    def product_extras(self, product_ids: list[str]) -> dict[str, Any]:
        stmt = select(Product.id, Product.hsn, Product.replacement_window_days, Product.weight_grams, Product.length_cm, Product.width_cm, Product.height_cm, Product.gst_rate_percent).where(Product.id.in_(product_ids))
        return {r.id: r for r in self.s.execute(stmt).all()}

    def order_by_key(self, customer_id: str, key: str) -> Order | None:
        return self.s.execute(select(Order).where(Order.customer_id == customer_id, Order.idempotency_key == key)).scalar_one_or_none()

    def next_order_number(self) -> int:
        return self.s.execute(select(order_number_seq.next_value())).scalar_one()

    def order_lines(self, order_id: str) -> list[OrderLine]:
        return list(self.s.execute(select(OrderLine).where(OrderLine.order_id == order_id).order_by(OrderLine.id)).scalars())

    def unpaid_orders_due(self, now: datetime, grace_since: datetime, limit: int) -> list[Order]:
        """Orders whose payment window passed and that have no payment attempt in flight; claimed with SKIP LOCKED."""
        in_flight = exists().where(Payment.order_id == Order.id, Payment.status == "pending", Payment.updated_at > grace_since)
        stmt = (
            select(Order).where(Order.status == "placed", Order.payment_status == "pending", Order.payment_deadline < now, ~in_flight)
            .order_by(Order.payment_deadline).limit(limit).with_for_update(skip_locked=True)
        )
        return list(self.s.execute(stmt).scalars())
