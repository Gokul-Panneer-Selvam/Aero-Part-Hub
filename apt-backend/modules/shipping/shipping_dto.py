"""Shipping request and response models."""
from __future__ import annotations

from typing import Any

from pydantic import Field

from dto.base_dto import CamelModel


# ───────────── generated response models ─────────────
class CarrierWebhookOut(CamelModel):
    received: int
    recorded: int
    unknown: int


class CartDeliveryCheckOut(CamelModel):
    postal_code: str
    serviceable: bool
    eta_days: CartDeliveryCheckOutEtaDays
    estimated_delivery: CartDeliveryCheckOutEstimatedDelivery
    reason: Any = None
    shipping_paise: int | None = None
    free_shipping: bool
    weight_grams: int
    free_shipping_threshold_paise: int
    single_option: bool
    cart_empty: bool


class CartDeliveryCheckOutEtaDays(CamelModel):
    min: int
    max: int


class CartDeliveryCheckOutEstimatedDelivery(CamelModel):
    from_: str = Field(..., alias="from")
    to: str


class ProductDeliveryCheckOut(CamelModel):
    product_id: str
    quantity: int
    postal_code: str
    serviceable: bool
    eta_days: ProductDeliveryCheckOutEtaDays | None = None
    estimated_delivery: ProductDeliveryCheckOutEstimatedDelivery | None = None
    reason: str | None = None
    shipping_paise: int | None = None
    free_shipping: bool
    weight_grams: int
    free_shipping_threshold_paise: int
    single_option: bool


class ProductDeliveryCheckOutEtaDays(CamelModel):
    min: int
    max: int


class ProductDeliveryCheckOutEstimatedDelivery(CamelModel):
    from_: str = Field(..., alias="from")
    to: str
