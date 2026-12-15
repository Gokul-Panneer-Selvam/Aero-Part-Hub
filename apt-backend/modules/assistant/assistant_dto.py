"""Assistant request and response models."""
from __future__ import annotations

from typing import Any

from pydantic import Field

from dto.base_dto import CamelModel, StrictModel


# ───────────── request models ─────────────
class MessageIn(StrictModel):
    text: str = Field(max_length=5000)  # the real limit is a setting; this only bounds what is read


class HandoffIn(StrictModel):
    summary: str = Field(default="", max_length=5000)


class SyncIn(StrictModel):
    catalogue_version: str = Field(min_length=8, max_length=64)


# ───────────── generated response models ─────────────
class CreateJobOut(CamelModel):
    id: str
    status: str
    catalogue_version: str
    retry_of: Any = None
    error: Any = None
    counts: CreateJobOutCounts
    created_at: str
    started_at: Any = None
    finished_at: Any = None
    progress: CreateJobOutProgress


class CreateJobOutCounts(CamelModel):
    new: int
    updated: int
    removed: int
    indexed: int
    failed: int


class CreateJobOutProgress(CamelModel):
    total: int
    done: int


class ExportChatLogsOut(CamelModel):
    data: list[ExportChatLogsOutDataItem]
    count: int


class ExportChatLogsOutDataItem(CamelModel):
    conversation_id: str
    ticket_reference: str
    customer_id: str
    seq: int
    role: str
    kind: str
    text: str
    created_at: str


class GetJobOut(CamelModel):
    id: str
    status: str
    catalogue_version: str
    retry_of: str | None = None
    error: str | None = None
    counts: GetJobOutCounts
    created_at: str
    started_at: str | None = None
    finished_at: str | None = None
    progress: GetJobOutProgress
    items: list[GetJobOutItemsItem]


class GetJobOutCounts(CamelModel):
    new: int
    updated: int
    removed: int
    indexed: int
    failed: int


class GetJobOutProgress(CamelModel):
    total: int
    done: int


class GetJobOutItemsItem(CamelModel):
    product_id: str
    sku: str
    name: str
    change_type: str
    changed_fields: list[str]
    result: str
    error: str | None = None


class HandoffOut(CamelModel):
    ticket_reference: str
    contact_phone: str
    conversation_status: str


class ListJobsOut(CamelModel):
    data: list[ListJobsOutDataItem]
    page: ListJobsOutPage


class ListJobsOutDataItem(CamelModel):
    id: str
    status: str
    catalogue_version: str
    retry_of: Any = None
    error: Any = None
    counts: ListJobsOutDataItemCounts
    created_at: str
    started_at: str
    finished_at: str


class ListJobsOutDataItemCounts(CamelModel):
    new: int
    updated: int
    removed: int
    indexed: int
    failed: int


class ListJobsOutPage(CamelModel):
    limit: int
    next_cursor: Any = None
    has_more: bool


class PreviewOut(CamelModel):
    catalogue_version: str
    counts: PreviewOutCounts
    up_to_date: bool
    snapshot_size: int
    saleable_products: int
    items: list[PreviewOutItemsItem]
    last_completed_sync: PreviewOutLastCompletedSync
    active_job: PreviewOutActiveJob | None = None


class PreviewOutCounts(CamelModel):
    new: int
    updated: int
    removed: int


class PreviewOutItemsItem(CamelModel):
    product_id: str
    sku: str
    name: str
    change_type: str
    changed_fields: list[str]


class PreviewOutLastCompletedSync(CamelModel):
    id: str
    status: str
    catalogue_version: str
    retry_of: str | None = None
    error: Any = None
    counts: PreviewOutLastCompletedSyncCounts
    created_at: str
    started_at: str
    finished_at: str


class PreviewOutLastCompletedSyncCounts(CamelModel):
    new: int
    updated: int
    removed: int
    indexed: int
    failed: int


class PreviewOutActiveJob(CamelModel):
    id: str
    status: str
    catalogue_version: str
    retry_of: Any = None
    error: Any = None
    counts: PreviewOutActiveJobCounts
    created_at: str
    started_at: str | None = None
    finished_at: Any = None
    progress: PreviewOutActiveJobProgress


class PreviewOutActiveJobCounts(CamelModel):
    new: int
    updated: int
    removed: int
    indexed: int
    failed: int


class PreviewOutActiveJobProgress(CamelModel):
    total: int
    done: int


class RetryJobOut(CamelModel):
    id: str
    status: str
    catalogue_version: str
    retry_of: str
    error: Any = None
    counts: RetryJobOutCounts
    created_at: str
    started_at: Any = None
    finished_at: Any = None
    progress: RetryJobOutProgress


class RetryJobOutCounts(CamelModel):
    new: int
    updated: int
    removed: int
    indexed: int
    failed: int


class RetryJobOutProgress(CamelModel):
    total: int
    done: int


class SendOut(CamelModel):
    message: SendOutMessage
    handoff: SendOutHandoff | None = None
    sign_in_required: bool
    conversation_status: str


class SendOutMessage(CamelModel):
    id: str
    seq: int
    role: str
    kind: str
    text: str
    products: list[SendOutMessageProductsItem]
    created_at: str


class SendOutMessageProductsItem(CamelModel):
    id: str
    slug: str
    sku: str
    name: str
    brand: SendOutMessageProductsItemBrand
    category: SendOutMessageProductsItemCategory
    primary_image: SendOutMessageProductsItemPrimaryImage
    price: SendOutMessageProductsItemPrice
    rating: SendOutMessageProductsItemRating
    availability: SendOutMessageProductsItemAvailability
    badges: list[str]
    spec_highlights: list[SendOutMessageProductsItemSpecHighlightsItem]
    canonical_url: str


class SendOutMessageProductsItemBrand(CamelModel):
    id: str
    name: str


class SendOutMessageProductsItemCategory(CamelModel):
    id: str
    name: str
    slug: str
    path: list[str]


class SendOutMessageProductsItemPrimaryImage(CamelModel):
    id: str
    url: str
    alt: str
    is_primary: bool
    sort_order: int


class SendOutMessageProductsItemPrice(CamelModel):
    selling_paise: int
    mrp_paise: int | None = None
    discount_percent: int | None = None
    tax_inclusive: bool
    gst_rate_percent: float
    active_deal: SendOutMessageProductsItemPriceActiveDeal | None = None


class SendOutMessageProductsItemPriceActiveDeal(CamelModel):
    deal_id: str
    name: str
    ends_at: str


class SendOutMessageProductsItemRating(CamelModel):
    average: float
    count: int


class SendOutMessageProductsItemAvailability(CamelModel):
    state: str
    available: int
    expected_available_on: Any = None


class SendOutMessageProductsItemSpecHighlightsItem(CamelModel):
    key: str
    label: str
    value: str
    numeric: float | None = None
    unit: str | None = None


class SendOutHandoff(CamelModel):
    ticket_reference: str
    contact_phone: str


class StartOut(CamelModel):
    id: str
    status: str
    messages: list[StartOutMessagesItem]
    chat_token: str | None = None


class StartOutMessagesItem(CamelModel):
    id: str
    seq: int
    role: str
    kind: str
    text: str
    products: list[Any]
    created_at: str


class TranscriptOut(CamelModel):
    id: str
    status: str
    messages: list[TranscriptOutMessagesItem]


class TranscriptOutMessagesItem(CamelModel):
    id: str
    seq: int
    role: str
    kind: str
    text: str
    products: list[TranscriptOutMessagesItemProductsItem]
    created_at: str


class TranscriptOutMessagesItemProductsItem(CamelModel):
    id: str
    slug: str
    sku: str
    name: str
    brand: TranscriptOutMessagesItemProductsItemBrand
    category: TranscriptOutMessagesItemProductsItemCategory
    primary_image: TranscriptOutMessagesItemProductsItemPrimaryImage
    price: TranscriptOutMessagesItemProductsItemPrice
    rating: TranscriptOutMessagesItemProductsItemRating
    availability: TranscriptOutMessagesItemProductsItemAvailability
    badges: list[str]
    spec_highlights: list[TranscriptOutMessagesItemProductsItemSpecHighlightsItem]
    canonical_url: str


class TranscriptOutMessagesItemProductsItemBrand(CamelModel):
    id: str
    name: str


class TranscriptOutMessagesItemProductsItemCategory(CamelModel):
    id: str
    name: str
    slug: str
    path: list[str]


class TranscriptOutMessagesItemProductsItemPrimaryImage(CamelModel):
    id: str
    url: str
    alt: str
    is_primary: bool
    sort_order: int


class TranscriptOutMessagesItemProductsItemPrice(CamelModel):
    selling_paise: int
    mrp_paise: int
    discount_percent: int
    tax_inclusive: bool
    gst_rate_percent: float
    active_deal: TranscriptOutMessagesItemProductsItemPriceActiveDeal


class TranscriptOutMessagesItemProductsItemPriceActiveDeal(CamelModel):
    deal_id: str
    name: str
    ends_at: str


class TranscriptOutMessagesItemProductsItemRating(CamelModel):
    average: float
    count: int


class TranscriptOutMessagesItemProductsItemAvailability(CamelModel):
    state: str
    available: int
    expected_available_on: Any = None


class TranscriptOutMessagesItemProductsItemSpecHighlightsItem(CamelModel):
    key: str
    label: str
    value: str
    numeric: float | None = None
    unit: str | None = None
