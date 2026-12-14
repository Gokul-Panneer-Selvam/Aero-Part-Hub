"""M06 tables: payment attempts and verified provider events. No card data is ever stored (PCI DSS: SAQ-A scope)."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Index, Integer, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from schemas.base_schema import Base
from schemas.catalogue_schema import TZ


class Payment(Base):
    """One attempt = one gateway order. Several attempts can exist for an order while it is inside its payment window."""

    __tablename__ = "payments"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    provider: Mapped[str] = mapped_column(Text, nullable=False)
    provider_order_id: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    provider_payment_id: Mapped[str | None] = mapped_column(Text)
    amount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(Text, nullable=False, default="INR")
    status: Mapped[str] = mapped_column(Text, nullable=False, default="created")  # created | pending | paid | failed | expired
    method: Mapped[str | None] = mapped_column(Text)  # upi | card | netbanking | wallet ... as reported by the provider
    failure_code: Mapped[str | None] = mapped_column(Text)
    failure_message: Mapped[str | None] = mapped_column(Text)
    attempt: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    # money-handling cases a person must look at (there is no automatic refund): amount_mismatch | late_capture | duplicate_payment | refunded_at_provider
    review_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now(), onupdate=func.now())
    paid_at: Mapped[datetime | None] = mapped_column(TZ)

    __table_args__ = (
        CheckConstraint("status IN ('created','pending','paid','failed','expired')", name="status_valid"),
        CheckConstraint("amount_paise > 0", name="amount_positive"),
        UniqueConstraint("order_id", "attempt", name="uq_payments_order_attempt"),
        Index("ix_payments_order", "order_id", "created_at"),
        Index("ix_payments_status_created", "status", "created_at"),
        Index("ix_payments_provider_payment", "provider_payment_id"),
    )


class PaymentEvent(Base):
    """Every verified inbound provider event, kept once (unique provider + event id) with a sanitised payload."""

    __tablename__ = "payment_events"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    provider: Mapped[str] = mapped_column(Text, nullable=False)
    event_id: Mapped[str] = mapped_column(Text, nullable=False)
    event_type: Mapped[str] = mapped_column(Text, nullable=False)
    payment_id: Mapped[str | None] = mapped_column(ForeignKey("payments.id", ondelete="SET NULL"))
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    result: Mapped[str] = mapped_column(Text, nullable=False, default="")
    received_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())

    __table_args__ = (UniqueConstraint("provider", "event_id", name="uq_payment_events_provider_event"),)
