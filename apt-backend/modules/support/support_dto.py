"""Support request and response models."""
from __future__ import annotations

from typing import Any

from pydantic import Field

from dto.base_dto import CamelModel, StrictModel
from typing import Literal


# ───────────── request models ─────────────
Category = Literal["order_help", "product_question", "payment", "shipping", "replacement", "account", "other"]


class OrderTicketIn(StrictModel):
    category: Category = "order_help"
    message: str = Field(min_length=5, max_length=2000)


class NoteIn(StrictModel):
    text: str = Field(min_length=1, max_length=2000)


class AssignIn(StrictModel):
    staff_id: str | None = Field(default=None, max_length=40)


class ResolveIn(StrictModel):
    resolution_note: str = Field(max_length=2000)


class ReopenIn(StrictModel):
    reason: str = Field(min_length=3, max_length=500)


# ───────────── generated response models ─────────────
class AddNoteOut(CamelModel):
    reference: str
    status: str
    category: str
    subject: str
    message: str
    source: str
    created_at: str
    version: int
    assigned_to: Any = None
    resolution: Any = None
    customer: AddNoteOutCustomer
    order: AddNoteOutOrder
    recent_orders: list[Any]
    transcript: list[Any]
    notes: list[AddNoteOutNotesItem]


class AddNoteOutCustomer(CamelModel):
    id: str
    full_name: str
    email: str
    phone: Any = None
    account_type: str


class AddNoteOutOrder(CamelModel):
    order_number: str
    kind: str
    status: str
    payment_status: str
    placed_at: str
    total_paise: int
    items: list[AddNoteOutOrderItemsItem]
    shipment: Any = None


class AddNoteOutOrderItemsItem(CamelModel):
    name: str
    quantity: int


class AddNoteOutNotesItem(CamelModel):
    id: str
    kind: str
    author: str
    body: str
    at: str


class AssignOut(CamelModel):
    reference: str
    status: str
    category: str
    subject: str
    message: str
    source: str
    created_at: str
    version: int
    assigned_to: AssignOutAssignedTo | None = None
    resolution: Any = None
    customer: AssignOutCustomer
    order: AssignOutOrder
    recent_orders: list[Any]
    transcript: list[Any]
    notes: list[AssignOutNotesItem]


class AssignOutAssignedTo(CamelModel):
    id: str
    name: str


class AssignOutCustomer(CamelModel):
    id: str
    full_name: str
    email: str
    phone: Any = None
    account_type: str


class AssignOutOrder(CamelModel):
    order_number: str
    kind: str
    status: str
    payment_status: str
    placed_at: str
    total_paise: int
    items: list[AssignOutOrderItemsItem]
    shipment: Any = None


class AssignOutOrderItemsItem(CamelModel):
    name: str
    quantity: int


class AssignOutNotesItem(CamelModel):
    id: str
    kind: str
    author: str
    body: str
    at: str


class GetTicketOut(CamelModel):
    reference: str
    status: str
    category: str
    subject: str
    message: str
    source: str
    created_at: str
    version: int
    assigned_to: Any = None
    resolution: Any = None
    customer: GetTicketOutCustomer
    order: GetTicketOutOrder | None = None
    recent_orders: list[Any]
    transcript: list[GetTicketOutTranscriptItem]
    notes: list[Any]


class GetTicketOutCustomer(CamelModel):
    id: str
    full_name: str
    email: str
    phone: Any = None
    account_type: str


class GetTicketOutOrder(CamelModel):
    order_number: str
    kind: str
    status: str
    payment_status: str
    placed_at: str
    total_paise: int
    items: list[GetTicketOutOrderItemsItem]
    shipment: GetTicketOutOrderShipment | None = None


class GetTicketOutOrderItemsItem(CamelModel):
    name: str
    quantity: int


class GetTicketOutOrderShipment(CamelModel):
    carrier: str
    awb: str
    status: str
    tracking_url: Any = None


class GetTicketOutTranscriptItem(CamelModel):
    seq: int
    role: str
    kind: str
    text: str
    at: str


class ListTicketsOut(CamelModel):
    data: list[ListTicketsOutDataItem]
    page: ListTicketsOutPage


class ListTicketsOutDataItem(CamelModel):
    reference: str
    status: str
    category: str
    subject: str
    source: str
    created_at: str
    resolved_at: Any = None
    assigned_to: ListTicketsOutDataItemAssignedTo | None = None
    has_transcript: bool
    customer: ListTicketsOutDataItemCustomer


class ListTicketsOutDataItemAssignedTo(CamelModel):
    id: str
    name: str


class ListTicketsOutDataItemCustomer(CamelModel):
    id: str
    full_name: str
    email: str


class ListTicketsOutPage(CamelModel):
    limit: int
    next_cursor: str | None = None
    has_more: bool


class MyTicketOut(CamelModel):
    reference: str
    status: str
    category: str
    subject: str
    message: str
    source: str
    order_number: str
    created_at: str
    resolved_at: str | None = None
    contact_phone: str


class MyTicketsOut(CamelModel):
    data: list[MyTicketsOutDataItem]
    page: MyTicketsOutPage


class MyTicketsOutDataItem(CamelModel):
    reference: str
    status: str
    category: str
    subject: str
    message: str
    source: str
    order_number: str
    created_at: str
    resolved_at: Any = None
    contact_phone: str


class MyTicketsOutPage(CamelModel):
    limit: int
    next_cursor: Any = None
    has_more: bool


class OrderTicketOut(CamelModel):
    reference: str
    status: str
    category: str
    subject: str
    message: str
    source: str
    order_number: str
    created_at: str
    resolved_at: Any = None
    contact_phone: str


class ReopenOut(CamelModel):
    reference: str
    status: str
    category: str
    subject: str
    message: str
    source: str
    created_at: str
    version: int
    assigned_to: Any = None
    resolution: Any = None
    customer: ReopenOutCustomer
    order: ReopenOutOrder
    recent_orders: list[Any]
    transcript: list[Any]
    notes: list[ReopenOutNotesItem]


class ReopenOutCustomer(CamelModel):
    id: str
    full_name: str
    email: str
    phone: Any = None
    account_type: str


class ReopenOutOrder(CamelModel):
    order_number: str
    kind: str
    status: str
    payment_status: str
    placed_at: str
    total_paise: int
    items: list[ReopenOutOrderItemsItem]
    shipment: Any = None


class ReopenOutOrderItemsItem(CamelModel):
    name: str
    quantity: int


class ReopenOutNotesItem(CamelModel):
    id: str
    kind: str
    author: str
    body: str
    at: str


class ResolveOut(CamelModel):
    reference: str
    status: str
    category: str
    subject: str
    message: str
    source: str
    created_at: str
    version: int
    assigned_to: Any = None
    resolution: ResolveOutResolution
    customer: ResolveOutCustomer
    order: ResolveOutOrder
    recent_orders: list[Any]
    transcript: list[Any]
    notes: list[ResolveOutNotesItem]


class ResolveOutResolution(CamelModel):
    note: str
    resolved_by: ResolveOutResolutionResolvedBy
    resolved_at: str


class ResolveOutResolutionResolvedBy(CamelModel):
    id: str
    name: str


class ResolveOutCustomer(CamelModel):
    id: str
    full_name: str
    email: str
    phone: Any = None
    account_type: str


class ResolveOutOrder(CamelModel):
    order_number: str
    kind: str
    status: str
    payment_status: str
    placed_at: str
    total_paise: int
    items: list[ResolveOutOrderItemsItem]
    shipment: Any = None


class ResolveOutOrderItemsItem(CamelModel):
    name: str
    quantity: int


class ResolveOutNotesItem(CamelModel):
    id: str
    kind: str
    author: str
    body: str
    at: str
