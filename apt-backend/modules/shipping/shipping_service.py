"""Public delivery checks (FR-050, FR-052): is a PIN code served, when would it arrive and what would shipping cost."""
from __future__ import annotations

from modules.shipping.shipping_repo import ShippingRepo

from typing import Any

from sqlalchemy.orm import Session

from config import AppConfig
from modules.catalogue import catalogue_repo as catalogue_queries
from clients.shipping_client import Serviceability, ShippingCarrierFactory, ShippingSettingsService, chargeable_weight_grams, delivery_window
from utils.exceptions import InvalidQuantity, ProductNotFound


def serviceability_view(r: Serviceability) -> dict[str, Any]:
    return {
        "postalCode": r.postal_code, "serviceable": r.serviceable, "etaDays": {"min": r.eta_min, "max": r.eta_max} if r.serviceable else None,
        "estimatedDelivery": delivery_window(r.eta_min, r.eta_max) if r.serviceable else None, "reason": r.reason,
    }


def quote_view(session: Session, postal_code: str, weight_grams: int, subtotal_paise: int) -> dict[str, Any]:
    """Serviceability plus the shipping charge for a given parcel weight and goods value (a courier quote, not a reservation)."""
    carrier = ShippingCarrierFactory.create(session)
    quote = carrier.quote(weight_grams=weight_grams, postal_code=postal_code, subtotal_paise=subtotal_paise)
    view = serviceability_view(carrier.check_serviceability(postal_code))
    view.update(shippingPaise=quote.paise if quote.serviceable else None, freeShipping=quote.free, weightGrams=weight_grams,
                freeShippingThresholdPaise=ShippingSettingsService(session).get()["freeShippingThresholdPaise"], singleOption=True)
    return view


def product_delivery(session: Session, key: str, postal_code: str, quantity: int) -> dict[str, Any]:
    row = catalogue_queries.fetch_row(session, key, public=True)
    if not row:
        raise ProductNotFound()
    if quantity < 1 or quantity > AppConfig.get().max_quantity_per_line:
        raise InvalidQuantity("Choose a valid quantity.")
    p = ShippingRepo(session).product_dimensions(row["id"])
    divisor = ShippingSettingsService(session).get()["volumetricDivisor"]
    unit = chargeable_weight_grams(p.weight_grams or AppConfig.get().default_weight_grams, p.length_cm, p.width_cm, p.height_cm, divisor)
    return {"productId": row["id"], "quantity": quantity, **quote_view(session, postal_code, unit * quantity, int(row["price_paise"]) * quantity)}


def cart_weight_grams(session: Session, lines: list[Any]) -> int:
    """Chargeable weight of the active cart lines (each line has `.item.product_id` and `.quantity`)."""
    dims = ShippingRepo(session).dimensions_by_product(l.item.product_id for l in lines)
    divisor = ShippingSettingsService(session).get()["volumetricDivisor"]
    default = AppConfig.get().default_weight_grams
    return sum(chargeable_weight_grams(dims[l.item.product_id].weight_grams or default, dims[l.item.product_id].length_cm, dims[l.item.product_id].width_cm, dims[l.item.product_id].height_cm, divisor) * l.quantity for l in lines)
