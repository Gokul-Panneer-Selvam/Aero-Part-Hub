"""User request and response models."""
from __future__ import annotations

from typing import Any

from pydantic import Field

from dto.base_dto import CamelModel, StrictModel
from pydantic import EmailStr
from typing import Literal


# ───────────── request models ─────────────
class ProfileUpdate(StrictModel):
    full_name: str | None = Field(default=None, max_length=100)
    phone: str | None = Field(default=None, max_length=20)
    alternate_phone: str | None = Field(default=None, max_length=20)
    notification_channel: Literal["email", "whatsapp"] | None = None


class AddressIn(StrictModel):
    recipient: str = Field(min_length=2, max_length=100)
    phone: str = Field(max_length=20)
    line1: str = Field(min_length=3, max_length=200)
    line2: str = Field(default="", max_length=200)
    city: str = Field(min_length=2, max_length=80)
    state: str = Field(max_length=60)
    postal_code: str = Field(max_length=10)
    type: Literal["home", "office", "warehouse", "other"] = "home"
    is_default: bool = False


class AddressPatch(StrictModel):
    recipient: str | None = Field(default=None, min_length=2, max_length=100)
    phone: str | None = Field(default=None, max_length=20)
    line1: str | None = Field(default=None, min_length=3, max_length=200)
    line2: str | None = Field(default=None, max_length=200)
    city: str | None = Field(default=None, min_length=2, max_length=80)
    state: str | None = Field(default=None, max_length=60)
    postal_code: str | None = Field(default=None, max_length=10)
    type: Literal["home", "office", "warehouse", "other"] | None = None
    is_default: bool | None = None


class EmailChangeIn(StrictModel):
    new_email: EmailStr
    password: str | None = Field(default=None, max_length=128)


class WishlistMergeIn(StrictModel):
    product_ids: list[str] = Field(max_length=100)


# ───────────── generated response models ─────────────
class CustomerOrdersOut(CamelModel):
    data: list[CustomerOrdersOutDataItem]
    page: CustomerOrdersOutPage


class CustomerOrdersOutDataItem(CamelModel):
    id: str
    order_number: str
    kind: str
    status: str
    payment_status: str
    placed_at: str
    total_paise: int
    item_count: int
    b2b: bool = Field(..., alias="b2b")
    channel: str
    has_pre_order: bool
    thumbnail: str
    headline: str
    tracking: Any = None
    invoice_number: Any = None
    lines: list[CustomerOrdersOutDataItemLinesItem]


class CustomerOrdersOutDataItemLinesItem(CamelModel):
    id: str
    product_id: str
    name: str
    quantity: int
    unit_paise: int
    line_paise: int


class CustomerOrdersOutPage(CamelModel):
    limit: int
    next_cursor: str | None = None
    has_more: bool


class GetCustomerAdminOut(CamelModel):
    id: str
    full_name: str
    email: str
    phone: Any = None
    account_type: str
    gstin: str | None = None
    status: str
    joined_at: str
    last_login_at: str
    order_count: int
    lifetime_spend_paise: int
    first_order_at: str | None = None
    last_order_at: str | None = None
    last_active_at: str


class ListCustomersOut(CamelModel):
    data: list[ListCustomersOutDataItem]
    page: ListCustomersOutPage


class ListCustomersOutDataItem(CamelModel):
    id: str
    full_name: str
    email: str
    phone: Any = None
    account_type: str
    gstin: str | None = None
    status: str
    joined_at: str
    last_login_at: str
    order_count: int
    lifetime_spend_paise: int
    first_order_at: str | None = None
    last_order_at: str | None = None
    last_active_at: str


class ListCustomersOutPage(CamelModel):
    limit: int
    next_cursor: str | None = None
    has_more: bool


class CreateAddressOut(CamelModel):
    id: str
    recipient: str
    phone: str
    line1: str
    line2: str
    city: str
    state: str
    state_code: str
    postal_code: str
    type: str
    is_default: bool


class EmailChangeOut(CamelModel):
    challenge: EmailChangeOutChallenge


class EmailChangeOutChallenge(CamelModel):
    challenge_id: str
    channel: str
    masked_recipient: str
    expires_at: str
    resend_available_at: str


class GetMeOut(CamelModel):
    id: str
    full_name: str
    email: str
    email_verified: bool
    phone: str | None = None
    alternate_phone: str | None = None
    account_type: str
    gstin: str | None = None
    member_since: str
    has_password: bool
    preferences: GetMeOutPreferences


class GetMeOutPreferences(CamelModel):
    notification_channel: str


class GetWishlistOut(CamelModel):
    data: list[GetWishlistOutDataItem]
    unavailable_product_ids: list[str]


class GetWishlistOutDataItem(CamelModel):
    id: str
    slug: str
    sku: str
    name: str
    brand: GetWishlistOutDataItemBrand
    category: GetWishlistOutDataItemCategory
    primary_image: GetWishlistOutDataItemPrimaryImage
    price: GetWishlistOutDataItemPrice
    rating: GetWishlistOutDataItemRating
    availability: GetWishlistOutDataItemAvailability
    badges: list[str]
    spec_highlights: list[GetWishlistOutDataItemSpecHighlightsItem]


class GetWishlistOutDataItemBrand(CamelModel):
    id: str
    name: str


class GetWishlistOutDataItemCategory(CamelModel):
    id: str
    name: str
    slug: str
    path: list[str]


class GetWishlistOutDataItemPrimaryImage(CamelModel):
    id: str
    url: str
    alt: str
    is_primary: bool
    sort_order: int


class GetWishlistOutDataItemPrice(CamelModel):
    selling_paise: int
    mrp_paise: int | None = None
    discount_percent: int | None = None
    tax_inclusive: bool
    gst_rate_percent: float
    active_deal: GetWishlistOutDataItemPriceActiveDeal | None = None


class GetWishlistOutDataItemPriceActiveDeal(CamelModel):
    deal_id: str
    name: str
    ends_at: str


class GetWishlistOutDataItemRating(CamelModel):
    average: float
    count: int


class GetWishlistOutDataItemAvailability(CamelModel):
    state: str
    available: int
    expected_available_on: Any = None


class GetWishlistOutDataItemSpecHighlightsItem(CamelModel):
    key: str
    label: str
    value: str
    numeric: float | None = None
    unit: str | None = None


class ListAddressesOut(CamelModel):
    data: list[ListAddressesOutDataItem]


class ListAddressesOutDataItem(CamelModel):
    id: str
    recipient: str
    phone: str
    line1: str
    line2: str
    city: str
    state: str
    state_code: str
    postal_code: str
    type: str
    is_default: bool


class MergeWishlistOut(CamelModel):
    data: list[MergeWishlistOutDataItem]
    unavailable_product_ids: list[Any]


class MergeWishlistOutDataItem(CamelModel):
    id: str
    slug: str
    sku: str
    name: str
    brand: MergeWishlistOutDataItemBrand
    category: MergeWishlistOutDataItemCategory
    primary_image: MergeWishlistOutDataItemPrimaryImage
    price: MergeWishlistOutDataItemPrice
    rating: MergeWishlistOutDataItemRating
    availability: MergeWishlistOutDataItemAvailability
    badges: list[str]
    spec_highlights: list[MergeWishlistOutDataItemSpecHighlightsItem]


class MergeWishlistOutDataItemBrand(CamelModel):
    id: str
    name: str


class MergeWishlistOutDataItemCategory(CamelModel):
    id: str
    name: str
    slug: str
    path: list[str]


class MergeWishlistOutDataItemPrimaryImage(CamelModel):
    id: str
    url: str
    alt: str
    is_primary: bool
    sort_order: int


class MergeWishlistOutDataItemPrice(CamelModel):
    selling_paise: int
    mrp_paise: int
    discount_percent: int
    tax_inclusive: bool
    gst_rate_percent: float
    active_deal: MergeWishlistOutDataItemPriceActiveDeal | None = None


class MergeWishlistOutDataItemPriceActiveDeal(CamelModel):
    deal_id: str
    name: str
    ends_at: str


class MergeWishlistOutDataItemRating(CamelModel):
    average: float
    count: int


class MergeWishlistOutDataItemAvailability(CamelModel):
    state: str
    available: int
    expected_available_on: Any = None


class MergeWishlistOutDataItemSpecHighlightsItem(CamelModel):
    key: str
    label: str
    value: str
    numeric: float | None = None
    unit: str | None = None


class UpdateAddressOut(CamelModel):
    id: str
    recipient: str
    phone: str
    line1: str
    line2: str
    city: str
    state: str
    state_code: str
    postal_code: str
    type: str
    is_default: bool


class UpdateMeOut(CamelModel):
    id: str
    full_name: str
    email: str
    email_verified: bool
    phone: str | None = None
    alternate_phone: str
    account_type: str
    gstin: Any = None
    member_since: str
    has_password: bool
    preferences: UpdateMeOutPreferences


class UpdateMeOutPreferences(CamelModel):
    notification_channel: str
