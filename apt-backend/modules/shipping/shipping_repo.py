"""Database access for shipping (ORM): product dimensions for weight calculation."""
from __future__ import annotations

from typing import Any, Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from schemas.catalogue_schema import Product


class ShippingRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    def product_dimensions(self, product_id: str) -> Any:
        """(weight_grams, length_cm, width_cm, height_cm) of one product."""
        return self.s.execute(select(Product.weight_grams, Product.length_cm, Product.width_cm, Product.height_cm).where(Product.id == product_id)).one()

    def dimensions_by_product(self, product_ids: Iterable[str]) -> dict[str, Any]:
        rows = self.s.execute(select(Product.id, Product.weight_grams, Product.length_cm, Product.width_cm, Product.height_cm).where(Product.id.in_(list(product_ids)))).all()
        return {r.id: r for r in rows}
