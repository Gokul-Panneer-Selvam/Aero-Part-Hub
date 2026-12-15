"""M04 tables: carts, coupons, abandoned-cart offers, bulk quotes, and the order skeleton created by checkout.

Order *management* (status changes, tracking, invoices) arrives with M05; payments with M06.
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, CheckConstraint, Date, ForeignKey, Index, Integer, Numeric, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from schemas.base_schema import Base
from schemas.catalogue_schema import TZ


class Cart(Base):
    __tablename__ = "carts"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    customer_id: Mapped[str | None] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"))
    guest_token_hash: Mapped[str | None] = mapped_column(Text)
    coupon_code: Mapped[str | None] = mapped_column(Text)
    offer_id: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="active")  # active | converted | merged
    last_activity_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())

    __table_args__ = (
        CheckConstraint("status IN ('active','converted','merged')", name="status_valid"),
        CheckConstraint("customer_id IS NOT NULL OR guest_token_hash IS NOT NULL", name="has_owner"),
        Index("uq_carts_one_active_per_customer", "customer_id", unique=True, postgresql_where=text("status = 'active' AND customer_id IS NOT NULL")),
        Index("uq_carts_guest_token", "guest_token_hash", unique=True, postgresql_where=text("guest_token_hash IS NOT NULL")),
        Index("ix_carts_activity", "status", "last_activity_at"),
    )


class CartItem(Base):
    __tablename__ = "cart_items"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    cart_id: Mapped[str] = mapped_column(ForeignKey("carts.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    added_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())

    __table_args__ = (UniqueConstraint("cart_id", "product_id", name="uq_cart_items_cart_product"), CheckConstraint("quantity > 0", name="qty_positive"))


class Coupon(Base):
    __tablename__ = "coupons"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    code: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    discount_type: Mapped[str] = mapped_column(Text, nullable=False)  # percentage | amount (paise)
    value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    max_discount_paise: Mapped[int | None] = mapped_column(BigInteger)  # cap for percentage coupons
    min_order_paise: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    usage_limit: Mapped[int | None] = mapped_column(Integer)
    per_customer_limit: Mapped[int | None] = mapped_column(Integer)
    used_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    starts_on: Mapped[date | None] = mapped_column(Date)
    expires_on: Mapped[date | None] = mapped_column(Date)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_by: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        CheckConstraint("discount_type IN ('percentage','amount')", name="type_valid"),
        CheckConstraint("value > 0 AND (discount_type <> 'percentage' OR value <= 100)", name="value_valid"),
    )


class CouponEligibility(Base):
    __tablename__ = "coupon_eligibility"
    coupon_id: Mapped[str] = mapped_column(ForeignKey("coupons.id", ondelete="CASCADE"), primary_key=True)
    target_type: Mapped[str] = mapped_column(Text, primary_key=True)  # category | product
    target_id: Mapped[str] = mapped_column(Text, primary_key=True)


class CouponRedemption(Base):
    __tablename__ = "coupon_redemptions"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    coupon_id: Mapped[str] = mapped_column(ForeignKey("coupons.id"), nullable=False)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), nullable=False)
    order_id: Mapped[str] = mapped_column(Text, nullable=False)
    discount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    released_at: Mapped[datetime | None] = mapped_column(TZ)  # set when the order is cancelled/expired so the use is given back
    redeemed_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())

    __table_args__ = (UniqueConstraint("coupon_id", "order_id", name="uq_redemption_coupon_order"), Index("ix_redemptions_coupon_customer", "coupon_id", "customer_id"))


class AbandonedCart(Base):
    __tablename__ = "abandoned_carts"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    cart_id: Mapped[str] = mapped_column(ForeignKey("carts.id", ondelete="CASCADE"), nullable=False, unique=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), nullable=False)
    state: Mapped[str] = mapped_column(Text, nullable=False, default="abandoned")  # abandoned | offered | recovered | expired
    value_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    first_abandoned_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    recovered_order_id: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (CheckConstraint("state IN ('abandoned','offered','recovered','expired')", name="state_valid"),)


class CartOffer(Base):
    __tablename__ = "cart_offers"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    abandoned_cart_id: Mapped[str] = mapped_column(ForeignKey("abandoned_carts.id", ondelete="CASCADE"), nullable=False)
    discount_type: Mapped[str] = mapped_column(Text, nullable=False)
    value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    discount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    discounted_total_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    state: Mapped[str] = mapped_column(Text, nullable=False, default="queued")  # queued | sent | failed | expired | redeemed
    notification_id: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str | None] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(TZ, nullable=False)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())

    __table_args__ = (
        CheckConstraint("discount_type IN ('percentage','amount')", name="type_valid"),
        CheckConstraint("state IN ('queued','sent','failed','expired','redeemed')", name="state_valid"),
    )


class QuoteRequest(Base):
    __tablename__ = "quote_requests"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    reference: Mapped[str] = mapped_column(Text, nullable=False, unique=True)  # BQ-####
    customer_id: Mapped[str | None] = mapped_column(ForeignKey("customers.id", ondelete="SET NULL"))
    company: Mapped[str] = mapped_column(Text, nullable=False)
    contact_name: Mapped[str] = mapped_column(Text, nullable=False)
    phone: Mapped[str] = mapped_column(Text, nullable=False)
    email: Mapped[str] = mapped_column(Text, nullable=False)
    gstin: Mapped[str | None] = mapped_column(Text)
    product_id: Mapped[str | None] = mapped_column(ForeignKey("products.id", ondelete="SET NULL"))
    product_name: Mapped[str | None] = mapped_column(Text)  # snapshot
    custom_build: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    timeline: Mapped[str] = mapped_column(Text, nullable=False, default="flexible")
    delivery_location: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(Text, nullable=False, default="new")  # new | quoted | closed
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())

    __table_args__ = (
        CheckConstraint("status IN ('new','quoted','closed')", name="status_valid"),
        CheckConstraint("quantity >= 1", name="qty_positive"),
        Index("ix_quotes_status_created", "status", "created_at"),
        Index("ix_quotes_email", text("lower(email)")),
    )


class QuoteItem(Base):
    """One requested product (or custom build) on a bulk quote. `quote_requests.quantity` holds the total across items."""

    __tablename__ = "quote_items"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    quote_id: Mapped[str] = mapped_column(ForeignKey("quote_requests.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[str | None] = mapped_column(ForeignKey("products.id", ondelete="SET NULL"))
    product_name: Mapped[str] = mapped_column(Text, nullable=False)  # snapshot
    custom_build: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    __table_args__ = (CheckConstraint("quantity >= 1", name="qty_positive"), Index("ix_quote_items_quote", "quote_id", "sort_order"))


class QuoteResponse(Base):
    __tablename__ = "quote_responses"
    quote_id: Mapped[str] = mapped_column(ForeignKey("quote_requests.id", ondelete="CASCADE"), primary_key=True)
    unit_price_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    valid_until: Mapped[date] = mapped_column(Date, nullable=False)
    terms: Mapped[str] = mapped_column(Text, nullable=False, default="")
    responded_by: Mapped[str | None] = mapped_column(Text)
    responded_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())


class Order(Base):
    """Created by checkout in `placed` / payment `pending`; the workflow lives in modules/orders (M05), payment in M06.

    A replacement order (`kind='replacement'`) is a zero-value order linked to the original; it needs no payment."""

    __tablename__ = "orders"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    order_number: Mapped[str] = mapped_column(Text, nullable=False, unique=True)  # ZP-######
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False, default="sale", server_default="sale")  # sale | replacement
    replaces_order_id: Mapped[str | None] = mapped_column(ForeignKey("orders.id"))
    status: Mapped[str] = mapped_column(Text, nullable=False, default="placed")
    payment_status: Mapped[str] = mapped_column(Text, nullable=False, default="pending")
    supply_type: Mapped[str] = mapped_column(Text, nullable=False)  # intra_state | inter_state
    shipping_address: Mapped[dict] = mapped_column(JSONB, nullable=False)  # immutable snapshots
    billing_address: Mapped[dict] = mapped_column(JSONB, nullable=False)
    gstin: Mapped[str | None] = mapped_column(Text)
    is_b2b: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    has_preorder: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    subtotal_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    discount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    shipping_paise: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    taxable_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    cgst_paise: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    sgst_paise: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    igst_paise: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    tax_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    total_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    shipping_taxable_paise: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    coupon_id: Mapped[str | None] = mapped_column(Text)
    coupon_code: Mapped[str | None] = mapped_column(Text)
    offer_id: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    channel: Mapped[str] = mapped_column(Text, nullable=False, default="web")
    idempotency_key: Mapped[str] = mapped_column(Text, nullable=False)
    request_hash: Mapped[str] = mapped_column(Text, nullable=False)
    payment_deadline: Mapped[datetime] = mapped_column(TZ, nullable=False)
    cancel_reason: Mapped[str | None] = mapped_column(Text)
    placed_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    paid_at: Mapped[datetime | None] = mapped_column(TZ)
    delivered_at: Mapped[datetime | None] = mapped_column(TZ)
    cancelled_at: Mapped[datetime | None] = mapped_column(TZ)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    __table_args__ = (
        UniqueConstraint("customer_id", "idempotency_key", name="uq_orders_customer_idempotency"),
        CheckConstraint("status IN ('placed','processing','packed','shipped','delivered','cancelled','replaced')", name="status_valid"),
        CheckConstraint("payment_status IN ('pending','paid','failed','expired','not_required')", name="payment_status_valid"),
        CheckConstraint("kind IN ('sale','replacement')", name="kind_valid"),
        Index("ix_orders_customer_placed", "customer_id", "placed_at"),
        Index("ix_orders_status_placed", "status", "placed_at"),
        Index("ix_orders_unpaid_deadline", "payment_deadline", postgresql_where=text("status = 'placed' AND payment_status = 'pending'")),
    )


class OrderLine(Base):
    __tablename__ = "order_lines"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), nullable=False)
    sku: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    image_url: Mapped[str | None] = mapped_column(Text)
    spec_snapshot: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    hsn: Mapped[str | None] = mapped_column(Text)
    gst_rate_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)  # effective price (deal applied) incl. tax if tax-inclusive
    discount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    taxable_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    cgst_paise: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    sgst_paise: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    igst_paise: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    line_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    pre_order: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    expected_on: Mapped[date | None] = mapped_column(Date)
    weight_grams: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    replacement_window_days: Mapped[int] = mapped_column(Integer, nullable=False, default=7)

    __table_args__ = (CheckConstraint("quantity > 0", name="qty_positive"), Index("ix_order_lines_order", "order_id"), Index("ix_order_lines_product", "product_id"))


class StockReservation(Base):
    __tablename__ = "stock_reservations"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    state: Mapped[str] = mapped_column(Text, nullable=False, default="held")  # held | committed | dispatched | released
    expires_at: Mapped[datetime] = mapped_column(TZ, nullable=False)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())

    __table_args__ = (
        CheckConstraint("state IN ('held','committed','dispatched','released')", name="state_valid"),
        Index("ix_reservations_order", "order_id"),
        Index("ix_reservations_held_expiry", "expires_at", postgresql_where=text("state = 'held'")),
    )
