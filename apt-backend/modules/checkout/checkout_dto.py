"""Checkout request and response models."""
from __future__ import annotations

from typing import Any

from pydantic import Field

from dto.base_dto import CamelModel, StrictModel


# ───────────── request models ─────────────
class AddItemIn(StrictModel):
    product_id: str
    quantity: int = Field(default=1, ge=1, le=100)


class QuantityIn(StrictModel):
    quantity: int = Field(ge=0, le=100)


class CouponIn(StrictModel):
    code: str = Field(min_length=1, max_length=30)


class OfferIn(StrictModel):
    token: str = Field(min_length=10, max_length=2000)


class ServiceabilityIn(StrictModel):
    postal_code: str = Field(min_length=6, max_length=6)


class PreviewIn(StrictModel):
    shipping_address_id: str
    billing_address_id: str | None = None
    gstin: str | None = Field(default=None, max_length=15)
    coupon_code: str | None = Field(default=None, max_length=30)


# ───────────── generated response models ─────────────


class CheckoutPreviewOut(CamelModel):
    lines: list[CheckoutPreviewOutLinesItem]
    supply: str
    subtotal_paise: int
    discount_paise: int
    shipping_paise: int
    tax_paise: int
    total_paise: int
    tax_inclusive: bool
    gst_breakup: CheckoutPreviewOutGstBreakup
    coupon: CheckoutPreviewOutCoupon | None = None
    offer: CheckoutPreviewOutOffer | None = None
    shipping: CheckoutPreviewOutShipping
    b2b: bool = Field(..., alias="b2b")
    has_pre_order: bool
    warnings: list[Any]
    preview_token: str
    expires_at: str


class CheckoutPreviewOutLinesItem(CamelModel):
    line_id: str
    product_id: str
    sku: str
    name: str
    image: CheckoutPreviewOutLinesItemImage
    quantity: int
    unit_paise: int
    discount_paise: int
    taxable_paise: int
    gst_rate_percent: float
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    line_paise: int
    pre_order: bool
    expected_available_on: str | None = None
    bulk_tier: CheckoutPreviewOutLinesItemBulkTier | None = None
    hsn: str


class CheckoutPreviewOutLinesItemImage(CamelModel):
    id: str
    url: str
    alt: str
    is_primary: bool
    sort_order: int


class CheckoutPreviewOutLinesItemBulkTier(CamelModel):
    min_quantity: int
    discount_percent: float
    unit_paise: int
    saved_per_unit_paise: int


class CheckoutPreviewOutGstBreakup(CamelModel):
    taxable_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int


class CheckoutPreviewOutCoupon(CamelModel):
    code: str
    discount_paise: int


class CheckoutPreviewOutOffer(CamelModel):
    id: str
    discount_paise: int


class CheckoutPreviewOutShipping(CamelModel):
    carrier: str
    serviceable: bool
    free: bool
    eta_days: CheckoutPreviewOutShippingEtaDays
    estimated_delivery: CheckoutPreviewOutShippingEstimatedDelivery
    weight_grams: int
    single_option: bool = Field(..., alias="single_option")


class CheckoutPreviewOutShippingEtaDays(CamelModel):
    min: int
    max: int


class CheckoutPreviewOutShippingEstimatedDelivery(CamelModel):
    from_: str = Field(..., alias="from")
    to: str


class CartOutCoupon(CamelModel):
    code: str
    applied: bool = True
    discount_paise: int = 0


class CartOutOffer(CamelModel):
    id: str
    discount_type: str
    value: float
    expires_at: str | None = None
    discount_paise: int = 0


class CartOut(CamelModel):
    """The one cart shape every cart endpoint answers with."""

    id: str | None = None
    items: list[CartOutItemsItem]
    coupon: CartOutCoupon | None = None
    offer: CartOutOffer | None = None
    totals: CartOutTotals
    has_pre_order: bool
    warnings: list[CartOutWarningsItem]
    updated_at: str | None = None
    cart_token: str | None = None  # mobile clients only, when a guest cart was just created


class CartOutItemsItem(CamelModel):
    id: str
    quantity: int
    unit_paise: int
    line_paise: int
    max_quantity: int
    unavailable: bool
    product: CartOutItemsItemProduct | None = None
    pre_order: bool | None = None
    expected_available_on: Any = None
    bulk_tier: CartOutItemsItemBulkTier | None = None
    product_id: str | None = None


class CartOutItemsItemProduct(CamelModel):
    id: str
    slug: str
    sku: str
    name: str
    brand: CartOutItemsItemProductBrand
    category: CartOutItemsItemProductCategory
    primary_image: CartOutItemsItemProductPrimaryImage
    price: CartOutItemsItemProductPrice
    rating: CartOutItemsItemProductRating
    availability: CartOutItemsItemProductAvailability
    badges: list[str]
    spec_highlights: list[CartOutItemsItemProductSpecHighlightsItem]


class CartOutItemsItemProductBrand(CamelModel):
    id: str
    name: str


class CartOutItemsItemProductCategory(CamelModel):
    id: str
    name: str
    slug: str
    path: list[str]


class CartOutItemsItemProductPrimaryImage(CamelModel):
    id: str
    url: str
    alt: str
    is_primary: bool
    sort_order: int


class CartOutItemsItemProductPrice(CamelModel):
    selling_paise: int
    mrp_paise: int | None = None
    discount_percent: int | None = None
    tax_inclusive: bool
    gst_rate_percent: float
    active_deal: CartOutItemsItemProductPriceActiveDeal | None = None


class CartOutItemsItemProductPriceActiveDeal(CamelModel):
    deal_id: str
    name: str
    ends_at: str


class CartOutItemsItemProductRating(CamelModel):
    average: float
    count: int


class CartOutItemsItemProductAvailability(CamelModel):
    state: str
    available: int
    expected_available_on: Any = None


class CartOutItemsItemProductSpecHighlightsItem(CamelModel):
    key: str
    label: str
    value: str
    numeric: float | None = None
    unit: str | None = None


class CartOutItemsItemBulkTier(CamelModel):
    min_quantity: int
    discount_percent: float
    unit_paise: int
    saved_per_unit_paise: int


class CartOutTotals(CamelModel):
    item_count: int
    subtotal_paise: int
    discount_paise: int
    total_paise: int
    free_shipping_remaining_paise: int | None = None
    tax_inclusive: bool


class CartOutWarningsItem(CamelModel):
    line_id: str | None = None
    code: str
    message: str
    available: int | None = None
    reason: str | None = None


class GetOfferOut(CamelModel):
    offer: GetOfferOutOffer


class GetOfferOutOffer(CamelModel):
    id: str
    discount_type: str
    value: float
    expires_at: str
    discount_paise: int


class PlaceOrderOut(CamelModel):
    order: PlaceOrderOutOrder


class PlaceOrderOutOrder(CamelModel):
    id: str
    order_number: str
    status: str
    payment_status: str
    placed_at: str
    item_count: int
    has_pre_order: bool
    b2b: bool = Field(..., alias="b2b")
    supply: str
    totals: PlaceOrderOutOrderTotals
    total_paise: int
    coupon: str | None = None
    gstin: str | None = None
    shipping_address: PlaceOrderOutOrderShippingAddress
    billing_address: PlaceOrderOutOrderBillingAddress
    payment_deadline: str
    lines: list[PlaceOrderOutOrderLinesItem]
    payment: Any = None


class PlaceOrderOutOrderTotals(CamelModel):
    subtotal_paise: int
    discount_paise: int
    shipping_paise: int
    tax_paise: int
    total_paise: int
    taxable_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int


class PlaceOrderOutOrderShippingAddress(CamelModel):
    recipient: str
    phone: str
    line1: str
    line2: str
    city: str
    state: str
    state_code: str
    postal_code: str
    type: str


class PlaceOrderOutOrderBillingAddress(CamelModel):
    recipient: str
    phone: str
    line1: str
    line2: str
    city: str
    state: str
    state_code: str
    postal_code: str
    type: str


class PlaceOrderOutOrderLinesItem(CamelModel):
    id: str
    product_id: str
    sku: str
    name: str
    image: str
    quantity: int
    unit_paise: int
    discount_paise: int
    taxable_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    line_paise: int
    pre_order: bool
    expected_available_on: str | None = None


class ServiceabilityOut(CamelModel):
    postal_code: str
    serviceable: bool
    eta_days: ServiceabilityOutEtaDays | None = None
    estimated_delivery: ServiceabilityOutEstimatedDelivery | None = None
    reason: str | None = None


class ServiceabilityOutEtaDays(CamelModel):
    min: int
    max: int


class ServiceabilityOutEstimatedDelivery(CamelModel):
    from_: str = Field(..., alias="from")
    to: str


