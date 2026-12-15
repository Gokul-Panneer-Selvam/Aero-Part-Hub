"""Order request and response models."""
from __future__ import annotations

from typing import Any

from pydantic import Field, field_validator

from dto.base_dto import CamelModel, StrictModel
from typing import Literal
from datetime import datetime


# ───────────── request models ─────────────
TRACKING_URL = r"^https://\S+$"


class TransitionIn(StrictModel):
    to: Literal["processing", "packed", "delivered", "replaced"]
    note: str = Field(default="", max_length=500)


class BulkTransitionIn(StrictModel):
    order_numbers: list[str] = Field(min_length=1, max_length=100)
    to: Literal["processing", "packed"]
    note: str = Field(default="", max_length=500)


class CancelIn(StrictModel):
    reason: str = Field(min_length=3, max_length=300)


class NoteIn(StrictModel):
    body: str = Field(min_length=1, max_length=2000)


class PackageIn(StrictModel):
    weight_grams: int = Field(ge=1, le=100000)
    length_cm: int | None = Field(default=None, ge=1, le=300)
    width_cm: int | None = Field(default=None, ge=1, le=300)
    height_cm: int | None = Field(default=None, ge=1, le=300)


class CourierIn(StrictModel):
    """Courier and tracking details for manual parcel booking."""

    carrier: str | None = Field(default=None, min_length=2, max_length=60)
    awb: str | None = Field(default=None, min_length=3, max_length=60, pattern=r"^[A-Za-z0-9-]+$")
    tracking_url: str | None = Field(default=None, max_length=500, pattern=TRACKING_URL)

    @field_validator("tracking_url", mode="before")
    @classmethod
    def _blank_tracking_url_to_none(cls, value: Any) -> Any:
        if isinstance(value, str) and not value.strip():
            return None
        return value


class ShipmentEventIn(StrictModel):
    status: Literal["in_transit", "out_for_delivery", "delivered", "exception", "rto"]
    occurred_at: datetime | None = None
    location: str = Field(default="", max_length=120)
    note: str = Field(default="", max_length=500)


class ReviewIn(StrictModel):
    message: str = Field(default="", max_length=1000)  # shown to the customer
    internal_note: str = Field(default="", max_length=1000)


# ───────────── request models ─────────────
ReplacementReason = Literal["damaged_on_arrival", "product_fault", "wrong_item", "other_eligible"]


class CancelIn(StrictModel):
    reason: str = Field(min_length=3, max_length=300)


class ReplacementIn(StrictModel):
    order_number: str = Field(max_length=20)
    order_line_id: str = Field(max_length=40)
    quantity: int = Field(default=1, ge=1, le=100)
    reason: ReplacementReason
    description: str = Field(min_length=10, max_length=1000)
    evidence_ids: list[str] = Field(default_factory=list, max_length=5)


class InformationIn(StrictModel):
    message: str = Field(min_length=3, max_length=1000)
    evidence_ids: list[str] = Field(default_factory=list, max_length=5)


# ───────────── generated response models ─────────────
class ApproveReplacementOut(CamelModel):
    id: str
    reference: str
    status: str
    reason: str
    description: str
    quantity: int
    created_at: str
    decided_at: str
    order_number: str
    invoice_number: str
    order_line_id: str
    product_name: str
    sku: str
    message: str
    replacement_order_number: str | None = None
    evidence: list[ApproveReplacementOutEvidenceItem]
    reverse_pickup: Any = None
    customer: ApproveReplacementOutCustomer
    internal_note: str
    history: list[ApproveReplacementOutHistoryItem]
    reviewed_by: str


class ApproveReplacementOutEvidenceItem(CamelModel):
    id: str
    content_type: str
    size_bytes: int
    url: str


class ApproveReplacementOutCustomer(CamelModel):
    id: str
    full_name: str
    email: str


class ApproveReplacementOutHistoryItem(CamelModel):
    at: str
    actor: str
    status: str
    message: str


class BulkTransitionsOut(CamelModel):
    results: list[BulkTransitionsOutResultsItem]
    succeeded: int
    failed: int


class BulkTransitionsOutResultsItem(CamelModel):
    order_number: str
    ok: bool
    status: str | None = None
    error: BulkTransitionsOutResultsItemError | None = None


class BulkTransitionsOutResultsItemError(CamelModel):
    code: str
    message: str


class GetInvoiceOut(CamelModel):
    buyer: GetInvoiceOutBuyer
    lines: list[GetInvoiceOutLinesItem]
    number: str
    seller: GetInvoiceOutSeller
    supply: str
    totals: GetInvoiceOutTotals
    issued_at: str
    ordered_at: str
    order_number: str
    place_of_supply: GetInvoiceOutPlaceOfSupply
    billing_address: GetInvoiceOutBillingAddress
    shipping_address: GetInvoiceOutShippingAddress


class GetInvoiceOutBuyer(CamelModel):
    name: str
    email: str
    gstin: str


class GetInvoiceOutLinesItem(CamelModel):
    hsn: str | None = None
    sku: str | None = None
    quantity: int
    cgst_paise: int
    igst_paise: int
    sgst_paise: int
    unit_paise: int
    total_paise: int
    description: str
    taxable_paise: int
    discount_paise: int
    gst_rate_percent: float


class GetInvoiceOutSeller(CamelModel):
    name: str
    gstin: str
    address: str
    state_code: str


class GetInvoiceOutTotals(CamelModel):
    tax_paise: int
    cgst_paise: int
    igst_paise: int
    sgst_paise: int
    total_paise: int
    taxable_paise: int
    discount_paise: int


class GetInvoiceOutPlaceOfSupply(CamelModel):
    state: str
    state_code: str


class GetInvoiceOutBillingAddress(CamelModel):
    city: str
    type: str
    line1: str
    line2: str
    phone: str
    state: str
    recipient: str
    state_code: str
    postal_code: str


class GetInvoiceOutShippingAddress(CamelModel):
    city: str
    type: str
    line1: str
    line2: str
    phone: str
    state: str
    recipient: str
    state_code: str
    postal_code: str


class IssueInvoiceOut(CamelModel):
    buyer: IssueInvoiceOutBuyer
    lines: list[IssueInvoiceOutLinesItem]
    number: str
    seller: IssueInvoiceOutSeller
    supply: str
    totals: IssueInvoiceOutTotals
    issued_at: str
    ordered_at: str
    order_number: str
    place_of_supply: IssueInvoiceOutPlaceOfSupply
    billing_address: IssueInvoiceOutBillingAddress
    shipping_address: IssueInvoiceOutShippingAddress


class IssueInvoiceOutBuyer(CamelModel):
    name: str
    email: str
    gstin: str


class IssueInvoiceOutLinesItem(CamelModel):
    hsn: str | None = None
    sku: str | None = None
    quantity: int
    cgst_paise: int
    igst_paise: int
    sgst_paise: int
    unit_paise: int
    total_paise: int
    description: str
    taxable_paise: int
    discount_paise: int
    gst_rate_percent: float


class IssueInvoiceOutSeller(CamelModel):
    name: str
    gstin: str
    address: str
    state_code: str


class IssueInvoiceOutTotals(CamelModel):
    tax_paise: int
    cgst_paise: int
    igst_paise: int
    sgst_paise: int
    total_paise: int
    taxable_paise: int
    discount_paise: int


class IssueInvoiceOutPlaceOfSupply(CamelModel):
    state: str
    state_code: str


class IssueInvoiceOutBillingAddress(CamelModel):
    city: str
    type: str
    line1: str
    line2: str
    phone: str
    state: str
    recipient: str
    state_code: str
    postal_code: str


class IssueInvoiceOutShippingAddress(CamelModel):
    city: str
    type: str
    line1: str
    line2: str
    phone: str
    state: str
    recipient: str
    state_code: str
    postal_code: str


class ListOrdersOut(CamelModel):
    data: list[ListOrdersOutDataItem]
    page: ListOrdersOutPage


class ListOrdersOutDataItem(CamelModel):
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
    tracking: ListOrdersOutDataItemTracking | None = None
    invoice_number: str | None = None
    lines: list[ListOrdersOutDataItemLinesItem]
    customer: ListOrdersOutDataItemCustomer
    allowed_transitions: list[str]


class ListOrdersOutDataItemTracking(CamelModel):
    carrier: str
    carrier_name: str | None = None
    awb: str
    status: str
    tracking_url: str | None = None
    dispatch_date: str | None = None
    expected_delivery_date: str | None = None


class ListOrdersOutDataItemLinesItem(CamelModel):
    id: str
    product_id: str
    name: str
    quantity: int
    unit_paise: int
    line_paise: int


class ListOrdersOutDataItemCustomer(CamelModel):
    id: str
    full_name: str
    email: str


class ListOrdersOutPage(CamelModel):
    limit: int
    next_cursor: Any = None
    has_more: bool
    total: int
    total_is_estimate: bool


class ListReplacementsOut(CamelModel):
    data: list[ListReplacementsOutDataItem]
    page: ListReplacementsOutPage


class ListReplacementsOutDataItem(CamelModel):
    id: str
    reference: str
    status: str
    reason: str
    description: str
    quantity: int
    created_at: str
    decided_at: str
    order_number: str
    invoice_number: str
    order_line_id: str
    product_name: str
    sku: str
    message: str
    replacement_order_number: str
    evidence: list[ListReplacementsOutDataItemEvidenceItem]
    reverse_pickup: ListReplacementsOutDataItemReversePickup
    customer: ListReplacementsOutDataItemCustomer
    internal_note: str
    history: list[ListReplacementsOutDataItemHistoryItem]
    reviewed_by: str


class ListReplacementsOutDataItemEvidenceItem(CamelModel):
    id: str
    content_type: str
    size_bytes: int
    url: str


class ListReplacementsOutDataItemReversePickup(CamelModel):
    id: str
    kind: str
    carrier: str
    carrier_name: str | None = None
    awb: str
    tracking_url: Any = None
    dispatch_date: str | None = None
    expected_delivery_date: str | None = None
    remarks: str | None = None
    last_notified_at: str | None = None
    status: str
    created_at: str
    events: list[ListReplacementsOutDataItemReversePickupEventsItem]


class ListReplacementsOutDataItemReversePickupEventsItem(CamelModel):
    status: str
    location: str
    at: str
    source: str
    note: str


class ListReplacementsOutDataItemCustomer(CamelModel):
    id: str
    full_name: str
    email: str


class ListReplacementsOutDataItemHistoryItem(CamelModel):
    at: str
    actor: str
    status: str
    message: str


class ListReplacementsOutPage(CamelModel):
    limit: int
    next_cursor: Any = None
    has_more: bool


class RejectReplacementOut(CamelModel):
    id: str
    reference: str
    status: str
    reason: str
    description: str
    quantity: int
    created_at: str
    decided_at: str
    order_number: str
    invoice_number: str
    order_line_id: str
    product_name: str
    sku: str
    message: str
    replacement_order_number: Any = None
    evidence: list[RejectReplacementOutEvidenceItem]
    reverse_pickup: Any = None
    customer: RejectReplacementOutCustomer
    internal_note: str
    history: list[RejectReplacementOutHistoryItem]
    reviewed_by: str


class RejectReplacementOutEvidenceItem(CamelModel):
    id: str
    content_type: str
    size_bytes: int
    url: str


class RejectReplacementOutCustomer(CamelModel):
    id: str
    full_name: str
    email: str


class RejectReplacementOutHistoryItem(CamelModel):
    at: str
    actor: str
    status: str
    message: str


class RequestInformationOut(CamelModel):
    id: str
    reference: str
    status: str
    reason: str
    description: str
    quantity: int
    created_at: str
    decided_at: Any = None
    order_number: str
    invoice_number: str
    order_line_id: str
    product_name: str
    sku: str
    message: str
    replacement_order_number: Any = None
    evidence: list[RequestInformationOutEvidenceItem]
    reverse_pickup: Any = None
    customer: RequestInformationOutCustomer
    internal_note: str
    history: list[RequestInformationOutHistoryItem]
    reviewed_by: str


class RequestInformationOutEvidenceItem(CamelModel):
    id: str
    content_type: str
    size_bytes: int
    url: str


class RequestInformationOutCustomer(CamelModel):
    id: str
    full_name: str
    email: str


class RequestInformationOutHistoryItem(CamelModel):
    at: str
    actor: str
    status: str
    message: str


class ReversePickupOut(CamelModel):
    id: str
    reference: str
    status: str
    reason: str
    description: str
    quantity: int
    created_at: str
    decided_at: str
    order_number: str
    invoice_number: str
    order_line_id: str
    product_name: str
    sku: str
    message: str
    replacement_order_number: str
    evidence: list[ReversePickupOutEvidenceItem]
    reverse_pickup: ReversePickupOutReversePickup
    customer: ReversePickupOutCustomer
    internal_note: str
    history: list[ReversePickupOutHistoryItem]
    reviewed_by: str


class ReversePickupOutEvidenceItem(CamelModel):
    id: str
    content_type: str
    size_bytes: int
    url: str


class ReversePickupOutReversePickup(CamelModel):
    id: str
    kind: str
    carrier: str
    carrier_name: str | None = None
    awb: str
    tracking_url: str | None = None
    dispatch_date: str | None = None
    expected_delivery_date: str | None = None
    remarks: str | None = None
    last_notified_at: str | None = None
    status: str
    created_at: str
    events: list[ReversePickupOutReversePickupEventsItem]


class ReversePickupOutReversePickupEventsItem(CamelModel):
    status: str
    location: str
    at: str
    source: str
    note: str


class ReversePickupOutCustomer(CamelModel):
    id: str
    full_name: str
    email: str


class ReversePickupOutHistoryItem(CamelModel):
    at: str
    actor: str
    status: str
    message: str


class CreateReplacementOut(CamelModel):
    id: str
    reference: str
    status: str
    reason: str
    description: str
    quantity: int
    created_at: str
    decided_at: Any = None
    order_number: str
    invoice_number: str
    order_line_id: str
    product_name: str
    sku: str
    message: str
    replacement_order_number: Any = None
    evidence: list[CreateReplacementOutEvidenceItem]
    reverse_pickup: Any = None


class CreateReplacementOutEvidenceItem(CamelModel):
    id: str
    content_type: str
    size_bytes: int
    url: str


class MyOrdersOut(CamelModel):
    data: list[MyOrdersOutDataItem]
    page: MyOrdersOutPage


class MyOrdersOutDataItem(CamelModel):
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
    lines: list[MyOrdersOutDataItemLinesItem]


class MyOrdersOutDataItemLinesItem(CamelModel):
    id: str
    product_id: str
    name: str
    quantity: int
    unit_paise: int
    line_paise: int


class MyOrdersOutPage(CamelModel):
    limit: int
    next_cursor: str | None = None
    has_more: bool


class MyReplacementOut(CamelModel):
    id: str
    reference: str
    status: str
    reason: str
    description: str
    quantity: int
    created_at: str
    decided_at: str | None = None
    order_number: str
    invoice_number: str
    order_line_id: str
    product_name: str
    sku: str
    message: str
    replacement_order_number: str | None = None
    evidence: list[MyReplacementOutEvidenceItem]
    reverse_pickup: Any = None


class MyReplacementOutEvidenceItem(CamelModel):
    id: str
    content_type: str
    size_bytes: int
    url: str


class MyReplacementsOut(CamelModel):
    data: list[Any]
    page: MyReplacementsOutPage


class MyReplacementsOutPage(CamelModel):
    limit: int
    next_cursor: Any = None
    has_more: bool


class MyTrackingOut(CamelModel):
    order_number: str
    status: str
    shipment: MyTrackingOutShipment
    timeline: list[MyTrackingOutTimelineItem]


class MyTrackingOutShipment(CamelModel):
    id: str
    kind: str
    carrier: str
    carrier_name: str | None = None
    awb: str
    tracking_url: str | None = None
    dispatch_date: str | None = None
    expected_delivery_date: str | None = None
    status: str
    created_at: str
    events: list[MyTrackingOutShipmentEventsItem]


class MyTrackingOutShipmentEventsItem(CamelModel):
    status: str
    location: str
    at: str
    source: str


class MyTrackingOutTimelineItem(CamelModel):
    status: str
    at: str
    note: str


class ProvideInformationOut(CamelModel):
    id: str
    reference: str
    status: str
    reason: str
    description: str
    quantity: int
    created_at: str
    decided_at: Any = None
    order_number: str
    invoice_number: str
    order_line_id: str
    product_name: str
    sku: str
    message: str
    replacement_order_number: Any = None
    evidence: list[ProvideInformationOutEvidenceItem]
    reverse_pickup: Any = None


class ProvideInformationOutEvidenceItem(CamelModel):
    id: str
    content_type: str
    size_bytes: int
    url: str


class ReorderOut(CamelModel):
    order_number: str
    items: list[ReorderOutItemsItem]
    has_changes: bool
    added: list[ReorderOutAddedItem]
    skipped: list[ReorderOutSkippedItem]
    cart: ReorderOutCart


class ReorderOutItemsItem(CamelModel):
    product_id: str
    name: str
    image: str
    requested_quantity: int
    previous_unit_paise: int
    state: str
    available_quantity: int
    current_unit_paise: int | None = None
    price_changed: bool
    pre_order: bool


class ReorderOutAddedItem(CamelModel):
    product_id: str
    name: str


class ReorderOutSkippedItem(CamelModel):
    product_id: str
    name: str
    reason: str


class ReorderOutCart(CamelModel):
    id: str
    items: list[ReorderOutCartItemsItem]
    coupon: Any = None
    offer: Any = None
    totals: ReorderOutCartTotals
    has_pre_order: bool
    warnings: list[Any]
    updated_at: str


class ReorderOutCartItemsItem(CamelModel):
    id: str
    quantity: int
    unit_paise: int
    line_paise: int
    max_quantity: int
    unavailable: bool
    product: ReorderOutCartItemsItemProduct
    pre_order: bool
    expected_available_on: Any = None
    bulk_tier: Any = None


class ReorderOutCartItemsItemProduct(CamelModel):
    id: str
    slug: str
    sku: str
    name: str
    brand: ReorderOutCartItemsItemProductBrand
    category: ReorderOutCartItemsItemProductCategory
    primary_image: ReorderOutCartItemsItemProductPrimaryImage
    price: ReorderOutCartItemsItemProductPrice
    rating: ReorderOutCartItemsItemProductRating
    availability: ReorderOutCartItemsItemProductAvailability
    badges: list[Any]
    spec_highlights: list[ReorderOutCartItemsItemProductSpecHighlightsItem]


class ReorderOutCartItemsItemProductBrand(CamelModel):
    id: str
    name: str


class ReorderOutCartItemsItemProductCategory(CamelModel):
    id: str
    name: str
    slug: str
    path: list[str]


class ReorderOutCartItemsItemProductPrimaryImage(CamelModel):
    id: str
    url: str
    alt: str
    is_primary: bool
    sort_order: int


class ReorderOutCartItemsItemProductPrice(CamelModel):
    selling_paise: int
    mrp_paise: Any = None
    discount_percent: Any = None
    tax_inclusive: bool
    gst_rate_percent: float
    active_deal: Any = None


class ReorderOutCartItemsItemProductRating(CamelModel):
    average: float
    count: int


class ReorderOutCartItemsItemProductAvailability(CamelModel):
    state: str
    available: int
    expected_available_on: Any = None


class ReorderOutCartItemsItemProductSpecHighlightsItem(CamelModel):
    key: str
    label: str
    value: str
    numeric: float | None = None
    unit: str | None = None


class ReorderOutCartTotals(CamelModel):
    item_count: int
    subtotal_paise: int
    discount_paise: int
    total_paise: int
    free_shipping_remaining_paise: int
    tax_inclusive: bool


class ReorderPreviewOut(CamelModel):
    order_number: str
    items: list[ReorderPreviewOutItemsItem]
    has_changes: bool


class ReorderPreviewOutItemsItem(CamelModel):
    product_id: str
    name: str
    image: str
    requested_quantity: int
    previous_unit_paise: int
    state: str
    available_quantity: int
    current_unit_paise: int | None = None
    price_changed: bool
    pre_order: bool


class UploadEvidenceOut(CamelModel):
    id: str
    content_type: str
    size_bytes: int


# ───────────── order detail (customer and staff views) ─────────────
class OrderLineOut(CamelModel):
    id: str
    product_id: str
    sku: str
    name: str
    spec_snapshot: list[dict[str, Any]] | None = None
    image: str | None = None
    quantity: int
    unit_paise: int
    discount_paise: int
    taxable_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    line_paise: int
    pre_order: bool
    expected_available_on: Any | None = None
    model_config = CamelModel.model_config | {"extra": "allow"}  # replacement-eligibility flags ride along


class OrderTotalsOut(CamelModel):
    subtotal_paise: int
    discount_paise: int
    shipping_paise: int
    tax_paise: int
    total_paise: int
    taxable_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int


class OrderTrackingOut(CamelModel):
    carrier: str | None = None
    carrier_name: str | None = None
    awb: str | None = None
    status: str | None = None
    tracking_url: str | None = None
    dispatch_date: Any | None = None
    expected_delivery_date: Any | None = None


class OrderPaymentOut(CamelModel):
    id: str
    status: str
    method: str | None = None
    attempt: int
    amount_paise: int
    failure_message: str | None = None
    retry_until: Any | None = None
    paid_at: Any | None = None


class OrderInvoiceOut(CamelModel):
    number: str
    issued_at: Any
    download_url: str | None = None


class OrderEventOut(CamelModel):
    status: str | None = None
    at: Any
    note: str | None = None
    id: str | None = None
    from_status: str | None = Field(default=None, alias="from")
    to: str | None = None
    actor: dict[str, Any] | None = None


class OrderShipmentEventOut(CamelModel):
    status: str
    location: str | None = None
    at: Any
    source: str | None = None
    note: str | None = None


class OrderShipmentOut(CamelModel):
    id: str
    kind: str
    carrier: str | None = None
    carrier_name: str | None = None
    awb: str | None = None
    tracking_url: str | None = None
    dispatch_date: Any | None = None
    expected_delivery_date: Any | None = None
    remarks: str | None = None
    last_notified_at: Any | None = None
    status: str
    created_at: Any
    events: list[OrderShipmentEventOut]


class OrderNoteOut(CamelModel):
    id: str
    author: str
    body: str
    at: Any


class OrderCustomerOut(CamelModel):
    id: str
    full_name: str
    email: str
    phone: str | None = None
    type: str | None = None


class OrderDetailBaseOut(CamelModel):
    """What both the customer and the staff see of one order."""

    id: str
    order_number: str
    kind: str
    status: str
    payment_status: str
    placed_at: Any
    total_paise: int
    item_count: int
    b2b: bool = Field(..., alias="b2b")
    channel: str | None = None
    has_pre_order: bool
    thumbnail: str | None = None
    headline: str
    tracking: OrderTrackingOut | None = None
    invoice_number: str | None = None
    lines: list[OrderLineOut]
    supply: str | None = None
    coupon: str | None = None
    gstin: str | None = None
    shipping_address: dict[str, Any]
    billing_address: dict[str, Any] | None = None
    totals: OrderTotalsOut
    payment_deadline: Any | None = None
    payment: OrderPaymentOut | None = None
    cancel_reason: str | None = None
    delivered_at: Any | None = None
    replaces_order_number: str | None = None
    invoice: OrderInvoiceOut | None = None
    shipments: list[OrderShipmentOut]
    replacement_requests: list[dict[str, Any]]


class OrderDetailOut(OrderDetailBaseOut):
    """What the signed-in customer sees of one order."""

    timeline: list[OrderEventOut]
    can_cancel: bool


class AdminOrderDetailOut(OrderDetailBaseOut):
    """The staff view: adds the customer, internal notes, every payment attempt and the next allowed steps."""

    customer: OrderCustomerOut
    events: list[OrderEventOut]
    notes: list[OrderNoteOut]
    payments: list[dict[str, Any]]
    allowed_transitions: list[str]
    customer_note: str | None = None
    version: int
    payment_reversal_pending: bool
