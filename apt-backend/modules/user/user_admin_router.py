"""Customer management (FR-062): searchable directory with spend, a profile with lifetime value and order history, and an audited export.
Customers are read-only for staff. Opening one customer's profile is itself audited, because it shows personal data."""
from __future__ import annotations
from utils.file_delivery_util import deliver_file

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query

from utils.pagination_util import clamp_limit, decode_cursor, page_info
from utils.security_util import AdminContext, require_permission
from modules.analytics.analytics_export_service import to_csv
from modules.audit.audit_service import AuditService
from modules.order.order_router import json_response
from modules.order.order_view_service import OrderViews
from utils.route_util import TypedRoute
from modules.user.user_admin_service import CustomerAdminService, directory_view
from modules.user.user_dto import CustomerOrdersOut, GetCustomerAdminOut, ListCustomersOut
from utils.exceptions import RangeTooLarge

router = APIRouter(route_class=TypedRoute, prefix="/admin")
EXPORT_LIMIT = 20000


def _query(ctx: AdminContext, *, q: str | None, type_: str | None, joined_from: date | None, joined_to: date | None, min_spend: int | None, sort: str, limit: int, offset: int):
    return CustomerAdminService(ctx.uow.session).directory(q=q, type_=type_, joined_from=joined_from, joined_to=joined_to, min_spend=min_spend, sort=sort, limit=limit, offset=offset)


@router.get("/customers", tags=["Admin Customers"], summary="Customer directory with order count and lifetime spend; search, filter and sort", response_model=ListCustomersOut)
def list_customers(
    q: str | None = None, type: Literal["b2c", "b2b"] | None = None, joined_from: date | None = Query(default=None, alias="joinedFrom"), joined_to: date | None = Query(default=None, alias="joinedTo"),
    min_spend_paise: int | None = Query(default=None, alias="minSpendPaise", ge=0), sort: Literal["recent", "spend", "orders"] = "recent", limit: int | None = None, cursor: str | None = None,
    ctx: AdminContext = Depends(require_permission("customers.read")),
):
    lim, off = clamp_limit(limit), decode_cursor(cursor)
    rows = _query(ctx, q=q, type_=type, joined_from=joined_from, joined_to=joined_to, min_spend=min_spend_paise, sort=sort, limit=lim + 1, offset=off)
    return json_response({"data": [directory_view(r) for r in rows[:lim]], "page": page_info(lim, off, len(rows))})


@router.get("/customers/export", tags=["Admin Customers"], summary="CSV of the directory with the same filters (personal data: audited)")
def export_customers(
    q: str | None = None, type: Literal["b2c", "b2b"] | None = None, joined_from: date | None = Query(default=None, alias="joinedFrom"), joined_to: date | None = Query(default=None, alias="joinedTo"),
    min_spend_paise: int | None = Query(default=None, alias="minSpendPaise", ge=0), sort: Literal["recent", "spend", "orders"] = "recent", ctx: AdminContext = Depends(require_permission("customers.read")),
):
    rows = _query(ctx, q=q, type_=type, joined_from=joined_from, joined_to=joined_to, min_spend=min_spend_paise, sort=sort, limit=EXPORT_LIMIT + 1, offset=0)
    if len(rows) > EXPORT_LIMIT:
        raise RangeTooLarge("Too many customers. Narrow the filters.")
    data = [directory_view(r) for r in rows]
    AuditService(ctx.uow.session).record(ctx, module="customers", action="customers.exported", entity_type="customers", entity_id=None, after={"rows": len(data), "q": q, "type": type, "minSpendPaise": min_spend_paise})
    columns = [("id", "Customer ID"), ("fullName", "Name"), ("email", "Email"), ("phone", "Phone"), ("accountType", "Type"), ("gstin", "GSTIN"), ("joinedAt", "Joined"), ("orderCount", "Orders"),
               ("lifetimeSpendPaise", "Lifetime spend (paise)"), ("lastOrderAt", "Last order"), ("lastActiveAt", "Last active")]
    return deliver_file(to_csv(columns, data).encode("utf-8"), "customers.csv", "text/csv", folder="exports")


def _customer(ctx: AdminContext, customer_id: str):
    return CustomerAdminService(ctx.uow.session).customer(customer_id)


@router.get("/customers/{customer_id}", tags=["Admin Customers"], summary="Profile: contact, lifetime value, order count, last active (audited)", response_model=GetCustomerAdminOut)
def get_customer_admin(customer_id: str, ctx: AdminContext = Depends(require_permission("customers.read"))):
    row = _customer(ctx, customer_id)
    AuditService(ctx.uow.session).record(ctx, module="customers", action="customer.viewed", entity_type="customer", entity_id=customer_id, entity_ref=row.email)
    return json_response(directory_view(row))


@router.get("/customers/{customer_id}/orders", tags=["Admin Customers"], summary="All of one customer's orders, newest first", response_model=CustomerOrdersOut)
def customer_orders(customer_id: str, limit: int | None = None, cursor: str | None = None, ctx: AdminContext = Depends(require_permission("customers.read"))):
    _customer(ctx, customer_id)
    lim, off = clamp_limit(limit), decode_cursor(cursor)
    rows = CustomerAdminService(ctx.uow.session).orders(customer_id, lim, off)
    return json_response({"data": OrderViews(ctx.uow.session).summaries(rows[:lim]), "page": page_info(lim, off, len(rows))})

