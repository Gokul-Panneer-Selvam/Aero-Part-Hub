"""M11 B2B: quantity-based price tiers for business buyers (FR-076)."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Integer, Numeric, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from schemas.base_schema import Base
from schemas.catalogue_schema import TZ


class PriceTier(Base):
    """`discount_percent` off the product's selling price when a line has at least `min_quantity` units."""

    __tablename__ = "price_tiers"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    min_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    discount_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())

    __table_args__ = (
        UniqueConstraint("product_id", "min_quantity", name="uq_price_tiers_product_qty"),
        CheckConstraint("min_quantity >= 2", name="min_quantity_valid"),
        CheckConstraint("discount_percent > 0 AND discount_percent <= 90", name="discount_valid"),
    )
