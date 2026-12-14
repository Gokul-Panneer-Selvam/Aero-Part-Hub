"""Payment request and response models."""
from __future__ import annotations

from typing import Any

from pydantic import Field

from dto.base_dto import CamelModel, StrictModel


# ───────────── request models ─────────────
class VerifyIn(StrictModel):
    razorpay_payment_id: str = Field(min_length=5, max_length=60)
    razorpay_order_id: str = Field(min_length=5, max_length=60)
    razorpay_signature: str = Field(min_length=10, max_length=200)


# ───────────── generated response models ─────────────
class CancelUnpaidOut(CamelModel):
    order_number: str
    status: str
    payment_status: str


class CreateSessionOut(CamelModel):
    payment_id: str
    provider: str
    key_id: str
    provider_order_id: str
    amount_paise: int
    currency: str
    attempt: int
    retry_until: str
    prefill: CreateSessionOutPrefill


class CreateSessionOutPrefill(CamelModel):
    name: str
    email: str
    contact: str


class GetPaymentOut(CamelModel):
    id: str
    order_number: str
    provider: str
    provider_order_id: str
    provider_payment_id: Any = None
    status: str
    method: Any = None
    amount_paise: int
    currency: str
    attempt: int
    failure_code: Any = None
    failure_message: Any = None
    retry_until: str
    created_at: str
    paid_at: Any = None
    order_status: str
    order_payment_status: str


class ListPaymentsOut(CamelModel):
    data: list[ListPaymentsOutDataItem]
    page: ListPaymentsOutPage


class ListPaymentsOutDataItem(CamelModel):
    id: str
    order_number: str
    provider: str
    provider_order_id: str
    provider_payment_id: str | None = None
    status: str
    method: str | None = None
    amount_paise: int
    currency: str
    attempt: int
    failure_code: str | None = None
    failure_message: str | None = None
    retry_until: str | None = None
    created_at: str
    paid_at: str | None = None
    review_reason: str | None = None
    customer: ListPaymentsOutDataItemCustomer


class ListPaymentsOutDataItemCustomer(CamelModel):
    id: str
    full_name: str
    email: str


class ListPaymentsOutPage(CamelModel):
    limit: int
    next_cursor: Any = None
    has_more: bool


class OrderPaymentsOut(CamelModel):
    data: list[OrderPaymentsOutDataItem]


class OrderPaymentsOutDataItem(CamelModel):
    id: str
    order_number: str
    provider: str
    provider_order_id: str
    provider_payment_id: str
    status: str
    method: str
    amount_paise: int
    currency: str
    attempt: int
    failure_code: str
    failure_message: str
    retry_until: str
    created_at: str
    paid_at: Any = None
    review_reason: Any = None


class RazorpayWebhookOut(CamelModel):
    status: str
    result: str | None = None


class ReconcileOut(CamelModel):
    id: str
    order_number: str
    provider: str
    provider_order_id: str
    provider_payment_id: str | None = None
    status: str
    method: str | None = None
    amount_paise: int
    currency: str
    attempt: int
    failure_code: str | None = None
    failure_message: str | None = None
    retry_until: str | None = None
    created_at: str
    paid_at: str | None = None
    review_reason: Any = None
    outcome: str
    order_payment_status: str


class VerifyOut(CamelModel):
    id: str
    order_number: str
    provider: str
    provider_order_id: str
    provider_payment_id: str
    status: str
    method: str
    amount_paise: int
    currency: str
    attempt: int
    failure_code: str
    failure_message: str
    retry_until: str | None = None
    created_at: str
    paid_at: str | None = None
    order_status: str
    order_payment_status: str
    outcome: str
