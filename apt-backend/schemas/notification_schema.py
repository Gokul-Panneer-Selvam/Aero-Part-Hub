"""M10 tables: marketing consent, email suppression, push devices and broadcasts. (The outbox itself is `notifications`.)"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, Index, Integer, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from schemas.base_schema import Base
from schemas.catalogue_schema import TZ


class NotificationPreference(Base):
    """Promotional opt-in per channel. A customer with no row follows MARKETING_DEFAULT_OPT_IN. Order and shipping messages are not affected."""

    __tablename__ = "notification_preferences"
    customer_id: Mapped[str] = mapped_column(Text, primary_key=True)
    marketing_email: Mapped[bool] = mapped_column(Boolean, nullable=False)
    marketing_push: Mapped[bool] = mapped_column(Boolean, nullable=False)
    marketing_whatsapp: Mapped[bool] = mapped_column(Boolean, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now(), onupdate=func.now())


class ConsentEvent(Base):
    """The opt-in / opt-out record: who changed which channel to what, when and how."""

    __tablename__ = "consent_events"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    customer_id: Mapped[str] = mapped_column(Text, nullable=False)
    channel: Mapped[str] = mapped_column(Text, nullable=False)  # email | push | whatsapp
    granted: Mapped[bool] = mapped_column(Boolean, nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False)  # profile | unsubscribe_link | complaint | admin
    at: Mapped[datetime] = mapped_column(TZ, server_default=func.clock_timestamp())

    __table_args__ = (Index("ix_consent_customer", "customer_id", "at"),)


class EmailSuppression(Base):
    """An address that bounced hard or complained: no promotional email goes there again."""

    __tablename__ = "email_suppressions"
    email: Mapped[str] = mapped_column(Text, primary_key=True)  # lower-cased
    reason: Mapped[str] = mapped_column(Text, nullable=False)  # bounce | complaint
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())


class PushDevice(Base):
    __tablename__ = "push_devices"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    owner_type: Mapped[str] = mapped_column(Text, nullable=False)  # customer | staff
    owner_id: Mapped[str] = mapped_column(Text, nullable=False)
    token: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    platform: Mapped[str] = mapped_column(Text, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())

    __table_args__ = (
        CheckConstraint("owner_type IN ('customer','staff')", name="owner_type_valid"),
        CheckConstraint("platform IN ('ios','android','web')", name="platform_valid"),
        Index("ix_push_devices_owner", "owner_type", "owner_id", "active"),
    )


class Broadcast(Base):
    __tablename__ = "broadcasts"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    subject: Mapped[str] = mapped_column(Text, nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    cta_url: Mapped[str] = mapped_column(Text, nullable=False)
    details: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)  # offer lines shown in every channel
    valid_until: Mapped[str | None] = mapped_column(Text)
    channels: Mapped[list] = mapped_column(JSONB, nullable=False)
    audience: Mapped[dict] = mapped_column(JSONB, nullable=False)
    deal_id: Mapped[str | None] = mapped_column(Text)
    coupon_id: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="scheduled")  # scheduled | sent | cancelled
    scheduled_for: Mapped[datetime | None] = mapped_column(TZ)
    audience_size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_by: Mapped[str | None] = mapped_column(Text)
    idempotency_key: Mapped[str | None] = mapped_column(Text, unique=True)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    sent_at: Mapped[datetime | None] = mapped_column(TZ)
    cancelled_at: Mapped[datetime | None] = mapped_column(TZ)

    __table_args__ = (
        CheckConstraint("status IN ('scheduled','sent','cancelled')", name="status_valid"),
        Index("ix_broadcasts_due", "status", "scheduled_for"),
        Index("ix_broadcasts_created", "created_at"),
    )
