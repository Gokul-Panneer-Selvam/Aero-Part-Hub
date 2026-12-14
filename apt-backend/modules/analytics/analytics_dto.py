"""Analytics request and response models."""
from __future__ import annotations


from pydantic import Field

from dto.base_dto import CamelModel


# ───────────── generated response models ─────────────
class ChannelsOut(CamelModel):
    period: ChannelsOutPeriod
    data: list[ChannelsOutDataItem]


class ChannelsOutPeriod(CamelModel):
    from_: str = Field(..., alias="from")
    to: str


class ChannelsOutDataItem(CamelModel):
    channel: str
    orders: int
    revenue_paise: int
    share_percent: float


class GstReportOut(CamelModel):
    period: GstReportOutPeriod
    filters: GstReportOutFilters
    totals: GstReportOutTotals
    customer_split: GstReportOutCustomerSplit
    by_invoice: list[GstReportOutByInvoiceItem]
    by_hsn: list[GstReportOutByHsnItem]
    reconciliation: GstReportOutReconciliation


class GstReportOutPeriod(CamelModel):
    type: str
    from_: str = Field(..., alias="from")
    to: str


class GstReportOutFilters(CamelModel):
    customer_type: str
    hsn: str | None = None
    rate_percent: float | None = None


class GstReportOutTotals(CamelModel):
    invoice_count: int
    taxable_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    total_paise: int
    tax_paise: int


class GstReportOutCustomerSplit(CamelModel):
    b2b: GstReportOutCustomerSplitB2b = Field(..., alias="b2b")
    b2c: GstReportOutCustomerSplitB2c = Field(..., alias="b2c")


class GstReportOutCustomerSplitB2b(CamelModel):
    invoice_count: int
    taxable_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    total_paise: int


class GstReportOutCustomerSplitB2c(CamelModel):
    invoice_count: int
    taxable_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    total_paise: int


class GstReportOutByInvoiceItem(CamelModel):
    invoice_number: str
    order_number: str
    order_status: str
    date: str
    customer: str
    gstin: str | None = None
    place_of_supply: str
    supply: str
    taxable_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    total_paise: int


class GstReportOutByHsnItem(CamelModel):
    hsn: str
    rate_percent: float
    taxable_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    total_paise: int
    quantity: int


class GstReportOutReconciliation(CamelModel):
    matches_invoice_lines: bool
    difference_paise: int
    invoices_checked: int


class OverviewOut(CamelModel):
    period: OverviewOutPeriod
    previous: OverviewOutPrevious
    revenue: OverviewOutRevenue
    orders: OverviewOutOrders
    new_customers: OverviewOutNewCustomers
    low_stock: OverviewOutLowStock
    pending_orders: OverviewOutPendingOrders


class OverviewOutPeriod(CamelModel):
    from_: str = Field(..., alias="from")
    to: str


class OverviewOutPrevious(CamelModel):
    from_: str = Field(..., alias="from")
    to: str


class OverviewOutRevenue(CamelModel):
    value: int
    previous: int
    delta_percent: float | None = None
    link: str
    value_paise: int
    previous_paise: int


class OverviewOutOrders(CamelModel):
    value: int
    previous: int
    delta_percent: float | None = None
    link: str


class OverviewOutNewCustomers(CamelModel):
    value: int
    previous: int
    delta_percent: float | None = None
    link: str


class OverviewOutLowStock(CamelModel):
    value: int
    low_stock_products: int
    out_of_stock_products: int
    link: str


class OverviewOutPendingOrders(CamelModel):
    value: int
    link: str


class SalesInsightsOut(CamelModel):
    range: SalesInsightsOutRange
    granularity: str
    revenue_over_time: list[SalesInsightsOutRevenueOverTimeItem]
    orders_over_time: list[SalesInsightsOutOrdersOverTimeItem]
    top_products: list[SalesInsightsOutTopProductsItem]
    revenue_by_category: list[SalesInsightsOutRevenueByCategoryItem]
    order_status: list[SalesInsightsOutOrderStatusItem]
    stock_vs_sold: list[SalesInsightsOutStockVsSoldItem]
    replacement_rate: list[SalesInsightsOutReplacementRateItem]
    units_by_category: list[SalesInsightsOutUnitsByCategoryItem]
    units_by_brand: list[SalesInsightsOutUnitsByBrandItem]


class SalesInsightsOutRange(CamelModel):
    from_: str = Field(..., alias="from")
    to: str


class SalesInsightsOutRevenueOverTimeItem(CamelModel):
    bucket: str
    revenue_paise: int


class SalesInsightsOutOrdersOverTimeItem(CamelModel):
    bucket: str
    orders: int


class SalesInsightsOutTopProductsItem(CamelModel):
    product_id: str
    sku: str
    name: str
    units: int
    revenue_paise: int


class SalesInsightsOutRevenueByCategoryItem(CamelModel):
    category_id: str
    name: str
    revenue_paise: int
    share_percent: float


class SalesInsightsOutOrderStatusItem(CamelModel):
    status: str
    orders: int


class SalesInsightsOutStockVsSoldItem(CamelModel):
    product_id: str
    name: str
    available: int
    units_sold: int


class SalesInsightsOutReplacementRateItem(CamelModel):
    product_id: str
    name: str
    replacement_units: int
    units_sold: int
    rate_percent: float | None = None


class SalesInsightsOutUnitsByCategoryItem(CamelModel):
    category_id: str
    name: str
    units: int


class SalesInsightsOutUnitsByBrandItem(CamelModel):
    brand_id: str
    name: str
    units: int
