"""Compliance & Legal: policy pages, DGCA settings, and customer privacy rights (FR-056, FR-077..FR-080)."""
from __future__ import annotations
from dto.file_dto import FileLinkOut
from utils.file_delivery_util import deliver_file

from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, Depends
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from clients.db_client import UnitOfWork, get_uow
from utils.ratelimit_util import rate_limit
from utils.security_util import AdminContext, CustomerContext, get_customer, require_permission
from modules.compliance.compliance_dgca_service import AdminComplianceService
from modules.compliance.compliance_service import AdminPolicyService, PublicPolicyService
from modules.compliance.compliance_privacy_service import AdminPrivacyService, CustomerPrivacyService, export_data
from utils.route_util import TypedRoute
from modules.compliance.compliance_dto import AdminBlockersOut, AdminDgcaGapsOut, AdminDgcaOut, AdminDgcaSaveOut, AdminDraftOut, AdminFulfilOut, AdminPoliciesOut, AdminPrivacyOut, AdminPublishOut, AdminRejectOut, AdminStarterOut, AdminVersionOut, AdminVersionsOut, DataExportOut, MyRequestsOut, PoliciesOut, PolicyOut, RequestErasureOut
from modules.compliance.compliance_dto import DgcaIn, DraftIn, ErasureIn, PublishIn, RejectIn

router = APIRouter(route_class=TypedRoute)


def _json(data: Any, status: int = 200) -> JSONResponse:
    resp = JSONResponse(jsonable_encoder(data, by_alias=True), status_code=status)
    resp.headers["Cache-Control"] = "no-store"
    return resp


# ───────────── public pages ─────────────
@router.get("/policies", tags=["Policies"], summary="Published policy pages with their links and last-updated dates (footer, product page, checkout)", response_model=PoliciesOut)
def policies(uow: UnitOfWork = Depends(get_uow)):
    return _json({"data": PublicPolicyService(uow.session).listing()})


@router.get("/policies/{slug}", tags=["Policies"], summary="One policy page: text, last-updated date, and the live facts it must agree with (privacy, returns, shipping)", response_model=PolicyOut)
def policy(slug: str, uow: UnitOfWork = Depends(get_uow)):
    return _json(PublicPolicyService(uow.session).get(slug))


# ───────────── customer rights ─────────────
@router.get("/me/data-export", tags=["Privacy"], summary="Download everything we hold about me (JSON)", dependencies=[Depends(rate_limit("data_export", 5, 3600))], response_model=DataExportOut | FileLinkOut)
def data_export(uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    import json

    body = json.dumps(jsonable_encoder(export_data(uow.session, me.id), by_alias=True), indent=2).encode("utf-8")
    return deliver_file(body, "aeroparthub-my-data.json", "application/json", folder="privacy")


@router.post("/me/privacy-requests", tags=["Privacy"], status_code=201, summary="Ask for my account data to be erased (completed within 30 days)", dependencies=[Depends(rate_limit("privacy_request", 5, 3600))], response_model=RequestErasureOut)
def request_erasure(dto: ErasureIn, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    return _json(CustomerPrivacyService(uow.session, uow).request_erasure(me.id, dto.reason), 201)


@router.get("/me/privacy-requests", tags=["Privacy"], response_model=MyRequestsOut)
def my_requests(uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    return _json({"data": CustomerPrivacyService(uow.session).mine(me.id)})


# ───────────── admin ─────────────
@router.get("/admin/policies", tags=["Admin Compliance"], summary="Each page with its published version and draft; flags pages not yet legally reviewed", response_model=AdminPoliciesOut)
def admin_policies(ctx: AdminContext = Depends(require_permission("policies.write"))):
    return _json({"data": AdminPolicyService(ctx).overview()})


@router.get("/admin/policies/{slug}/starter", tags=["Admin Compliance"], summary="Plain starter wording to begin from (not legal advice)", response_model=AdminStarterOut)
def admin_starter(slug: str, ctx: AdminContext = Depends(require_permission("policies.write"))):
    return _json(AdminPolicyService(ctx).starter_text(slug))


@router.get("/admin/policies/{slug}/versions", tags=["Admin Compliance"], response_model=AdminVersionsOut)
def admin_versions(slug: str, ctx: AdminContext = Depends(require_permission("policies.write"))):
    return _json({"data": AdminPolicyService(ctx).versions(slug)})


@router.get("/admin/policies/{slug}/versions/{number}", tags=["Admin Compliance"], response_model=AdminVersionOut)
def admin_version(slug: str, number: int, ctx: AdminContext = Depends(require_permission("policies.write"))):
    return _json(AdminPolicyService(ctx).version(slug, number))


@router.put("/admin/policies/{slug}/draft", tags=["Admin Compliance"], summary="Create or replace the draft (the published page does not change)", response_model=AdminDraftOut)
def admin_draft(slug: str, dto: DraftIn, ctx: AdminContext = Depends(require_permission("policies.write"))):
    return _json(AdminPolicyService(ctx).save_draft(slug, dto.title.strip(), dto.body, dto.effective_on, dto.change_note))


@router.delete("/admin/policies/{slug}/draft", tags=["Admin Compliance"], status_code=204)
def admin_discard(slug: str, ctx: AdminContext = Depends(require_permission("policies.write"))):
    AdminPolicyService(ctx).discard_draft(slug)


@router.post("/admin/policies/{slug}/publish", tags=["Admin Compliance"], summary="Publish the draft after legal review (name and date of the reviewer are recorded; the old version is archived)", response_model=AdminPublishOut)
def admin_publish(slug: str, dto: PublishIn, ctx: AdminContext = Depends(require_permission("policies.write"))):
    return _json(AdminPolicyService(ctx).publish(slug, dto.legal_reviewed_by, dto.legal_reviewed_on))


@router.get("/admin/compliance/dgca", tags=["Admin Compliance"], summary="Which categories carry a DGCA notice, and the default text", response_model=AdminDgcaOut)
def admin_dgca(ctx: AdminContext = Depends(require_permission("policies.write"))):
    return _json(AdminComplianceService(ctx).get())


@router.put("/admin/compliance/dgca", tags=["Admin Compliance"], response_model=AdminDgcaSaveOut)
def admin_dgca_save(dto: DgcaIn, ctx: AdminContext = Depends(require_permission("policies.write"))):
    return _json(AdminComplianceService(ctx).save(dto.dgca_category_slugs, dto.dgca_default_note))


@router.get("/admin/compliance/dgca/gaps", tags=["Admin Compliance"], summary="Drone products without their own DGCA note (they show the default notice)", response_model=AdminDgcaGapsOut)
def admin_dgca_gaps(ctx: AdminContext = Depends(require_permission("policies.write"))):
    return _json({"data": AdminComplianceService(ctx).gaps()})


@router.get("/admin/privacy-requests", tags=["Admin Compliance"], response_model=AdminPrivacyOut)
def admin_privacy(status: Literal["requested", "completed", "rejected"] | None = None, ctx: AdminContext = Depends(require_permission("privacy.manage"))):
    return _json({"data": AdminPrivacyService(ctx).list(status)})


@router.get("/admin/privacy-requests/{request_id}/blockers", tags=["Admin Compliance"], summary="Open orders, replacements and tickets that must finish before erasure", response_model=AdminBlockersOut)
def admin_blockers(request_id: str, ctx: AdminContext = Depends(require_permission("privacy.manage"))):
    svc = AdminPrivacyService(ctx)
    r = svc._open(request_id)
    return _json({"data": svc.blockers(r.customer_id) if r.customer_id else []})


@router.post("/admin/privacy-requests/{request_id}/fulfil", tags=["Admin Compliance"], summary="Erase the customer's personal data (orders and invoices are kept as the law requires)", response_model=AdminFulfilOut)
def admin_fulfil(request_id: str, ctx: AdminContext = Depends(require_permission("privacy.manage"))):
    return _json(AdminPrivacyService(ctx).fulfil(request_id))


@router.post("/admin/privacy-requests/{request_id}/reject", tags=["Admin Compliance"], response_model=AdminRejectOut)
def admin_reject(request_id: str, dto: RejectIn, ctx: AdminContext = Depends(require_permission("privacy.manage"))):
    return _json(AdminPrivacyService(ctx).reject(request_id, dto.note))
