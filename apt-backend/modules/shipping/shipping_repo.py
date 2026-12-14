"""Database access for shipping (ORM): product dimensions for the weight calculation and shipments for tracking."""
from __future__ import annotations

from typing import Any, Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from schemas.catalogue_schema import Product
from schemas.order_schema import Shipment


class ShippingRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    def product_dimensions(self, product_id: str) -> Any:
        """(weight_grams, length_cm, width_cm, height_cm) of one product."""
        return self.s.execute(select(Product.weight_grams, Product.length_cm, Product.width_cm, Product.height_cm).where(Product.id == product_id)).one()

    def dimensions_by_product(self, product_ids: Iterable[str]) -> dict[str, Any]:
        rows = self.s.execute(select(Product.id, Product.weight_grams, Product.length_cm, Product.width_cm, Product.height_cm).where(Product.id.in_(list(product_ids)))).all()
        return {r.id: r for r in rows}

    def open_shipment_ids(self, carrier_code: str, final_statuses: Iterable[str], limit: int) -> list[str]:
        """Not-yet-delivered shipments, least recently polled first."""
        stmt = (
            select(Shipment.id).where(Shipment.carrier == carrier_code, Shipment.status.not_in(list(final_statuses)))
            .order_by(Shipment.last_polled_at.asc().nullsfirst(), Shipment.created_at).limit(limit)
        )
        return list(self.s.execute(stmt).scalars())

    def get_shipment(self, shipment_id: str) -> Shipment | None:
        return self.s.get(Shipment, shipment_id)

    def shipment_id_by_awb(self, carrier_code: str, awb: str) -> str | None:
        return self.s.execute(select(Shipment.id).where(Shipment.carrier == carrier_code, Shipment.awb == awb)).scalar_one_or_none()
