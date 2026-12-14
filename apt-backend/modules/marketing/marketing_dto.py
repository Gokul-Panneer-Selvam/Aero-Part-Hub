"""Marketing request and response models."""
from __future__ import annotations

from typing import Any

from pydantic import Field

from dto.base_dto import CamelModel, StrictModel
from typing import Literal
from datetime import date


# ───────────── request models ─────────────
class Eligibility(StrictModel):
    category_ids: list[str] = Field(default_factory=list, max_length=50)
    product_ids: list[str] = Field(default_factory=list, max_length=200)


class CouponIn(StrictModel):
    code: str = Field(min_length=3, max_length=30)
    discount_type: Literal["percentage", "amount"]
    value: float = Field(gt=0)
    max_discount_paise: int | None = Field(default=None, gt=0)
    min_order_paise: int = Field(default=0, ge=0)
    usage_limit: int | None = Field(default=None, ge=1)
    per_customer_limit: int | None = Field(default=None, ge=1)
    starts_on: date | None = None
    expires_on: date | None = None
    eligibility: Eligibility | None = None


class CouponPatch(StrictModel):
    code: str | None = Field(default=None, min_length=3, max_length=30)
    discount_type: Literal["percentage", "amount"] | None = None
    value: float | None = Field(default=None, gt=0)
    max_discount_paise: int | None = Field(default=None, gt=0)
    min_order_paise: int | None = Field(default=None, ge=0)
    usage_limit: int | None = Field(default=None, ge=1)
    per_customer_limit: int | None = Field(default=None, ge=1)
    starts_on: date | None = None
    expires_on: date | None = None
    eligibility: Eligibility | None = None


class OfferIn(StrictModel):
    discount_type: Literal["percentage", "amount"]
    value: float = Field(gt=0)


# ───────────── generated response models ─────────────
class AbandonedCartStatsOut(CamelModel):
    abandoned_carts: int
    abandoned_value_paise: int
    orders_placed: int
    abandonment_rate_percent: float | None = None
    offers_sent: int
    offers_redeemed: int
    offer_conversion_rate_percent: float | None = None
    emails_opened: Any = None
    emails_opened_note: str
    recovered_carts: int
    recovered_value_paise: int
    products_left_behind: list[AbandonedCartStatsOutProductsLeftBehindItem]
    period: AbandonedCartStatsOutPeriod


class AbandonedCartStatsOutProductsLeftBehindItem(CamelModel):
    product_id: str
    sku: str
    name: str
    carts: int
    units: int


class AbandonedCartStatsOutPeriod(CamelModel):
    from_: str = Field(..., alias="from")
    to: str


class ActivateCouponOut(CamelModel):
    id: str
    code: str
    discount_type: str
    value: float
    max_discount_paise: int
    min_order_paise: int
    usage_limit: int
    per_customer_limit: int
    used_count: int
    starts_on: Any = None
    expires_on: str
    eligibility: ActivateCouponOutEligibility
    active: bool
    state: str
    version: int


class ActivateCouponOutEligibility(CamelModel):
    category_ids: list[Any]
    product_ids: list[Any]


class CouponRedemptionsOut(CamelModel):
    data: list[CouponRedemptionsOutDataItem]


class CouponRedemptionsOutDataItem(CamelModel):
    id: str
    order_id: str
    customer_email: str
    discount_paise: int
    redeemed_at: str
    released: bool


class CreateCouponOut(CamelModel):
    id: str
    code: str
    discount_type: str
    value: float
    max_discount_paise: int | None = None
    min_order_paise: int
    usage_limit: int | None = None
    per_customer_limit: int | None = None
    used_count: int
    starts_on: str | None = None
    expires_on: str | None = None
    eligibility: CreateCouponOutEligibility
    active: bool
    state: str
    version: int


class CreateCouponOutEligibility(CamelModel):
    category_ids: list[str]
    product_ids: list[str]


class DeactivateCouponOut(CamelModel):
    id: str
    code: str
    discount_type: str
    value: float
    max_discount_paise: int | None = None
    min_order_paise: int
    usage_limit: int | None = None
    per_customer_limit: int | None = None
    used_count: int
    starts_on: Any = None
    expires_on: str | None = None
    eligibility: DeactivateCouponOutEligibility
    active: bool
    state: str
    version: int


class DeactivateCouponOutEligibility(CamelModel):
    category_ids: list[Any]
    product_ids: list[Any]


class DetectAbandonedOut(CamelModel):
    flagged: int


class GetAbandonedOut(CamelModel):
    id: str
    cart_id: str
    state: str
    customer: GetAbandonedOutCustomer
    items: list[GetAbandonedOutItemsItem]
    value_paise: int
    first_abandoned_at: str
    last_activity_at: str
    recovered_order_id: str | None = None
    offer: GetAbandonedOutOffer | None = None


class GetAbandonedOutCustomer(CamelModel):
    id: str
    name: str
    email: str


class GetAbandonedOutItemsItem(CamelModel):
    product_id: str
    name: str
    quantity: int
    unit_paise: int


class GetAbandonedOutOffer(CamelModel):
    id: str
    state: str
    discount_type: str
    value: float
    discount_paise: int
    discounted_total_paise: int
    expires_at: str
    created_at: str


class GetShippingSettingsOut(CamelModel):
    free_shipping_threshold_paise: int
    default_weight_grams: int
    eta_days: GetShippingSettingsOutEtaDays
    slabs: list[GetShippingSettingsOutSlabsItem]
    extra_per_kg_paise: int
    volumetric_divisor: int
    zone_surcharges: list[Any]
    unserviceable_pincode_prefixes: list[Any]
    owner_approved: bool


class GetShippingSettingsOutEtaDays(CamelModel):
    min: int
    max: int


class GetShippingSettingsOutSlabsItem(CamelModel):
    up_to_grams: int
    paise: int


class ListAbandonedOut(CamelModel):
    data: list[ListAbandonedOutDataItem]
    page: ListAbandonedOutPage


class ListAbandonedOutDataItem(CamelModel):
    id: str
    cart_id: str
    state: str
    customer: ListAbandonedOutDataItemCustomer
    items: list[ListAbandonedOutDataItemItemsItem]
    value_paise: int
    first_abandoned_at: str
    last_activity_at: str
    recovered_order_id: str | None = None
    offer: ListAbandonedOutDataItemOffer | None = None


class ListAbandonedOutDataItemCustomer(CamelModel):
    id: str
    name: str
    email: str


class ListAbandonedOutDataItemItemsItem(CamelModel):
    product_id: str
    name: str
    quantity: int
    unit_paise: int


class ListAbandonedOutDataItemOffer(CamelModel):
    id: str
    state: str
    discount_type: str
    value: float
    discount_paise: int
    discounted_total_paise: int
    expires_at: str
    created_at: str


class ListAbandonedOutPage(CamelModel):
    limit: int
    next_cursor: Any = None
    has_more: bool


class ListCouponsOut(CamelModel):
    data: list[ListCouponsOutDataItem]


class ListCouponsOutDataItem(CamelModel):
    id: str
    code: str
    discount_type: str
    value: float
    max_discount_paise: int | None = None
    min_order_paise: int
    usage_limit: int | None = None
    per_customer_limit: int | None = None
    used_count: int
    starts_on: Any = None
    expires_on: str | None = None
    eligibility: ListCouponsOutDataItemEligibility
    active: bool
    state: str
    version: int


class ListCouponsOutDataItemEligibility(CamelModel):
    category_ids: list[Any]
    product_ids: list[Any]


class PatchCouponOut(CamelModel):
    id: str
    code: str
    discount_type: str
    value: float
    max_discount_paise: int
    min_order_paise: int
    usage_limit: int
    per_customer_limit: int
    used_count: int
    starts_on: Any = None
    expires_on: str
    eligibility: PatchCouponOutEligibility
    active: bool
    state: str
    version: int


class PatchCouponOutEligibility(CamelModel):
    category_ids: list[Any]
    product_ids: list[Any]


class PreviewOfferOut(CamelModel):
    cart_value_paise: int
    discount_paise: int
    discounted_total_paise: int
    valid_for_hours: int


class PutShippingSettingsOut(CamelModel):
    free_shipping_threshold_paise: int
    default_weight_grams: int
    eta_days: PutShippingSettingsOutEtaDays
    slabs: list[PutShippingSettingsOutSlabsItem]
    extra_per_kg_paise: int
    volumetric_divisor: int
    zone_surcharges: list[PutShippingSettingsOutZoneSurchargesItem]
    unserviceable_pincode_prefixes: list[str]
    owner_approved: bool


class PutShippingSettingsOutEtaDays(CamelModel):
    min: int
    max: int


class PutShippingSettingsOutSlabsItem(CamelModel):
    up_to_grams: int
    paise: int


class PutShippingSettingsOutZoneSurchargesItem(CamelModel):
    label: str
    prefixes: list[str]
    extra_paise: int


class RetryOfferOut(CamelModel):
    id: str
    state: str
    discount_type: str
    value: float
    discount_paise: int
    discounted_total_paise: int
    expires_at: str
    created_at: str


class SendOfferOut(CamelModel):
    id: str
    state: str
    discount_type: str
    value: float
    discount_paise: int
    discounted_total_paise: int
    expires_at: str
    created_at: str
