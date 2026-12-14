"""Database access for bulk price tiers (ORM)."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from schemas.auth_schema import Customer
from schemas.b2b_schema import PriceTier
from schemas.catalogue_schema import Product


class B2BRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    def customer_account_type(self, customer_id: str) -> str | None:
        c = self.s.get(Customer, customer_id)
        return c.account_type if c else None

    def get_product(self, product_id: str) -> Product | None:
        return self.s.get(Product, product_id)

    def find_product(self, id_or_slug: str) -> Product | None:
        return self.s.get(Product, id_or_slug) or self.s.execute(select(Product).where(Product.slug == id_or_slug)).scalar_one_or_none()

    def tiers_for_products(self, product_ids: list[str]) -> list[PriceTier]:
        return list(self.s.execute(select(PriceTier).where(PriceTier.product_id.in_(product_ids)).order_by(PriceTier.product_id, PriceTier.min_quantity)).scalars())

    def tiers_for_product(self, product_id: str) -> list[PriceTier]:
        return list(self.s.execute(select(PriceTier).where(PriceTier.product_id == product_id).order_by(PriceTier.min_quantity)).scalars())

    def replace_tiers(self, product_id: str, new_tiers: list[PriceTier]) -> None:
        for t in self.tiers_for_product(product_id):
            self.s.delete(t)
        self.s.flush()
        for t in new_tiers:
            self.s.add(t)
        self.s.flush()
