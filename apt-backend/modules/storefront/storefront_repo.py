"""Database access for the storefront (ORM): versioned homepage content, visible categories, active deals and site settings."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from schemas.auth_schema import StaffMember
from schemas.catalogue_schema import Category, Deal, Product, SiteSetting, StorefrontVersion


class StorefrontRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    def flush(self) -> None:
        self.s.flush()

    # ── versioned content ──
    def active_version(self, type_: str) -> StorefrontVersion | None:
        return self.s.execute(select(StorefrontVersion).where(StorefrontVersion.type == type_, StorefrontVersion.state == "active")).scalar_one_or_none()

    def draft_version(self, type_: str) -> StorefrontVersion | None:
        return self.s.execute(select(StorefrontVersion).where(StorefrontVersion.type == type_, StorefrontVersion.state == "draft")).scalar_one_or_none()

    def next_version(self, type_: str) -> int:
        return (self.s.execute(select(func.max(StorefrontVersion.version)).where(StorefrontVersion.type == type_)).scalar() or 0) + 1

    def versions(self, type_: str) -> list[StorefrontVersion]:
        return list(self.s.execute(select(StorefrontVersion).where(StorefrontVersion.type == type_).order_by(StorefrontVersion.version.desc())).scalars())

    def add_version(self, row: StorefrontVersion) -> None:
        self.s.add(row)
        self.s.flush()

    def delete_version(self, row: StorefrontVersion) -> None:
        self.s.delete(row)
        self.s.flush()

    def get_staff(self, staff_id: str) -> StaffMember | None:
        return self.s.get(StaffMember, staff_id)

    # ── categories and products used by the homepage ──
    def visible_categories(self) -> dict[str, Category]:
        return {c.id: c for c in self.s.execute(select(Category).where(Category.visible)).scalars()}

    def home_categories(self) -> list[Category]:
        return list(self.s.execute(select(Category).where(Category.visible, Category.show_on_home).order_by(Category.sort_order, Category.name)).scalars())

    def visible_category_slug_exists(self, slug: str) -> bool:
        return self.s.execute(select(Category.id).where(Category.slug == slug, Category.visible)).first() is not None

    def visible_category_id_exists(self, category_id: str) -> bool:
        return self.s.execute(select(Category.id).where(Category.id == category_id, Category.visible)).first() is not None

    def on_sale_product_exists(self, slug_or_id: str) -> bool:
        return self.s.execute(select(Product.id).where(or_(Product.slug == slug_or_id, Product.id == slug_or_id), Product.publication == "on_sale")).first() is not None

    # ── deals and settings ──
    def active_deals(self, now: datetime, placement: str | None = None) -> list[Deal]:
        stmt = select(Deal).join(Product, Product.id == Deal.product_id).where(Product.publication == "on_sale", Deal.active, Deal.starts_at <= now, Deal.ends_at >= now)
        if placement:
            stmt = stmt.where(Deal.placement == placement)
        return list(self.s.execute(stmt.order_by(Deal.ends_at.asc(), Deal.id)).scalars())

    def setting(self, key: str) -> Any:
        row = self.s.get(SiteSetting, key)
        return row.value if row else None
