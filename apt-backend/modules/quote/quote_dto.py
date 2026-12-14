"""Quote request and response models."""
from __future__ import annotations

from typing import Any

from pydantic import Field, model_validator

from dto.base_dto import CamelModel, StrictModel
from pydantic import EmailStr
from typing import Literal
from datetime import date


# ───────────── request models ─────────────
class QuoteItemIn(StrictModel):
    product_id: str | None = None
    custom_build: bool = False
    description: str | None = Field(default=None, max_length=200)  # what a custom build is
    quantity: int = Field(ge=1, le=100000)


class QuoteIn(StrictModel):
    company: str = Field(min_length=2, max_length=120)
    contact_name: str = Field(min_length=2, max_length=100)
    phone: str = Field(max_length=20)
    email: EmailStr
    gstin: str | None = Field(default=None, max_length=15)
    items: list[QuoteItemIn] | None = Field(default=None, min_length=1, max_length=20)
    # single-product shape, still accepted: becomes one item
    product_id: str | None = None
    custom_build: bool = False
    quantity: int | None = Field(default=None, ge=1, le=100000)
    timeline: Literal["within_2_weeks", "within_1_month", "within_3_months", "flexible"] = "flexible"
    delivery_location: str | None = Field(default=None, max_length=200)
    notes: str = Field(default="", max_length=2000)

    @model_validator(mode="after")
    def _items(self):
        if self.items is None:
            if self.quantity is None:
                raise ValueError("Add at least one product with a quantity.")
            self.items = [QuoteItemIn(product_id=self.product_id, custom_build=self.custom_build, quantity=self.quantity)]
        return self


class QuoteRespondIn(StrictModel):
    unit_price_paise: int = Field(gt=0)
    quantity: int = Field(ge=1)
    valid_until: date
    terms: str = Field(default="", max_length=2000)


class QuoteCloseIn(StrictModel):
    reason: str = Field(min_length=2, max_length=300)


# ───────────── generated response models ─────────────
class QuoteItemOut(CamelModel):
    product_id: str | None = None
    product_name: str
    custom_build: bool = False
    quantity: int


class AdminCloseOut(CamelModel):
    respond_by: str
    overdue: bool
    id: str
    reference: str
    status: str
    company: str
    contact_name: str
    phone: str
    email: str
    gstin: str | None = None
    product_id: str | None = None
    product_name: str | None = None
    custom_build: bool
    quantity: int
    timeline: str
    delivery_location: str | None = None
    notes: str
    created_at: str
    items: list[QuoteItemOut] = Field(default_factory=list)
    response: AdminCloseOutResponse


class AdminCloseOutResponse(CamelModel):
    unit_price_paise: int
    quantity: int
    valid_until: str
    terms: str
    responded_by: str
    responded_at: str


class AdminQuoteOut(CamelModel):
    respond_by: str
    overdue: bool
    id: str
    reference: str
    status: str
    company: str
    contact_name: str
    phone: str
    email: str
    gstin: str | None = None
    product_id: str | None = None
    product_name: str | None = None
    custom_build: bool
    quantity: int
    timeline: str
    delivery_location: str | None = None
    notes: str
    created_at: str
    items: list[QuoteItemOut] = Field(default_factory=list)
    response: Any = None


class AdminQuoteStatsOut(CamelModel):
    new: int
    quoted: int
    closed: int
    overdue: int
    sla_hours: int
    average_response_hours: float


class AdminQuotesOut(CamelModel):
    data: list[AdminQuotesOutDataItem]
    page: AdminQuotesOutPage


class AdminQuotesOutDataItem(CamelModel):
    respond_by: str
    overdue: bool
    id: str
    reference: str
    status: str
    company: str
    contact_name: str
    phone: str
    email: str
    gstin: str | None = None
    product_id: str | None = None
    product_name: str | None = None
    custom_build: bool
    quantity: int
    timeline: str
    delivery_location: str | None = None
    notes: str
    created_at: str
    items: list[QuoteItemOut] = Field(default_factory=list)
    response: AdminQuotesOutDataItemResponse | None = None


class AdminQuotesOutDataItemResponse(CamelModel):
    unit_price_paise: int
    quantity: int
    valid_until: str
    terms: str
    responded_by: str
    responded_at: str


class AdminQuotesOutPage(CamelModel):
    limit: int
    next_cursor: Any = None
    has_more: bool


class AdminRespondOut(CamelModel):
    respond_by: str
    overdue: bool
    id: str
    reference: str
    status: str
    company: str
    contact_name: str
    phone: str
    email: str
    gstin: str | None = None
    product_id: str | None = None
    product_name: str | None = None
    custom_build: bool
    quantity: int
    timeline: str
    delivery_location: str | None = None
    notes: str
    created_at: str
    items: list[QuoteItemOut] = Field(default_factory=list)
    response: AdminRespondOutResponse


class AdminRespondOutResponse(CamelModel):
    unit_price_paise: int
    quantity: int
    valid_until: str
    terms: str
    responded_by: str
    responded_at: str


class MyQuoteOut(CamelModel):
    respond_by: str
    overdue: bool
    id: str
    reference: str
    status: str
    company: str
    contact_name: str
    phone: str
    email: str
    gstin: str | None = None
    product_id: str | None = None
    product_name: str | None = None
    custom_build: bool
    quantity: int
    timeline: str
    delivery_location: str | None = None
    notes: str
    created_at: str
    items: list[QuoteItemOut] = Field(default_factory=list)
    response: Any = None


class MyQuotesOut(CamelModel):
    data: list[MyQuotesOutDataItem]


class MyQuotesOutDataItem(CamelModel):
    respond_by: str
    overdue: bool
    id: str
    reference: str
    status: str
    company: str
    contact_name: str
    phone: str
    email: str
    gstin: str | None = None
    product_id: str | None = None
    product_name: str | None = None
    custom_build: bool
    quantity: int
    timeline: str
    delivery_location: str | None = None
    notes: str
    created_at: str
    items: list[QuoteItemOut] = Field(default_factory=list)
    response: Any = None


class QuoteInfoOut(CamelModel):
    sla_hours: int
    sla_text: str
    message: str
    timelines: list[str]
    fields_: list[QuoteInfoOutFieldsItem] = Field(..., alias="fields")
    custom_build_note: str


class QuoteInfoOutFieldsItem(CamelModel):
    name: str
    required: bool


class SubmitQuoteOut(CamelModel):
    reference: str
    status: str
