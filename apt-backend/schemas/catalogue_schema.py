"""Tables for modules M01 (Homepage) and M02 (Product catalogue & search).

Mirrors docs/design/er-diagram.md. Later modules add their own tables in new migrations.
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, Numeric, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from schemas.base_schema import Base

TZ = DateTime(timezone=True)


class MediaAsset(Base):
    __tablename__ = "media_assets"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    purpose: Mapped[str] = mapped_column(Text, nullable=False)  # product_image, hero_image, category_image, ...
    url: Mapped[str] = mapped_column(Text, nullable=False)
    alt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    content_type: Mapped[str | None] = mapped_column(Text)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())


class Category(Base):
    __tablename__ = "categories"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    parent_id: Mapped[str | None] = mapped_column(ForeignKey("categories.id", ondelete="RESTRICT"))
    name: Mapped[str] = mapped_column(Text, nullable=False)
    slug: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    image_url: Mapped[str | None] = mapped_column(Text)
    path: Mapped[str] = mapped_column(Text, nullable=False)  # "/cat_a/cat_b/" ids, trailing slash
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    visible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)  # enabled AND all ancestors enabled
    show_on_home: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("ix_categories_parent_sort", "parent_id", "sort_order"),
        Index("uq_categories_parent_name", text("coalesce(parent_id, '')"), text("lower(name)"), unique=True),
        Index("ix_categories_path", "path", postgresql_ops={"path": "text_pattern_ops"}),
    )


class CategorySpecField(Base):
    __tablename__ = "category_spec_fields"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    category_id: Mapped[str] = mapped_column(ForeignKey("categories.id", ondelete="CASCADE"), nullable=False)
    key: Mapped[str] = mapped_column(Text, nullable=False)
    label: Mapped[str] = mapped_column(Text, nullable=False)
    type: Mapped[str] = mapped_column(Text, nullable=False, default="text")  # numeric | enum | text
    unit: Mapped[str | None] = mapped_column(Text)
    required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    filterable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    __table_args__ = (
        UniqueConstraint("category_id", "key", name="uq_spec_fields_category_key"),
        CheckConstraint("type IN ('numeric','enum','text')", name="type_valid"),
    )


class Brand(Base):
    __tablename__ = "brands"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    slug: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now(), onupdate=func.now())

    __table_args__ = (Index("uq_brands_lower_name", text("lower(name)"), unique=True),)


class Product(Base):
    __tablename__ = "products"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    sku: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    slug: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    brand_id: Mapped[str] = mapped_column(ForeignKey("brands.id"), nullable=False)
    category_id: Mapped[str] = mapped_column(ForeignKey("categories.id"), nullable=False)
    model_number: Mapped[str] = mapped_column(Text, nullable=False, default="")
    mpn: Mapped[str] = mapped_column(Text, nullable=False, default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    use_case: Mapped[str] = mapped_column(Text, nullable=False, default="")
    selling_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    mrp_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    cost_paise: Mapped[int | None] = mapped_column(BigInteger)
    gst_rate_percent: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    hsn: Mapped[str | None] = mapped_column(Text)
    publication: Mapped[str] = mapped_column(Text, nullable=False, default="draft")  # draft | on_sale | stopped
    best_seller: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    pre_order: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    pre_order_expected_on: Mapped[date | None] = mapped_column(Date)
    replacement_window_days: Mapped[int] = mapped_column(Integer, nullable=False, default=7)
    weight_grams: Mapped[int | None] = mapped_column(Integer)  # packed weight; drives shipping quote (null -> default weight)
    length_cm: Mapped[int | None] = mapped_column(Integer)  # packed size; with the weight it gives the courier's chargeable weight
    width_cm: Mapped[int | None] = mapped_column(Integer)
    height_cm: Mapped[int | None] = mapped_column(Integer)
    compliance_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    popular_rank_override: Mapped[int | None] = mapped_column(Integer)  # manual "Popular products" ordering (FR-003)
    rating_avg: Mapped[Decimal] = mapped_column(Numeric(3, 2), nullable=False, default=0)
    rating_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    search_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    needs_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    published_at: Mapped[datetime | None] = mapped_column(TZ)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        CheckConstraint("selling_paise >= 0 AND mrp_paise >= selling_paise", name="price_valid"),
        CheckConstraint("publication IN ('draft','on_sale','stopped')", name="publication_valid"),
        Index("ix_products_category_publication", "category_id", "publication"),
        Index("ix_products_brand", "brand_id"),
        Index("ix_products_selling", "selling_paise"),
        Index("ix_products_published_at", "published_at"),
        Index("ix_products_search_fts", text("to_tsvector('simple', search_text)"), postgresql_using="gin"),
    )


class ProductSpec(Base):
    __tablename__ = "product_specs"
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), primary_key=True)
    spec_key: Mapped[str] = mapped_column(Text, primary_key=True)
    spec_field_id: Mapped[str | None] = mapped_column(ForeignKey("category_spec_fields.id", ondelete="SET NULL"))
    label: Mapped[str] = mapped_column(Text, nullable=False)
    value_text: Mapped[str] = mapped_column(Text, nullable=False)
    value_numeric: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    unit: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    __table_args__ = (Index("ix_product_specs_key_numeric", "spec_key", "value_numeric"), Index("ix_product_specs_key_text", "spec_key", "value_text"))


class ProductImage(Base):
    __tablename__ = "product_images"
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), primary_key=True)
    media_id: Mapped[str] = mapped_column(ForeignKey("media_assets.id"), primary_key=True)
    alt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class ProductRelated(Base):
    __tablename__ = "product_related"
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), primary_key=True)
    related_product_id: Mapped[str] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), primary_key=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    __table_args__ = (CheckConstraint("product_id <> related_product_id", name="not_self"),)


class ProductSlugHistory(Base):
    __tablename__ = "product_slug_history"
    slug: Mapped[str] = mapped_column(Text, primary_key=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    retired_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())


class ProductSalesStat(Base):
    """Rolling sales volume; refreshed from order_lines by the analytics job once orders exist (M05)."""

    __tablename__ = "product_sales_stats"
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), primary_key=True)
    units_30d: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now(), onupdate=func.now())


class InventoryLevel(Base):
    """Read model for stock status. Mutated only through ledger entries by the inventory module."""

    __tablename__ = "inventory_levels"
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), primary_key=True)
    on_hand: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reserved: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    threshold: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now(), onupdate=func.now())

    __table_args__ = (CheckConstraint("on_hand >= 0 AND reserved >= 0 AND reserved <= on_hand", name="stock_valid"),)


class StockLedger(Base):
    __tablename__ = "stock_ledger"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), nullable=False)
    type: Mapped[str] = mapped_column(Text, nullable=False)
    delta: Mapped[int] = mapped_column(Integer, nullable=False)
    balance_after: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    actor_type: Mapped[str] = mapped_column(Text, nullable=False, default="system")
    actor_id: Mapped[str | None] = mapped_column(Text)
    request_id: Mapped[str | None] = mapped_column(Text)
    at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())

    __table_args__ = (Index("ix_stock_ledger_product_at", "product_id", "at"),)


class Deal(Base):
    __tablename__ = "deals"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    placement: Mapped[str] = mapped_column(Text, nullable=False)  # todays_deal | week_deal | other
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), nullable=False)
    discount_type: Mapped[str] = mapped_column(Text, nullable=False)  # percentage | amount (paise)
    value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    starts_at: Mapped[datetime] = mapped_column(TZ, nullable=False)
    ends_at: Mapped[datetime] = mapped_column(TZ, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    ever_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_by: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        CheckConstraint("ends_at > starts_at", name="window_valid"),
        CheckConstraint("placement IN ('todays_deal','week_deal','other')", name="placement_valid"),
        CheckConstraint("discount_type IN ('percentage','amount')", name="discount_type_valid"),
        CheckConstraint("value > 0 AND (discount_type <> 'percentage' OR value < 100)", name="value_valid"),
        Index("ix_deals_active_window", "active", "starts_at", "ends_at"),
        Index("ix_deals_product", "product_id"),
    )


class Review(Base):
    """Published reviews are read by M02. Submission/moderation arrives with M03/M05 (verified purchase)."""

    __tablename__ = "reviews"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    customer_id: Mapped[str | None] = mapped_column(Text)  # FK added with module M03
    order_line_id: Mapped[str | None] = mapped_column(Text)  # FK added with module M05
    author_name: Mapped[str] = mapped_column(Text, nullable=False)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False, default="")
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    verified_purchase: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="published")  # pending | published | rejected
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    published_at: Mapped[datetime | None] = mapped_column(TZ)

    __table_args__ = (
        CheckConstraint("rating BETWEEN 1 AND 5", name="rating_range"),
        CheckConstraint("status IN ('pending','published','rejected')", name="status_valid"),
        Index("ix_reviews_product_status_created", "product_id", "status", "created_at"),
    )


class ReviewMedia(Base):
    """A photo or short video a customer attached to a review. Uploaded first (review_id NULL), then linked when the review is posted.
    Stored in public object storage because published reviews are public; the database keeps only the key."""

    __tablename__ = "review_media"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), nullable=False)
    review_id: Mapped[str | None] = mapped_column(ForeignKey("reviews.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(Text, nullable=False)  # image | video
    content_type: Mapped[str] = mapped_column(Text, nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    storage_key: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())

    __table_args__ = (CheckConstraint("kind IN ('image','video')", name="kind_valid"), Index("ix_review_media_review", "review_id"), Index("ix_review_media_customer_unattached", "customer_id", "review_id"))


class StorefrontVersion(Base):
    __tablename__ = "storefront_versions"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    type: Mapped[str] = mapped_column(Text, nullable=False)  # hero | home_categories
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    state: Mapped[str] = mapped_column(Text, nullable=False)  # draft | active | archived
    content: Mapped[dict | list] = mapped_column(JSONB, nullable=False)
    edited_by: Mapped[str | None] = mapped_column(Text)
    applied_by: Mapped[str | None] = mapped_column(Text)
    applied_at: Mapped[datetime | None] = mapped_column(TZ)
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        UniqueConstraint("type", "version", name="uq_storefront_type_version"),
        CheckConstraint("state IN ('draft','active','archived')", name="state_valid"),
        Index("uq_storefront_one_active", "type", unique=True, postgresql_where=text("state = 'active'")),
        Index("uq_storefront_one_draft", "type", unique=True, postgresql_where=text("state = 'draft'")),
    )


class SiteSetting(Base):
    __tablename__ = "site_settings"
    key: Mapped[str] = mapped_column(Text, primary_key=True)
    value: Mapped[dict | list] = mapped_column(JSONB, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now(), onupdate=func.now())


class AuditEvent(Base):
    """Append-only. Written in the same transaction as the change it records."""

    __tablename__ = "audit_events"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    at: Mapped[datetime] = mapped_column(TZ, server_default=func.now(), nullable=False)
    actor_id: Mapped[str | None] = mapped_column(Text)
    actor_name: Mapped[str | None] = mapped_column(Text)
    actor_roles: Mapped[str | None] = mapped_column(Text)
    module: Mapped[str] = mapped_column(Text, nullable=False)
    action: Mapped[str] = mapped_column(Text, nullable=False)
    entity_type: Mapped[str] = mapped_column(Text, nullable=False)
    entity_id: Mapped[str | None] = mapped_column(Text)
    entity_ref: Mapped[str | None] = mapped_column(Text)
    outcome: Mapped[str] = mapped_column(Text, nullable=False, default="success")
    before: Mapped[dict | None] = mapped_column(JSONB)
    after: Mapped[dict | None] = mapped_column(JSONB)
    request_id: Mapped[str | None] = mapped_column(Text)
    ip: Mapped[str | None] = mapped_column(Text)
    device: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        Index("ix_audit_at", "at"),
        Index("ix_audit_actor_at", "actor_id", "at"),
        Index("ix_audit_entity", "entity_type", "entity_id"),
    )


