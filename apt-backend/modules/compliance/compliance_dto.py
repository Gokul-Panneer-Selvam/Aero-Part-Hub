"""Compliance request and response models."""
from __future__ import annotations

from typing import Any

from pydantic import Field

from dto.base_dto import CamelModel, StrictModel
from typing import Literal
from datetime import date


# ───────────── request models ─────────────
class DraftIn(StrictModel):
    title: str = Field(min_length=3, max_length=120)
    body: str = Field(min_length=20, max_length=60000)
    effective_on: date | None = None
    change_note: str = Field(default="", max_length=300)


class PublishIn(StrictModel):
    legal_reviewed_by: str = Field(min_length=2, max_length=120)
    legal_reviewed_on: date


class DgcaIn(StrictModel):
    dgca_category_slugs: list[str] = Field(max_length=10)
    dgca_default_note: str = Field(min_length=20, max_length=2000)


class ErasureIn(StrictModel):
    reason: str = Field(default="", max_length=1000)
    confirm: Literal[True]


class RejectIn(StrictModel):
    note: str = Field(min_length=3, max_length=500)


# ───────────── generated response models ─────────────
class AdminBlockersOut(CamelModel):
    data: list[AdminBlockersOutDataItem]


class AdminBlockersOutDataItem(CamelModel):
    kind: str
    reference: str
    status: str


class AdminDgcaOut(CamelModel):
    dgca_category_slugs: list[str]
    dgca_default_note: str


class AdminDgcaGapsOut(CamelModel):
    data: list[AdminDgcaGapsOutDataItem]


class AdminDgcaGapsOutDataItem(CamelModel):
    product_id: str
    sku: str
    name: str
    publication: str


class AdminDgcaSaveOut(CamelModel):
    dgca_category_slugs: list[str]
    dgca_default_note: str


class AdminDraftOut(CamelModel):
    id: str
    slug: str
    version: int
    title: str
    body: str
    status: str
    change_note: str
    effective_on: str | None = None
    legal_reviewed_by: Any = None
    legal_reviewed_on: Any = None
    created_by: str
    published_by: Any = None
    published_at: Any = None
    updated_at: str


class AdminFulfilOut(CamelModel):
    id: str
    kind: str
    status: str
    customer_id: str
    customer_email: str
    reason: str
    requested_at: str
    due_on: str
    overdue: bool
    handled_by: str
    handled_at: str
    outcome_note: str


class AdminPoliciesOut(CamelModel):
    data: list[AdminPoliciesOutDataItem]


class AdminPoliciesOutDataItem(CamelModel):
    slug: str
    title: str
    published: AdminPoliciesOutDataItemPublished
    draft: Any = None
    legal_reviewed: bool
    needs_attention: bool


class AdminPoliciesOutDataItemPublished(CamelModel):
    id: str
    slug: str
    version: int
    title: str
    body: str
    status: str
    change_note: str
    effective_on: str
    legal_reviewed_by: str | None = None
    legal_reviewed_on: str | None = None
    created_by: str | None = None
    published_by: str | None = None
    published_at: str
    updated_at: str


class AdminPrivacyOut(CamelModel):
    data: list[AdminPrivacyOutDataItem]


class AdminPrivacyOutDataItem(CamelModel):
    id: str
    kind: str
    status: str
    customer_id: str
    customer_email: str
    reason: str
    requested_at: str
    due_on: str
    overdue: bool
    handled_by: str | None = None
    handled_at: str | None = None
    outcome_note: str


class AdminPublishOut(CamelModel):
    id: str
    slug: str
    version: int
    title: str
    body: str
    status: str
    change_note: str
    effective_on: str
    legal_reviewed_by: str
    legal_reviewed_on: str
    created_by: str
    published_by: str
    published_at: str
    updated_at: str


class AdminRejectOut(CamelModel):
    id: str
    kind: str
    status: str
    customer_id: str
    customer_email: str
    reason: str
    requested_at: str
    due_on: str
    overdue: bool
    handled_by: str
    handled_at: str
    outcome_note: str


class AdminStarterOut(CamelModel):
    title: str
    body: str


class AdminVersionOut(CamelModel):
    id: str
    slug: str
    version: int
    title: str
    body: str
    status: str
    change_note: str
    effective_on: str
    legal_reviewed_by: Any = None
    legal_reviewed_on: Any = None
    created_by: Any = None
    published_by: Any = None
    published_at: str
    updated_at: str


class AdminVersionsOut(CamelModel):
    data: list[AdminVersionsOutDataItem]


class AdminVersionsOutDataItem(CamelModel):
    id: str
    slug: str
    version: int
    title: str
    status: str
    change_note: str
    effective_on: str
    legal_reviewed_by: str | None = None
    legal_reviewed_on: str | None = None
    created_by: str | None = None
    published_by: str | None = None
    published_at: str
    updated_at: str


class DataExportOut(CamelModel):
    generated_at: str
    profile: DataExportOutProfile
    addresses: list[DataExportOutAddressesItem]
    orders: list[DataExportOutOrdersItem]
    quotes: list[DataExportOutQuotesItem]
    support_tickets: list[Any]
    chat_messages: list[Any]
    wishlist_product_ids: list[str]
    reviews: list[Any]
    notification_preferences: Any = None
    consent_history: list[Any]
    push_devices: list[Any]
    note: str


class DataExportOutProfile(CamelModel):
    id: str
    full_name: str
    email: str
    phone: Any = None
    alternate_phone: Any = None
    gstin: Any = None
    account_type: str
    notification_channel: str
    created_at: str
    last_login_at: str


class DataExportOutAddressesItem(CamelModel):
    recipient: str
    phone: str
    line1: str
    line2: str
    city: str
    state: str
    postal_code: str
    type: str
    is_default: bool


class DataExportOutOrdersItem(CamelModel):
    order_number: str
    status: str
    payment_status: str
    total_paise: int
    gstin: Any = None
    created_at: str
    shipping_address: DataExportOutOrdersItemShippingAddress


class DataExportOutOrdersItemShippingAddress(CamelModel):
    city: str
    type: str
    line1: str
    line2: str
    phone: str
    state: str
    recipient: str
    state_code: str
    postal_code: str


class DataExportOutQuotesItem(CamelModel):
    reference: str
    company: str
    contact_name: str
    phone: str
    email: str
    gstin: Any = None
    product_name: str
    quantity: int
    status: str
    notes: str
    created_at: str


class MyRequestsOut(CamelModel):
    data: list[MyRequestsOutDataItem]


class MyRequestsOutDataItem(CamelModel):
    id: str
    kind: str
    status: str
    customer_id: str
    customer_email: str
    reason: str
    requested_at: str
    due_on: str
    overdue: bool
    handled_by: Any = None
    handled_at: Any = None
    outcome_note: str


class PoliciesOut(CamelModel):
    data: list[PoliciesOutDataItem]


class PoliciesOutDataItem(CamelModel):
    slug: str
    title: str
    last_updated: str
    url: str
    linked_from: list[str]


class PolicyOut(CamelModel):
    slug: str
    title: str
    body: str
    version: int
    last_updated: str
    effective_on: str
    facts: list[PolicyOutFactsItem]
    url: str
    linked_from: list[str]


class PolicyOutFactsItem(CamelModel):
    label: str
    value: str


class RequestErasureOut(CamelModel):
    id: str
    kind: str
    status: str
    customer_id: str
    customer_email: str
    reason: str
    requested_at: str
    due_on: str
    overdue: bool
    handled_by: Any = None
    handled_at: Any = None
    outcome_note: str
