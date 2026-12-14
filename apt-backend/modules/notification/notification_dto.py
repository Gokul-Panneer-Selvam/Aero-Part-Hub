"""Notification request and response models."""
from __future__ import annotations

from typing import Any

from pydantic import Field

from dto.base_dto import CamelModel, StrictModel
from typing import Literal
from datetime import datetime
from pydantic import model_validator


# ───────────── request models ─────────────
Channel = Literal["email", "push", "whatsapp"]


class PreferencesIn(StrictModel):
    marketing_email: bool | None = None
    marketing_push: bool | None = None
    marketing_whatsapp: bool | None = None

    @model_validator(mode="after")
    def _something(self):
        if self.marketing_email is None and self.marketing_push is None and self.marketing_whatsapp is None:
            raise ValueError("Send at least one preference.")
        return self


class DeviceIn(StrictModel):
    token: str = Field(min_length=10, max_length=250)
    platform: Literal["ios", "android", "web"]


class TokenIn(StrictModel):
    token: str = Field(min_length=10, max_length=2000)


class AudienceIn(StrictModel):
    type: Literal["all_customers", "b2c", "b2b", "recent_buyers", "wishlist_of"]
    days: int | None = Field(default=None, ge=1, le=365)
    product_id: str | None = Field(default=None, max_length=40)


class BroadcastIn(StrictModel):
    channels: list[Channel] = Field(min_length=1, max_length=3)
    audience: AudienceIn
    title: str | None = Field(default=None, min_length=3, max_length=80)
    subject: str | None = Field(default=None, min_length=3, max_length=120)
    message: str = Field(min_length=5, max_length=500)
    details: list[str] = Field(default_factory=list, max_length=6)
    valid_until: str | None = Field(default=None, max_length=60)
    cta_url: str | None = Field(default=None, max_length=300)
    deal_id: str | None = Field(default=None, max_length=40)
    coupon_id: str | None = Field(default=None, max_length=40)
    scheduled_for: datetime | None = None

    @model_validator(mode="after")
    def _unique_channels(self):
        if len(set(self.channels)) != len(self.channels):
            raise ValueError("List each channel once.")
        return self

    def as_dict(self) -> dict:
        return {**self.model_dump(), "audience": {k: v for k, v in self.audience.model_dump().items() if v is not None}, "channels": list(self.channels)}


class UnsubscribeIn(StrictModel):
    token: str = Field(min_length=10, max_length=2000)


# ───────────── generated response models ─────────────
class CancelBroadcastOut(CamelModel):
    id: str
    title: str
    subject: str
    message: str
    details: list[Any]
    valid_until: Any = None
    cta_url: str
    channels: list[str]
    audience: CancelBroadcastOutAudience
    deal_id: Any = None
    coupon_id: Any = None
    status: str
    scheduled_for: str
    audience_size: int
    created_at: str
    sent_at: Any = None
    cancelled_at: str


class CancelBroadcastOutAudience(CamelModel):
    type: str
    product_id: str = Field(..., alias="product_id")


class CreateBroadcastOut(CamelModel):
    id: str
    title: str
    subject: str
    message: str
    details: list[str]
    valid_until: str | None = None
    cta_url: str
    channels: list[str]
    audience: CreateBroadcastOutAudience
    deal_id: Any = None
    coupon_id: Any = None
    status: str
    scheduled_for: str | None = None
    audience_size: int
    created_at: str
    sent_at: str | None = None
    cancelled_at: Any = None
    metrics: CreateBroadcastOutMetrics


class CreateBroadcastOutAudience(CamelModel):
    type: str
    product_id: str = Field(..., alias="product_id")


class CreateBroadcastOutMetrics(CamelModel):
    totals: CreateBroadcastOutMetricsTotals
    by_channel: CreateBroadcastOutMetricsByChannel
    delivery_complete: bool
    conversions: Any = None
    note: str


class CreateBroadcastOutMetricsTotals(CamelModel):
    total: int
    queued: int
    sent: int
    skipped: int
    failed: int
    delivered: int
    opened: int
    clicked: int
    bounced: int


class CreateBroadcastOutMetricsByChannel(CamelModel):
    email: CreateBroadcastOutMetricsByChannelEmail | None = None
    push: CreateBroadcastOutMetricsByChannelPush | None = None
    whatsapp: CreateBroadcastOutMetricsByChannelWhatsapp | None = None


class CreateBroadcastOutMetricsByChannelEmail(CamelModel):
    total: int
    queued: int
    sent: int
    skipped: int
    failed: int
    delivered: int
    opened: int
    clicked: int
    bounced: int


class CreateBroadcastOutMetricsByChannelPush(CamelModel):
    total: int
    queued: int
    sent: int
    skipped: int
    failed: int
    delivered: int
    opened: int
    clicked: int
    bounced: int


class CreateBroadcastOutMetricsByChannelWhatsapp(CamelModel):
    total: int
    queued: int
    sent: int
    skipped: int
    failed: int
    delivered: int
    opened: int
    clicked: int
    bounced: int


class DeliveryReceiptsOut(CamelModel):
    received: int
    matched: int
    unknown: int


class GetBroadcastOut(CamelModel):
    id: str
    title: str
    subject: str
    message: str
    details: list[str]
    valid_until: str | None = None
    cta_url: str
    channels: list[str]
    audience: GetBroadcastOutAudience
    deal_id: Any = None
    coupon_id: Any = None
    status: str
    scheduled_for: str | None = None
    audience_size: int
    created_at: str
    sent_at: str
    cancelled_at: Any = None
    metrics: GetBroadcastOutMetrics


class GetBroadcastOutAudience(CamelModel):
    type: str
    product_id: str = Field(..., alias="product_id")


class GetBroadcastOutMetrics(CamelModel):
    totals: GetBroadcastOutMetricsTotals
    by_channel: GetBroadcastOutMetricsByChannel
    delivery_complete: bool
    conversions: Any = None
    note: str


class GetBroadcastOutMetricsTotals(CamelModel):
    total: int
    queued: int
    sent: int
    skipped: int
    failed: int
    delivered: int
    opened: int
    clicked: int
    bounced: int


class GetBroadcastOutMetricsByChannel(CamelModel):
    email: GetBroadcastOutMetricsByChannelEmail | None = None
    push: GetBroadcastOutMetricsByChannelPush | None = None
    whatsapp: GetBroadcastOutMetricsByChannelWhatsapp | None = None


class GetBroadcastOutMetricsByChannelEmail(CamelModel):
    total: int
    queued: int
    sent: int
    skipped: int
    failed: int
    delivered: int
    opened: int
    clicked: int
    bounced: int


class GetBroadcastOutMetricsByChannelPush(CamelModel):
    total: int
    queued: int
    sent: int
    skipped: int
    failed: int
    delivered: int
    opened: int
    clicked: int
    bounced: int


class GetBroadcastOutMetricsByChannelWhatsapp(CamelModel):
    total: int
    queued: int
    sent: int
    skipped: int
    failed: int
    delivered: int
    opened: int
    clicked: int
    bounced: int


class GetPreferencesOut(CamelModel):
    marketing: GetPreferencesOutMarketing
    available_channels: GetPreferencesOutAvailableChannels
    history: list[GetPreferencesOutHistoryItem]
    note: str


class GetPreferencesOutMarketing(CamelModel):
    email: bool
    push: bool
    whatsapp: bool


class GetPreferencesOutAvailableChannels(CamelModel):
    email: bool
    push: bool
    whatsapp: bool


class GetPreferencesOutHistoryItem(CamelModel):
    channel: str
    granted: bool
    source: str
    at: str


class ListBroadcastsOut(CamelModel):
    data: list[ListBroadcastsOutDataItem]
    page: ListBroadcastsOutPage


class ListBroadcastsOutDataItem(CamelModel):
    id: str
    title: str
    subject: str
    message: str
    details: list[str]
    valid_until: str
    cta_url: str
    channels: list[str]
    audience: ListBroadcastsOutDataItemAudience
    deal_id: Any = None
    coupon_id: Any = None
    status: str
    scheduled_for: Any = None
    audience_size: int
    created_at: str
    sent_at: str
    cancelled_at: Any = None


class ListBroadcastsOutDataItemAudience(CamelModel):
    type: str
    product_id: str = Field(..., alias="product_id")


class ListBroadcastsOutPage(CamelModel):
    limit: int
    next_cursor: Any = None
    has_more: bool


class ListOutboxOut(CamelModel):
    data: list[ListOutboxOutDataItem]
    page: ListOutboxOutPage
    max_attempts: int


class ListOutboxOutDataItem(CamelModel):
    id: str
    template: str
    channel: str
    category: str
    recipient: str
    status: str
    attempts: int
    last_error: str | None = None
    next_attempt_at: str | None = None
    broadcast_id: str | None = None
    created_at: str
    sent_at: str | None = None
    delivered_at: str | None = None
    opened_at: str | None = None
    clicked_at: str | None = None
    bounced_at: str | None = None


class ListOutboxOutPage(CamelModel):
    limit: int
    next_cursor: str | None = None
    has_more: bool


class PreviewBroadcastOut(CamelModel):
    content: PreviewBroadcastOutContent
    audience_size: int
    audience_customers: int
    channels: PreviewBroadcastOutChannels
    previews: PreviewBroadcastOutPreviews
    warnings: list[PreviewBroadcastOutWarningsItem]
    available_channels: PreviewBroadcastOutAvailableChannels


class PreviewBroadcastOutContent(CamelModel):
    title: str
    subject: str
    message: str
    details: list[str]
    valid_until: str | None = Field(None, alias="valid_until")
    cta_url: str = Field(..., alias="cta_url")


class PreviewBroadcastOutChannels(CamelModel):
    email: PreviewBroadcastOutChannelsEmail
    push: PreviewBroadcastOutChannelsPush | None = None


class PreviewBroadcastOutChannelsEmail(CamelModel):
    recipients: int
    opted_out: int
    suppressed: int
    no_destination: int


class PreviewBroadcastOutChannelsPush(CamelModel):
    recipients: int
    opted_out: int
    suppressed: int
    no_destination: int


class PreviewBroadcastOutPreviews(CamelModel):
    email: PreviewBroadcastOutPreviewsEmail
    push: PreviewBroadcastOutPreviewsPush | None = None
    whatsapp: PreviewBroadcastOutPreviewsWhatsapp | None = None


class PreviewBroadcastOutPreviewsEmail(CamelModel):
    subject: str
    text: str
    html: str


class PreviewBroadcastOutPreviewsPush(CamelModel):
    title: str
    body: str
    url: str


class PreviewBroadcastOutPreviewsWhatsapp(CamelModel):
    template: str
    values: list[str]


class PreviewBroadcastOutWarningsItem(CamelModel):
    code: str
    channel: str


class PreviewBroadcastOutAvailableChannels(CamelModel):
    email: bool
    push: bool
    whatsapp: bool


class PutPreferencesOut(CamelModel):
    marketing: PutPreferencesOutMarketing
    available_channels: PutPreferencesOutAvailableChannels
    history: list[PutPreferencesOutHistoryItem]
    note: str


class PutPreferencesOutMarketing(CamelModel):
    email: bool
    push: bool
    whatsapp: bool


class PutPreferencesOutAvailableChannels(CamelModel):
    email: bool
    push: bool
    whatsapp: bool


class PutPreferencesOutHistoryItem(CamelModel):
    channel: str
    granted: bool
    source: str
    at: str


class RegisterMyDeviceOut(CamelModel):
    id: str
    platform: str
    active: bool


class RegisterStaffDeviceOut(CamelModel):
    id: str
    platform: str
    active: bool


class RetryNotificationOut(CamelModel):
    id: str
    status: str


class UnsubscribeOut(CamelModel):
    channel: str
    opted_out: bool


class UnsubscribeInfoOut(CamelModel):
    channel: str
    confirm_required: bool


class UnsubscribeOneClickOut(CamelModel):
    channel: str
    opted_out: bool
