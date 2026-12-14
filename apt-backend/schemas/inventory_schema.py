"""M09 tables: incoming purchases, stock alerts, back-in-stock subscriptions and bulk product imports."""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, Integer, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from schemas.base_schema import Base
from schemas.catalogue_schema import TZ


class IncomingPurchase(Base):
    """Stock on order. Creating one changes no stock; receiving it adds the quantity once, through the ledger."""

    __tablename__ = "incoming_purchases"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    expected_on: Mapped[date] = mapped_column(Date, nullable=False)
    reference: Mapped[str | None] = mapped_column(Text)
    supplier: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="ordered")  # ordered | received | cancelled
    alert_id: Mapped[str | None] = mapped_column(Text)
    received_quantity: Mapped[int | None] = mapped_column(Integer)
    received_at: Mapped[datetime | None] = mapped_column(TZ)
    created_by: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    __table_args__ = (
        CheckConstraint("status IN ('ordered','received','cancelled')", name="status_valid"),
        CheckConstraint("quantity > 0", name="qty_positive"),
        Index("ix_incoming_product_status", "product_id", "status"),
    )


class StockAlert(Base):
    """action_needed -> ordered -> fulfilled. A product that falls low again gets a new alert."""

    __tablename__ = "stock_alerts"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    state: Mapped[str] = mapped_column(Text, nullable=False, default="action_needed")
    available_at_open: Mapped[int] = mapped_column(Integer, nullable=False)
    threshold_at_open: Mapped[int] = mapped_column(Integer, nullable=False)
    incoming_id: Mapped[str | None] = mapped_column(Text)
    opened_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    resolved_at: Mapped[datetime | None] = mapped_column(TZ)

    __table_args__ = (
        CheckConstraint("state IN ('action_needed','ordered','fulfilled')", name="state_valid"),
        Index("uq_stock_alerts_one_active", "product_id", unique=True, postgresql_where=text("state IN ('action_needed','ordered')")),
        Index("ix_stock_alerts_state_opened", "state", "opened_at"),
    )


class BackInStockSubscription(Base):
    """"Notify me when available": an email address, no account needed. Notified once per availability cycle."""

    __tablename__ = "back_in_stock_subscriptions"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    email: Mapped[str] = mapped_column(Text, nullable=False)  # stored lower-cased
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    notified_at: Mapped[datetime | None] = mapped_column(TZ)

    __table_args__ = (Index("uq_back_in_stock_waiting", "product_id", "email", unique=True, postgresql_where=text("notified_at IS NULL")),)


class ProductImport(Base):
    """A bulk upload in progress: the validated CSV rows, then the matched images, then the commit."""

    __tablename__ = "product_imports"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="previewed")  # previewed | committed
    rows: Mapped[list] = mapped_column(JSONB, nullable=False)
    images: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)  # filename -> stored url
    warnings: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    result: Mapped[dict | None] = mapped_column(JSONB)
    created_by: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    committed_at: Mapped[datetime | None] = mapped_column(TZ)

    __table_args__ = (CheckConstraint("status IN ('previewed','committed')", name="status_valid"),)
