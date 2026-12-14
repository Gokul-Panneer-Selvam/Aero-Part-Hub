"""B2b request and response models."""
from __future__ import annotations

from typing import Any

from pydantic import Field

from dto.base_dto import CamelModel, StrictModel
from decimal import Decimal


# ───────────── request models ─────────────
class TierIn(StrictModel):
    min_quantity: int = Field(ge=2, le=100000)
    discount_percent: Decimal = Field(gt=0, le=90, decimal_places=2)


class TiersIn(StrictModel):
    tiers: list[TierIn] = Field(max_length=10)


# ───────────── generated response models ─────────────
class AdminGetTiersOut(CamelModel):
    product_id: str
    selling_paise: int
    tiers: list[AdminGetTiersOutTiersItem]


class AdminGetTiersOutTiersItem(CamelModel):
    min_quantity: int
    discount_percent: float
    unit_paise: int


class AdminOverviewOut(CamelModel):
    period: AdminOverviewOutPeriod
    previous: AdminOverviewOutPrevious
    business_buyers: AdminOverviewOutBusinessBuyers
    b2b_revenue: AdminOverviewOutB2bRevenue = Field(..., alias="b2bRevenue")
    b2b_orders: AdminOverviewOutB2bOrders = Field(..., alias="b2bOrders")
    quotes: AdminOverviewOutQuotes
    top_buyers: list[AdminOverviewOutTopBuyersItem]
    quotes_waiting: list[AdminOverviewOutQuotesWaitingItem]


class AdminOverviewOutPeriod(CamelModel):
    from_: str = Field(..., alias="from")
    to: str


class AdminOverviewOutPrevious(CamelModel):
    from_: str = Field(..., alias="from")
    to: str


class AdminOverviewOutBusinessBuyers(CamelModel):
    total: int
    buying_in_period: int
    link: str


class AdminOverviewOutB2bRevenue(CamelModel):
    value_paise: int
    previous_paise: int
    change_percent: Any = None
    share_percent: float | None = None
    link: str


class AdminOverviewOutB2bOrders(CamelModel):
    value: int
    previous: int
    change_percent: Any = None
    share_percent: float | None = None


class AdminOverviewOutQuotes(CamelModel):
    new: int
    quoted: int
    closed: int
    overdue: int
    sla_hours: int
    average_response_hours: float
    requested_in_period: int
    link: str


class AdminOverviewOutTopBuyersItem(CamelModel):
    customer_id: str
    name: str
    email: str
    gstin: str
    orders: int
    spend_paise: int


class AdminOverviewOutQuotesWaitingItem(CamelModel):
    reference: str
    company: str
    contact_name: str
    product_name: Any = None
    quantity: int
    requested_at: str
    overdue: bool


class AdminPutTiersOut(CamelModel):
    product_id: str
    selling_paise: int
    tiers: list[AdminPutTiersOutTiersItem]


class AdminPutTiersOutTiersItem(CamelModel):
    min_quantity: int
    discount_percent: float
    unit_paise: int


class GstinDetailsOut(CamelModel):
    gstin: str
    valid: bool
    state_code: str | None = None
    state_name: str | None = None
    pan: str | None = None
    lookup_available: bool
    details: GstinDetailsOutDetails | None = None
    lookup_error: str | None = None


class GstinDetailsOutDetails(CamelModel):
    legal_name: str
    address: GstinDetailsOutDetailsAddress


class GstinDetailsOutDetailsAddress(CamelModel):
    line1: str
    city: str
    state: str
    pincode: str


class ProductTiersOut(CamelModel):
    product_id: str
    audience: str
    eligible: bool
    tiers: list[ProductTiersOutTiersItem]
    request_quote: bool
    note: str | None = None


class ProductTiersOutTiersItem(CamelModel):
    min_quantity: int
    discount_percent: float
    unit_paise: int
