"""M12 Compliance & Legal: versioned policy pages and customer privacy requests."""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, Index, Integer, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from schemas.base_schema import Base
from schemas.catalogue_schema import TZ


class PolicyVersion(Base):
    """Every edit is a new version; `published` is the one customers read, `draft` is the one being written (at most one per page)."""

    __tablename__ = "policy_versions"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    slug: Mapped[str] = mapped_column(Text, nullable=False)  # privacy | returns | shipping
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)  # markdown; the storefront must render it without raw HTML
    status: Mapped[str] = mapped_column(Text, nullable=False, default="draft")  # draft | published | archived
    change_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    effective_on: Mapped[date | None] = mapped_column(Date)
    legal_reviewed_by: Mapped[str | None] = mapped_column(Text)
    legal_reviewed_on: Mapped[date | None] = mapped_column(Date)
    created_by: Mapped[str | None] = mapped_column(Text)
    published_by: Mapped[str | None] = mapped_column(Text)
    published_at: Mapped[datetime | None] = mapped_column(TZ)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        CheckConstraint("status IN ('draft','published','archived')", name="status_valid"),
        Index("uq_policy_slug_version", "slug", "version", unique=True),
        Index("uq_policy_one_draft", "slug", unique=True, postgresql_where=text("status = 'draft'")),
        Index("uq_policy_one_published", "slug", unique=True, postgresql_where=text("status = 'published'")),
    )


class PrivacyRequest(Base):
    """A customer's request to erase their personal data (FR-078 user rights). Handled by the Owner/Admin within `due_on`."""

    __tablename__ = "privacy_requests"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    customer_id: Mapped[str | None] = mapped_column(Text)
    customer_email: Mapped[str] = mapped_column(Text, nullable=False)  # blanked when the request is completed
    kind: Mapped[str] = mapped_column(Text, nullable=False, default="erasure")
    status: Mapped[str] = mapped_column(Text, nullable=False, default="requested")  # requested | completed | rejected
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    requested_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    due_on: Mapped[date] = mapped_column(Date, nullable=False)
    handled_by: Mapped[str | None] = mapped_column(Text)
    handled_at: Mapped[datetime | None] = mapped_column(TZ)
    outcome_note: Mapped[str] = mapped_column(Text, nullable=False, default="")

    __table_args__ = (
        CheckConstraint("status IN ('requested','completed','rejected')", name="status_valid"),
        CheckConstraint("kind IN ('erasure')", name="kind_valid"),
        Index("uq_privacy_one_open", "customer_id", unique=True, postgresql_where=text("status = 'requested'")),
    )
