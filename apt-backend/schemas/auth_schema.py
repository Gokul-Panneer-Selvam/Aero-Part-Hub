"""M03 tables: identity, sessions, OTP, staff, wishlist, outbound notifications. Registered via schemas.catalogue_schema."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from schemas.base_schema import Base
from schemas.catalogue_schema import TZ


class Customer(Base):
    __tablename__ = "customers"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    full_name: Mapped[str] = mapped_column(Text, nullable=False)
    email: Mapped[str] = mapped_column(Text, nullable=False)  # stored lower-cased
    email_verified_at: Mapped[datetime | None] = mapped_column(TZ)
    password_hash: Mapped[str | None] = mapped_column(Text)  # null for passwordless / Google-only accounts
    phone: Mapped[str | None] = mapped_column(Text)
    alternate_phone: Mapped[str | None] = mapped_column(Text)
    account_type: Mapped[str] = mapped_column(Text, nullable=False, default="b2c")  # b2c | b2b (auto-tag, FR-028)
    gstin: Mapped[str | None] = mapped_column(Text)
    notification_channel: Mapped[str] = mapped_column(Text, nullable=False, default="email")  # email | whatsapp
    status: Mapped[str] = mapped_column(Text, nullable=False, default="active")
    last_login_at: Mapped[datetime | None] = mapped_column(TZ)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("uq_customers_lower_email", text("lower(email)"), unique=True),
        CheckConstraint("account_type IN ('b2c','b2b')", name="account_type_valid"),
        CheckConstraint("notification_channel IN ('email','whatsapp')", name="channel_valid"),
    )


class Address(Base):
    __tablename__ = "addresses"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), nullable=False)
    recipient: Mapped[str] = mapped_column(Text, nullable=False)
    phone: Mapped[str] = mapped_column(Text, nullable=False)
    line1: Mapped[str] = mapped_column(Text, nullable=False)
    line2: Mapped[str] = mapped_column(Text, nullable=False, default="")
    city: Mapped[str] = mapped_column(Text, nullable=False)
    state: Mapped[str] = mapped_column(Text, nullable=False)
    state_code: Mapped[str] = mapped_column(Text, nullable=False)  # GST state code, drives place-of-supply (M05)
    postal_code: Mapped[str] = mapped_column(Text, nullable=False)
    type: Mapped[str] = mapped_column(Text, nullable=False, default="home")
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    deleted_at: Mapped[datetime | None] = mapped_column(TZ)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())

    __table_args__ = (
        CheckConstraint("type IN ('home','office','warehouse','other')", name="type_valid"),
        Index("ix_addresses_customer", "customer_id", postgresql_where=text("deleted_at IS NULL")),
        Index("uq_addresses_one_default", "customer_id", unique=True, postgresql_where=text("is_default AND deleted_at IS NULL")),
    )


class StaffMember(Base):
    __tablename__ = "staff_members"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    full_name: Mapped[str] = mapped_column(Text, nullable=False)
    email: Mapped[str] = mapped_column(Text, nullable=False)
    password_hash: Mapped[str | None] = mapped_column(Text)
    state: Mapped[str] = mapped_column(Text, nullable=False, default="invited")  # invited | active | deactivated
    invited_by: Mapped[str | None] = mapped_column(Text)
    invited_at: Mapped[datetime | None] = mapped_column(TZ)
    password_set_at: Mapped[datetime | None] = mapped_column(TZ)
    last_login_at: Mapped[datetime | None] = mapped_column(TZ)
    last_active_at: Mapped[datetime | None] = mapped_column(TZ)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("uq_staff_lower_email", text("lower(email)"), unique=True),
        CheckConstraint("state IN ('invited','active','deactivated')", name="state_valid"),
    )


class StaffRole(Base):
    __tablename__ = "staff_roles"
    staff_id: Mapped[str] = mapped_column(ForeignKey("staff_members.id", ondelete="CASCADE"), primary_key=True)
    role: Mapped[str] = mapped_column(Text, primary_key=True)

    __table_args__ = (CheckConstraint("role IN ('owner_admin','inventory_manager','order_manager','support')", name="role_valid"),)


class AuthSession(Base):
    __tablename__ = "sessions"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    realm: Mapped[str] = mapped_column(Text, nullable=False)  # customer | staff
    subject_id: Mapped[str] = mapped_column(Text, nullable=False)
    token_hash: Mapped[str] = mapped_column(Text, nullable=False, unique=True)  # SHA-256 of the current refresh token
    previous_token_hash: Mapped[str | None] = mapped_column(Text, index=True)  # the refresh token before the last rotation (reuse detection)
    rotated_at: Mapped[datetime | None] = mapped_column(TZ)
    client: Mapped[str] = mapped_column(Text, nullable=False, default="web")  # web | mobile
    remember: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    ip: Mapped[str | None] = mapped_column(Text)
    user_agent: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(TZ, nullable=False)  # idle expiry (slides forward)
    absolute_expires_at: Mapped[datetime] = mapped_column(TZ, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(TZ)

    __table_args__ = (
        CheckConstraint("realm IN ('customer','staff')", name="realm_valid"),
        Index("ix_sessions_subject", "realm", "subject_id", postgresql_where=text("revoked_at IS NULL")),
    )


class OtpChallenge(Base):
    __tablename__ = "otp_challenges"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    purpose: Mapped[str] = mapped_column(Text, nullable=False)  # register | login | email_change | google_link | storefront_apply
    realm: Mapped[str] = mapped_column(Text, nullable=False)
    subject_id: Mapped[str | None] = mapped_column(Text)
    email: Mapped[str] = mapped_column(Text, nullable=False)
    code_hash: Mapped[str] = mapped_column(Text, nullable=False)
    payload: Mapped[dict | None] = mapped_column(JSONB)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)  # failures since last cooldown
    total_failures: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    resend_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    expires_at: Mapped[datetime] = mapped_column(TZ, nullable=False)
    resend_available_at: Mapped[datetime] = mapped_column(TZ, nullable=False)
    cooldown_until: Mapped[datetime | None] = mapped_column(TZ)
    consumed_at: Mapped[datetime | None] = mapped_column(TZ)
    decoy: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)  # anti-enumeration: no code was sent
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())

    __table_args__ = (Index("ix_otp_email_created", "email", "created_at"),)


class AuthToken(Base):
    """Single-use link tokens: password reset (1h), staff setup (72h), registration continuation (30m)."""

    __tablename__ = "auth_tokens"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    kind: Mapped[str] = mapped_column(Text, nullable=False)  # password_reset | staff_setup | registration
    realm: Mapped[str] = mapped_column(Text, nullable=False)
    subject_id: Mapped[str | None] = mapped_column(Text)
    email: Mapped[str] = mapped_column(Text, nullable=False)
    token_hash: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(TZ, nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(TZ)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())


class LoginAttempt(Base):
    """Per-identifier lockout state, keyed by hash(realm:email) whether or not the account exists (no enumeration)."""

    __tablename__ = "login_attempts"
    key: Mapped[str] = mapped_column(Text, primary_key=True)
    failures: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(TZ)
    last_failure_at: Mapped[datetime | None] = mapped_column(TZ)


class OAuthIdentity(Base):
    __tablename__ = "oauth_identities"
    provider: Mapped[str] = mapped_column(Text, primary_key=True)
    subject: Mapped[str] = mapped_column(Text, primary_key=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), nullable=False)
    email: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())


class WishlistItem(Base):
    __tablename__ = "wishlist_items"
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), primary_key=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), primary_key=True)
    added_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())


class Notification(Base):
    """Outbound message queue (email now; WhatsApp/push arrive with M10). Sent after commit by a background dispatcher."""

    __tablename__ = "notifications"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    template: Mapped[str] = mapped_column(Text, nullable=False)
    channel: Mapped[str] = mapped_column(Text, nullable=False, default="email")
    recipient: Mapped[str] = mapped_column(Text, nullable=False)
    params: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="queued")  # queued | sent | failed
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text)
    provider_message_id: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str] = mapped_column(Text, nullable=False, default="transactional", server_default="transactional")  # transactional | marketing
    customer_id: Mapped[str | None] = mapped_column(Text)
    broadcast_id: Mapped[str | None] = mapped_column(Text)
    next_attempt_at: Mapped[datetime | None] = mapped_column(TZ)  # retry backoff
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    sent_at: Mapped[datetime | None] = mapped_column(TZ)
    delivered_at: Mapped[datetime | None] = mapped_column(TZ)  # provider receipts
    opened_at: Mapped[datetime | None] = mapped_column(TZ)
    clicked_at: Mapped[datetime | None] = mapped_column(TZ)
    bounced_at: Mapped[datetime | None] = mapped_column(TZ)

    __table_args__ = (
        Index("ix_notifications_queue", "status", "created_at"),
        Index("ix_notifications_broadcast", "broadcast_id", "status"),
        Index("uq_notifications_broadcast_recipient", "broadcast_id", "customer_id", "channel", unique=True, postgresql_where=text("broadcast_id IS NOT NULL")),
        Index("ix_notifications_provider_message", "provider_message_id"),
    )
