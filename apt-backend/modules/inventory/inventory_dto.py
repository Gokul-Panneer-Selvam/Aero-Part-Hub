"""Inventory request and response models."""
from __future__ import annotations

from typing import Any

from pydantic import Field

from dto.base_dto import CamelModel, StrictModel
from pydantic import EmailStr
from typing import Literal
from datetime import date


# ───────────── request models ─────────────
Reason = Literal["stock_count_correction", "damaged", "lost", "found", "returned_to_supplier", "other"]


class AdjustIn(StrictModel):
    delta: int
    reason: Reason
    note: str | None = Field(default=None, max_length=500)


class ThresholdIn(StrictModel):
    threshold: int = Field(ge=0, le=100000)


class IncomingIn(StrictModel):
    product_id: str = Field(max_length=40)
    quantity: int = Field(ge=1, le=100000)
    expected_on: date
    reference: str | None = Field(default=None, max_length=80)
    supplier: str | None = Field(default=None, max_length=120)


class IncomingPatch(StrictModel):
    quantity: int | None = Field(default=None, ge=1, le=100000)
    expected_on: date | None = None
    reference: str | None = Field(default=None, max_length=80)
    supplier: str | None = Field(default=None, max_length=120)


class ReceiveIn(StrictModel):
    quantity_received: int | None = Field(default=None, ge=1, le=100000)


class NotifyIn(StrictModel):
    email: EmailStr


# ───────────── generated response models ─────────────
class AdjustOut(CamelModel):
    product_id: str
    sku: str
    name: str
    publication: str
    brand: AdjustOutBrand
    category: AdjustOutCategory
    on_hand: int
    reserved: int
    available: int
    threshold: int
    state: str
    incoming: int
    pre_order: bool


class AdjustOutBrand(CamelModel):
    id: str
    name: str


class AdjustOutCategory(CamelModel):
    id: str
    name: str


class IncomingCancelOut(CamelModel):
    id: str
    product_id: str
    sku: str
    name: str
    quantity: int
    expected_on: str
    reference: Any = None
    supplier: Any = None
    status: str
    alert_id: str
    received_quantity: Any = None
    received_at: Any = None
    created_at: str
    version: int


class IncomingCreateOut(CamelModel):
    id: str
    product_id: str
    sku: str
    name: str
    quantity: int
    expected_on: str
    reference: str | None = None
    supplier: str | None = None
    status: str
    alert_id: str | None = None
    received_quantity: Any = None
    received_at: Any = None
    created_at: str
    version: int


class IncomingListOut(CamelModel):
    data: list[IncomingListOutDataItem]
    page: IncomingListOutPage


class IncomingListOutDataItem(CamelModel):
    id: str
    product_id: str
    sku: str
    name: str
    quantity: int
    expected_on: str
    reference: str | None = None
    supplier: Any = None
    status: str
    alert_id: str | None = None
    received_quantity: Any = None
    received_at: Any = None
    created_at: str
    version: int


class IncomingListOutPage(CamelModel):
    limit: int
    next_cursor: Any = None
    has_more: bool


class IncomingReceiveOut(CamelModel):
    id: str
    product_id: str
    sku: str
    name: str
    quantity: int
    expected_on: str
    reference: str | None = None
    supplier: str | None = None
    status: str
    alert_id: str | None = None
    received_quantity: int
    received_at: str
    created_at: str
    version: int


class IncomingUpdateOut(CamelModel):
    id: str
    product_id: str
    sku: str
    name: str
    quantity: int
    expected_on: str
    reference: str
    supplier: Any = None
    status: str
    alert_id: Any = None
    received_quantity: Any = None
    received_at: Any = None
    created_at: str
    version: int


class ListStockOut(CamelModel):
    data: list[ListStockOutDataItem]
    page: ListStockOutPage


class ListStockOutDataItem(CamelModel):
    product_id: str
    sku: str
    name: str
    publication: str
    brand: ListStockOutDataItemBrand
    category: ListStockOutDataItemCategory
    on_hand: int
    reserved: int
    available: int
    threshold: int
    state: str
    incoming: int
    pre_order: bool


class ListStockOutDataItemBrand(CamelModel):
    id: str
    name: str


class ListStockOutDataItemCategory(CamelModel):
    id: str
    name: str


class ListStockOutPage(CamelModel):
    limit: int
    next_cursor: str | None = None
    has_more: bool
    total: int
    total_is_estimate: bool


class NotifyMeOut(CamelModel):
    product_id: str
    email: str
    subscribed: bool


class StockAlertsOut(CamelModel):
    data: list[StockAlertsOutDataItem]
    page: StockAlertsOutPage


class StockAlertsOutDataItem(CamelModel):
    id: str
    state: str
    product_id: str
    sku: str
    name: str
    available_at_open: int
    threshold_at_open: int
    available: int
    threshold: int
    incoming_id: str | None = None
    opened_at: str
    resolved_at: str | None = None


class StockAlertsOutPage(CamelModel):
    limit: int
    next_cursor: Any = None
    has_more: bool


class StockDemandOut(CamelModel):
    data: list[StockDemandOutDataItem]
    page: StockDemandOutPage


class StockDemandOutDataItem(CamelModel):
    product_id: str
    sku: str
    name: str
    available: int
    threshold: int
    units_sold30d: int = Field(..., alias="unitsSold30d")
    wishlist_count: int
    notify_me_count: int
    pre_order_units: int
    incoming_units: int
    suggested_reorder: int


class StockDemandOutPage(CamelModel):
    limit: int
    next_cursor: str | None = None
    has_more: bool


class StockItemOut(CamelModel):
    product_id: str
    sku: str
    name: str
    publication: str
    brand: StockItemOutBrand
    category: StockItemOutCategory
    on_hand: int
    reserved: int
    available: int
    threshold: int
    state: str
    incoming: int
    pre_order: bool


class StockItemOutBrand(CamelModel):
    id: str
    name: str


class StockItemOutCategory(CamelModel):
    id: str
    name: str


class StockLedgerOut(CamelModel):
    data: list[StockLedgerOutDataItem]
    page: StockLedgerOutPage


class StockLedgerOutDataItem(CamelModel):
    id: str
    type: str
    delta: int
    balance_after: int
    reason: str
    note: str | None = None
    actor_type: str
    actor_id: str
    at: str


class StockLedgerOutPage(CamelModel):
    limit: int
    next_cursor: Any = None
    has_more: bool


class StockSummaryOut(CamelModel):
    skus_on_sale: int
    units_on_hand: int
    low_stock: int
    out_of_stock: int
    pre_order: int
    incoming_units: int
    open_alerts: int


class ThresholdOut(CamelModel):
    product_id: str
    sku: str
    name: str
    publication: str
    brand: ThresholdOutBrand
    category: ThresholdOutCategory
    on_hand: int
    reserved: int
    available: int
    threshold: int
    state: str
    incoming: int
    pre_order: bool


class ThresholdOutBrand(CamelModel):
    id: str
    name: str


class ThresholdOutCategory(CamelModel):
    id: str
    name: str
