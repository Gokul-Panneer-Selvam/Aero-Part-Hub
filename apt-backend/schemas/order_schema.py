"""M05 tables: order timeline and notes, invoices, shipments, replacement requests and their evidence photos."""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import BigInteger, CheckConstraint, Date, ForeignKey, Index, Integer, LargeBinary, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from schemas.base_schema import Base
from schemas.catalogue_schema import TZ


class OrderEvent(Base):
    """Immutable lifecycle history. `from_status` is null for the placement event."""

    __tablename__ = "order_events"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    from_status: Mapped[str | None] = mapped_column(Text)
    to_status: Mapped[str] = mapped_column(Text, nullable=False)
    actor_type: Mapped[str] = mapped_column(Text, nullable=False, default="system")  # system | staff | customer
    actor_id: Mapped[str | None] = mapped_column(Text)
    actor_name: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    at: Mapped[datetime] = mapped_column(TZ, server_default=func.clock_timestamp())

    __table_args__ = (Index("ix_order_events_order", "order_id", "at"),)


class OrderNote(Base):
    """Internal staff comments; never returned to customers."""

    __tablename__ = "order_notes"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    staff_id: Mapped[str] = mapped_column(Text, nullable=False)
    staff_name: Mapped[str] = mapped_column(Text, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.clock_timestamp())

    __table_args__ = (Index("ix_order_notes_order", "order_id"),)


class InvoiceCounter(Base):
    """One row per financial year. Incremented under a row lock, so numbers are consecutive (a rollback leaves no gap)."""

    __tablename__ = "invoice_counters"
    financial_year: Mapped[str] = mapped_column(Text, primary_key=True)  # 26-27
    last_number: Mapped[int] = mapped_column(Integer, nullable=False)


class Invoice(Base):
    """Immutable after issue: everything printed comes from `snapshot`, never from live rows."""

    __tablename__ = "invoices"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    number: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"), nullable=False, unique=True)
    financial_year: Mapped[str] = mapped_column(Text, nullable=False)
    total_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)
    issued_at: Mapped[datetime] = mapped_column(TZ, nullable=False)


class Shipment(Base):
    __tablename__ = "shipments"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False, default="forward")  # forward | reverse_pickup
    replacement_id: Mapped[str | None] = mapped_column(Text)  # set for a reverse pickup
    carrier: Mapped[str] = mapped_column(Text, nullable=False)
    carrier_name: Mapped[str | None] = mapped_column(Text)
    awb: Mapped[str] = mapped_column(Text, nullable=False)
    tracking_url: Mapped[str | None] = mapped_column(Text)
    dispatch_date: Mapped[date | None] = mapped_column(Date)
    expected_delivery_date: Mapped[date | None] = mapped_column(Date)
    remarks: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    last_notified_at: Mapped[datetime | None] = mapped_column(TZ)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="shipped")
    packages: Mapped[list] = mapped_column(JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb"))
    label: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)  # carrier label PDF, when the carrier supplies one
    label_content_type: Mapped[str | None] = mapped_column(Text)
    last_polled_at: Mapped[datetime | None] = mapped_column(TZ)
    created_by: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())

    __table_args__ = (
        CheckConstraint("kind IN ('forward','reverse_pickup')", name="kind_valid"),
        CheckConstraint("status IN ('shipped','in_transit','out_for_delivery','delivered','exception','rto')", name="status_valid"),
        UniqueConstraint("carrier", "awb", name="uq_shipments_carrier_awb"),
        Index("uq_shipments_one_forward_per_order", "order_id", unique=True, postgresql_where=text("kind = 'forward'")),
        Index("ix_shipments_order", "order_id"),
        Index("ix_shipments_open_poll", "last_polled_at", postgresql_where=text("status NOT IN ('delivered','rto')")),
    )


class ShipmentEvent(Base):
    __tablename__ = "shipment_events"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    shipment_id: Mapped[str] = mapped_column(ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    location: Mapped[str] = mapped_column(Text, nullable=False, default="")
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    source: Mapped[str] = mapped_column(Text, nullable=False, default="manual")  # manual | carrier
    source_event_id: Mapped[str | None] = mapped_column(Text)  # carrier event id, used to drop duplicates
    occurred_at: Mapped[datetime] = mapped_column(TZ, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(TZ, server_default=func.clock_timestamp())

    __table_args__ = (UniqueConstraint("shipment_id", "source_event_id", name="uq_shipment_events_source"), Index("ix_shipment_events_shipment", "shipment_id", "occurred_at"))


class ReplacementRequest(Base):
    __tablename__ = "replacement_requests"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    reference: Mapped[str] = mapped_column(Text, nullable=False, unique=True)  # RPL-####
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"), nullable=False)
    order_line_id: Mapped[str] = mapped_column(ForeignKey("order_lines.id"), nullable=False)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="requested")
    customer_message: Mapped[str] = mapped_column(Text, nullable=False, default="")  # what staff tell the customer
    internal_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    history: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    replacement_order_id: Mapped[str | None] = mapped_column(ForeignKey("orders.id"))
    reviewed_by: Mapped[str | None] = mapped_column(Text)
    decided_at: Mapped[datetime | None] = mapped_column(TZ)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())

    __table_args__ = (
        CheckConstraint("status IN ('requested','information_needed','approved','stock_waiting','rejected','fulfilled')", name="status_valid"),
        CheckConstraint("quantity >= 1", name="qty_positive"),
        Index("uq_replacements_one_open_per_line", "order_line_id", unique=True, postgresql_where=text("status IN ('requested','information_needed','approved','stock_waiting')")),
        Index("ix_replacements_status_created", "status", "created_at"),
        Index("ix_replacements_order", "order_id"),
    )


class ReplacementEvidence(Base):
    """Photos attached to a request. Stored in private object storage (older rows: in the database) and served only to the owner and order staff through short-lived signed links."""

    __tablename__ = "replacement_evidence"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), nullable=False)
    replacement_id: Mapped[str | None] = mapped_column(ForeignKey("replacement_requests.id", ondelete="CASCADE"))
    content_type: Mapped[str] = mapped_column(Text, nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    data: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)  # legacy rows only; new photos go to object storage
    storage_key: Mapped[str | None] = mapped_column(Text)  # private object key, e.g. evidence/<customer>/<id>.jpg
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())

    __table_args__ = (Index("ix_replacement_evidence_request", "replacement_id"),)
