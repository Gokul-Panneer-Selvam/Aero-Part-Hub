"""Assistant chat (guests and customers), knowledge sync and chat-log export (FR-053, FR-054, FR-056, FR-057)."""
from __future__ import annotations
from dto.file_dto import FileLinkOut
from utils.file_delivery_util import deliver_file

import csv
import io
import json
import threading
from datetime import date

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from config import AppConfig
from clients.db_client import UnitOfWork, get_uow
from utils.pagination_util import clamp_limit, decode_cursor, page_info
from utils.ratelimit_util import rate_limit
from utils.security_util import AdminContext, CustomerContext, get_customer, get_optional_customer, require_permission
from schemas.support_schema import KnowledgeSyncJob
from modules.assistant.assistant_repo import AssistantRepo
from modules.assistant.assistant_knowledge_service import KnowledgeSyncService, job_view, process_job
from modules.assistant.assistant_service import AssistantService
from modules.audit.audit_service import AuditService
from modules.order.order_router import json_response
from utils.route_util import TypedRoute
from modules.assistant.assistant_dto import CreateJobOut, ExportChatLogsOut, GetJobOut, HandoffOut, ListJobsOut, PreviewOut, RetryJobOut, SendOut, StartOut, TranscriptOut
from modules.assistant.assistant_dto import HandoffIn, MessageIn, SyncIn
from modules.assistant.assistant_exceptions import InvalidFormat, JobNotFound
from utils.exceptions import InvalidRange, RangeTooLarge

router = APIRouter(route_class=TypedRoute)
CHAT_COOKIE = "zp_chat"


def _token(request: Request) -> str | None:
    return request.headers.get("x-chat-token") or request.cookies.get(CHAT_COOKIE)


# ───────────── chat ─────────────
@router.post("/assistant/conversations", tags=["Assistant"], status_code=201, summary="Start a conversation (guests get a token to keep)", dependencies=[Depends(rate_limit("chat_start", 20, 600))], response_model=StartOut)
def start(request: Request, uow: UnitOfWork = Depends(get_uow), me: CustomerContext | None = Depends(get_optional_customer)):
    service = AssistantService(uow)
    conv, token = service.create(me)
    body = {"id": conv.id, "status": conv.status, "messages": [m.model_dump(by_alias=True, exclude_unset=True, mode="json") for m in service.transcript(conv).messages]}
    mobile = request.headers.get("x-client", "").lower() == "mobile"
    if token and mobile:
        body["chatToken"] = token  # native clients keep it and send it back as X-Chat-Token
    resp = json_response(body, 201)
    if token and not mobile:
        cfg = AppConfig.get()
        resp.set_cookie(CHAT_COOKIE, token, httponly=True, secure=cfg.cookie_secure, samesite="lax", max_age=7 * 24 * 3600, path="/", domain=cfg.cookie_domain)
    return resp


@router.post("/assistant/conversations/{conversation_id}/messages", tags=["Assistant"], summary="Send a message; returns the assistant's reply, with product cards when it recommends",
             dependencies=[Depends(rate_limit("chat_message", 40, 60))], response_model=SendOut)
def send(conversation_id: str, dto: MessageIn, request: Request, uow: UnitOfWork = Depends(get_uow), me: CustomerContext | None = Depends(get_optional_customer)):
    service = AssistantService(uow)
    conv = service.find(conversation_id, me, _token(request), lock=True)
    return json_response(service.send(conv, dto.text))


@router.post("/assistant/conversations/{conversation_id}/messages/stream", tags=["Assistant"], summary="Send a message and stream the assistant's reply over Server-Sent Events (SSE)",
             dependencies=[Depends(rate_limit("chat_message", 40, 60))])
def send_stream(conversation_id: str, dto: MessageIn, request: Request, uow: UnitOfWork = Depends(get_uow), me: CustomerContext | None = Depends(get_optional_customer)):
    tok = _token(request)
    service = AssistantService(uow)
    conv = service.find(conversation_id, me, tok)
    prepared = service.prepare_stream(conv, dto.text)

    def event_stream():
        for event_name, payload in service.stream_events(conversation_id, me, tok, prepared):
            yield f"event: {event_name}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/assistant/conversations/{conversation_id}", tags=["Assistant"], summary="The transcript", response_model=TranscriptOut)
def transcript(conversation_id: str, request: Request, uow: UnitOfWork = Depends(get_uow), me: CustomerContext | None = Depends(get_optional_customer)):
    service = AssistantService(uow)
    return json_response(service.transcript(service.find(conversation_id, me, _token(request))))


@router.post("/assistant/conversations/{conversation_id}/handoff", tags=["Assistant"], status_code=201, summary="Ask for a person: raises a support ticket linked to this chat (sign-in required)", response_model=HandoffOut)
def handoff(conversation_id: str, dto: HandoffIn, request: Request, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    service = AssistantService(uow)
    conv = service.find(conversation_id, me, _token(request), lock=True)
    return json_response(service.handoff(conv, me, dto.summary), 201)


# ───────────── knowledge sync (Catalogue, not Support) ─────────────
def _audit(ctx: AdminContext, action: str, job: KnowledgeSyncJob, **after) -> None:
    AuditService(ctx.uow.session).record(ctx, module="assistant", action=action, entity_type="knowledge_sync", entity_id=job.id, after={"catalogueVersion": job.catalogue_version, **after})


def _start_in_background(ctx: AdminContext, job_id: str) -> None:
    """The job runs after the request has committed, so the caller gets 202 at once and polls the job."""
    ctx.uow.after_commit(lambda: threading.Thread(target=process_job, args=(job_id,), daemon=True, name=f"knowledge-sync-{job_id}").start())


@router.get("/admin/knowledge-sync/preview", tags=["Admin Knowledge"], summary="What a sync would add, update or remove", response_model=PreviewOut)
def preview(ctx: AdminContext = Depends(require_permission("knowledge_sync.manage"))):
    return json_response(KnowledgeSyncService(ctx.uow.session).preview())


@router.post("/admin/knowledge-sync/jobs", tags=["Admin Knowledge"], status_code=202, summary="Start a sync of the reviewed version (409 if the catalogue changed or a sync is running)", response_model=CreateJobOut)
def create_job(dto: SyncIn, ctx: AdminContext = Depends(require_permission("knowledge_sync.manage"))):
    job = KnowledgeSyncService(ctx.uow.session).create_job(dto.catalogue_version, ctx.staff.id)
    _audit(ctx, "knowledge_sync.requested", job, new=job.new_count, updated=job.updated_count, removed=job.removed_count)
    KnowledgeSyncService(ctx.uow.session).repo.flush()
    _start_in_background(ctx, job.id)
    return json_response(job_view(job, ctx.uow.session), 202)


@router.get("/admin/knowledge-sync/jobs", tags=["Admin Knowledge"], summary="Sync history", response_model=ListJobsOut)
def list_jobs(limit: int | None = None, cursor: str | None = None, ctx: AdminContext = Depends(require_permission("knowledge_sync.manage"))):
    lim, off = clamp_limit(limit), decode_cursor(cursor)
    rows = KnowledgeSyncService(ctx.uow.session).repo.jobs_page(lim, off)
    return json_response({"data": [job_view(j) for j in rows[:lim]], "page": page_info(lim, off, len(rows))})


@router.get("/admin/knowledge-sync/jobs/{job_id}", tags=["Admin Knowledge"], summary="Progress and per-product results", response_model=GetJobOut)
def get_job(job_id: str, ctx: AdminContext = Depends(require_permission("knowledge_sync.manage"))):
    job = KnowledgeSyncService(ctx.uow.session).repo.get_job(job_id)
    if job is None:
        raise JobNotFound()
    return json_response(job_view(job, ctx.uow.session, with_items=True))


@router.post("/admin/knowledge-sync/jobs/{job_id}/retry", tags=["Admin Knowledge"], status_code=202, summary="Re-index only what a failed sync did not finish", response_model=RetryJobOut)
def retry_job(job_id: str, ctx: AdminContext = Depends(require_permission("knowledge_sync.manage"))):
    job = KnowledgeSyncService(ctx.uow.session).retry(job_id, ctx.staff.id)
    _audit(ctx, "knowledge_sync.retried", job, retryOf=job_id)
    KnowledgeSyncService(ctx.uow.session).repo.flush()
    _start_in_background(ctx, job.id)
    return json_response(job_view(job, ctx.uow.session), 202)


# ───────────── chat-log export for audit (no browsing section exists) ─────────────
def _safe_cell(value) -> str:
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text  # stops spreadsheet formula injection


@router.get("/admin/chat-logs/export", tags=["Admin Knowledge"], summary="Audit export of chat logs for a date range (Owner/Admin). Customers appear by id, not name or email. format=csv answers with a signed file link", response_model=ExportChatLogsOut | FileLinkOut)
def export_chat_logs(start: date, end: date, format: str = "json", ctx: AdminContext = Depends(require_permission("chat_logs.export"))):
    if format not in ("json", "csv"):
        raise InvalidFormat()
    if end < start or (end - start).days >= AppConfig.get().chat_export_max_days:
        raise InvalidRange(f"Choose a range of at most {AppConfig.get().chat_export_max_days} days.")
    s = ctx.uow.session
    rows = AssistantRepo(s).chat_export_rows(start, end, 20001)
    if len(rows) > 20000:
        raise RangeTooLarge("Too many messages in that range. Choose a shorter range.")
    data = [{"conversationId": c.id, "ticketReference": ref, "customerId": c.customer_id, "seq": m.seq, "role": m.role, "kind": m.kind, "text": m.text, "createdAt": m.created_at.isoformat()} for m, c, ref in rows]
    AuditService(s).record(ctx, module="assistant", action="chat_logs.exported", entity_type="chat_logs", entity_id=None, after={"start": start.isoformat(), "end": end.isoformat(), "messages": len(data), "format": format})
    if format == "json":
        return json_response({"data": data, "count": len(data)})
    out = io.StringIO()
    writer = csv.writer(out)
    columns = ["conversationId", "ticketReference", "customerId", "seq", "role", "kind", "text", "createdAt"]
    writer.writerow(columns)
    for row in data:
        writer.writerow([_safe_cell(row[c]) for c in columns])
    return deliver_file(out.getvalue().encode("utf-8"), f"chat-logs-{start}-{end}.csv", "text/csv", folder="reports")

