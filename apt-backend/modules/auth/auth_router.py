"""/auth/* — customer and staff authentication."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from config import API_PREFIX, AppConfig
from clients.db_client import UnitOfWork, get_uow
from utils.ratelimit_util import rate_limit
from utils.security_util import REFRESH_COOKIE, bearer_token, CustomerContext, StaffContext, get_customer, get_optional_customer, get_staff
from schemas.auth_schema import AuthSession
from modules.auth.auth_repo import AuthRepo
from modules.auth.auth_otp_service import challenge_view
from modules.auth.auth_service import AuthResult, CustomerAuthService, RequestMeta, StaffAuthService, customer_view, staff_view
from modules.auth.auth_session_service import SessionService, policy
from modules.auth.auth_exceptions import RefreshTokenInvalid
from utils.route_util import TypedRoute
from modules.auth.auth_dto import OtpVerifyOut, CurrentSessionOut, GoogleOut, ListSessionsOut, LoginOtpOut, LoginOut, OtpResendOut, RegisterCompleteOut, RegisterOut, StaffLoginOut, StaffSetupOut
from modules.auth.auth_dto import RefreshOut, ChangePasswordIn, EmailIn, GoogleIn, LoginIn, LoginOtpIn, OtpResendIn, OtpVerifyIn, RefreshIn, RegisterCompleteIn, ResetIn, StaffSetupIn
from modules.auth.auth_exceptions import SessionNotFound
from utils.exceptions import Unauthorized, ValidationFailed

router = APIRouter(route_class=TypedRoute, prefix="/auth")
limit = rate_limit("auth", 30, 60)


# ───────────── helpers ─────────────
def meta_from(request: Request) -> RequestMeta:
    return RequestMeta(
        client="mobile" if request.headers.get("x-client", "").lower() == "mobile" else "web",
        ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


def _json(data: Any, status: int = 200) -> JSONResponse:
    resp = JSONResponse(jsonable_encoder(data, by_alias=True), status_code=status)
    resp.headers["Cache-Control"] = "no-store"
    return resp


def session_response(result: AuthResult, meta: RequestMeta, status: int = 200, extra: dict | None = None) -> JSONResponse:
    s = result.session
    body: dict[str, Any] = {
        "realm": result.realm, "expiresAt": s.expires_at, "user": result.user,
        "token": s.access_token, "accessToken": s.access_token, "refreshToken": s.token, "tokenType": "Bearer", "expiresIn": s.expires_in, **(extra or {}),
    }
    resp = _json(body, status)
    _set_refresh_cookie(resp, meta, s.token, s.max_age_seconds)
    return resp


def _set_refresh_cookie(resp: Response, meta: RequestMeta, refresh_token: str, max_age: int | None) -> None:
    """Web only: the refresh token also travels in an HttpOnly cookie that is sent to the refresh endpoint and nowhere else."""
    if meta.client == "mobile":
        return
    cfg = AppConfig.get()
    resp.set_cookie(REFRESH_COOKIE, refresh_token, httponly=True, secure=cfg.cookie_secure, samesite="strict", max_age=max_age, path=f"{API_PREFIX}/auth", domain=cfg.cookie_domain)


def _clear_cookies(resp: Response) -> None:
    resp.delete_cookie(REFRESH_COOKIE, path=f"{API_PREFIX}/auth", domain=AppConfig.get().cookie_domain)


def _any_session(request: Request, uow: UnitOfWork) -> AuthSession | None:
    token = bearer_token(request)
    return SessionService(uow.session).resolve(token) if token else None


# ───────────── customer: registration ─────────────
@router.post("/register", tags=["Auth"], status_code=201, summary="Start sign-up: email only; sends a 6-digit OTP", dependencies=[Depends(limit)], response_model=RegisterOut)
def register(dto: EmailIn, uow: UnitOfWork = Depends(get_uow)):
    ch = CustomerAuthService(uow).start_registration(dto.email)
    return _json({"challenge": challenge_view(ch)}, 201)


@router.post("/otp/verify", tags=["Auth"], summary="Verify an OTP; result depends on its purpose", dependencies=[Depends(limit)], response_model=OtpVerifyOut)
def otp_verify(dto: OtpVerifyIn, request: Request, uow: UnitOfWork = Depends(get_uow), me: CustomerContext | None = Depends(get_optional_customer)):
    svc = CustomerAuthService(uow)
    meta = meta_from(request)
    ch = svc.otp.verify(dto.challenge_id, dto.code, purposes={"register", "login", "google_link", "email_change"})
    if ch.purpose == "register":
        return _json(svc.registration_token(ch))
    if ch.purpose == "login":
        return session_response(svc.login_with_otp(ch, meta), meta)
    if ch.purpose == "google_link":
        return session_response(svc.confirm_google_link(ch, meta), meta)
    if me is None or me.id != ch.subject_id:  # email_change must be confirmed from the signed-in account
        raise Unauthorized("Sign in to confirm this change.")
    return _json({"user": customer_view(svc.apply_email_change(ch))})


@router.post("/otp/resend", tags=["Auth"], summary="Resend an OTP (available 30 s after the previous one)", dependencies=[Depends(limit)], response_model=OtpResendOut)
def otp_resend(dto: OtpResendIn, uow: UnitOfWork = Depends(get_uow)):
    ch = CustomerAuthService(uow).otp.resend(dto.challenge_id, purposes={"register", "login", "google_link", "email_change"})
    return _json({"challenge": challenge_view(ch)})


@router.post("/register/complete", tags=["Auth"], status_code=201, summary="Finish sign-up with name + password; signs the user in", dependencies=[Depends(limit)], response_model=RegisterCompleteOut)
def register_complete(dto: RegisterCompleteIn, request: Request, uow: UnitOfWork = Depends(get_uow)):
    meta = meta_from(request)
    return session_response(CustomerAuthService(uow).complete_registration(dto.registration_token, dto.full_name, dto.password, meta, dto.remember), meta, 201)


# ───────────── customer: login / password ─────────────
@router.post("/login", tags=["Auth"], summary="Email + password", dependencies=[Depends(limit)], response_model=LoginOut)
def login(dto: LoginIn, request: Request, uow: UnitOfWork = Depends(get_uow)):
    meta = meta_from(request)
    return session_response(CustomerAuthService(uow).login_password(dto.email, dto.password, meta, dto.remember), meta)


@router.post("/login/otp", tags=["Auth"], status_code=202, summary="Passwordless: email me a one-time code", dependencies=[Depends(limit)], response_model=LoginOtpOut)
def login_otp(dto: LoginOtpIn, uow: UnitOfWork = Depends(get_uow)):
    ch = CustomerAuthService(uow).request_login_otp(dto.email, dto.remember)
    return _json({"challenge": challenge_view(ch)}, 202)


@router.post("/google", tags=["Auth"], summary="Continue with Google (ID token)", dependencies=[Depends(limit)], response_model=GoogleOut)
def google(dto: GoogleIn, request: Request, uow: UnitOfWork = Depends(get_uow)):
    meta = meta_from(request)
    result, challenge = CustomerAuthService(uow).social_login(dto.credential, meta, dto.remember)
    if result is not None:
        return session_response(result, meta)
    return _json({"requiresLinkConfirmation": True, "challenge": challenge_view(challenge)}, 202)


@router.post("/password/forgot", tags=["Auth"], status_code=202, summary="Email a reset link (always 202)", dependencies=[Depends(limit)])
def forgot(dto: EmailIn, uow: UnitOfWork = Depends(get_uow)):
    CustomerAuthService(uow).forgot_password(dto.email)
    return Response(status_code=202)


@router.post("/password/reset", tags=["Auth"], status_code=204, summary="Set a new password with the emailed token", dependencies=[Depends(limit)])
def reset(dto: ResetIn, uow: UnitOfWork = Depends(get_uow)):
    CustomerAuthService(uow).reset_password(dto.token, dto.new_password)
    return Response(status_code=204)


@router.post("/password/change", tags=["Auth"], status_code=204, summary="Change password (other sessions are signed out)")
def change_password(dto: ChangePasswordIn, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    CustomerAuthService(uow).change_password(me.id, dto.current_password, dto.new_password, me.session_id)
    return Response(status_code=204)


# ───────────── sessions (both realms) ─────────────
@router.get("/session", tags=["Auth"], summary="Current session and user", response_model=CurrentSessionOut)
def current_session(request: Request, uow: UnitOfWork = Depends(get_uow)):
    row = _any_session(request, uow)
    if row is None:
        raise Unauthorized()
    s = uow.session
    if row.realm == "staff":
        st = AuthRepo(s).get_staff(row.subject_id)
        if st is None or st.state != "active":
            raise Unauthorized()
        user = staff_view(s, st)
    else:
        c = AuthRepo(s).get_customer(row.subject_id)
        if c is None or c.status != "active":
            raise Unauthorized()
        user = customer_view(c)
    return _json({"realm": row.realm, "expiresAt": row.expires_at, "user": user})


@router.post("/refresh", tags=["Auth"], summary="Exchange the refresh token for a new access + refresh token (the old refresh token stops working)", dependencies=[Depends(limit)], response_model=RefreshOut)
def refresh(request: Request, dto: RefreshIn | None = None, uow: UnitOfWork = Depends(get_uow)):
    raw = (dto.refresh_token if dto else None) or request.cookies.get(REFRESH_COOKIE)
    if not raw:
        raise RefreshTokenInvalid()
    meta = meta_from(request)
    row, new_refresh, access, ttl = SessionService(uow.session).refresh(raw)
    idle, _ = policy(row.realm, row.client, row.remember)
    body = {"realm": row.realm, "expiresAt": row.expires_at, "token": access, "accessToken": access, "refreshToken": new_refresh, "tokenType": "Bearer", "expiresIn": ttl}
    resp = _json(body)
    _set_refresh_cookie(resp, meta, new_refresh, int(idle.total_seconds()) if (row.remember or row.client == "mobile") and row.realm == "customer" else None)
    return resp


@router.post("/logout", tags=["Auth"], status_code=204, summary="Invalidate this session server-side")
def logout(request: Request, uow: UnitOfWork = Depends(get_uow)):
    row = _any_session(request, uow)
    if row:
        SessionService(uow.session).revoke(row.id)
    resp = Response(status_code=204)
    _clear_cookies(resp)
    return resp


@router.post("/logout-all", tags=["Auth"], status_code=204, summary="Sign out of every device")
def logout_all(request: Request, uow: UnitOfWork = Depends(get_uow)):
    row = _any_session(request, uow)
    if row is None:
        raise Unauthorized()
    SessionService(uow.session).revoke_all(row.realm, row.subject_id)
    resp = Response(status_code=204)
    _clear_cookies(resp)
    return resp


@router.get("/sessions", tags=["Auth"], summary="Active sessions of the signed-in user (FR-025)", response_model=ListSessionsOut)
def list_sessions(request: Request, uow: UnitOfWork = Depends(get_uow)):
    row = _any_session(request, uow)
    if row is None:
        raise Unauthorized()
    rows = SessionService(uow.session).list_active(row.realm, row.subject_id)
    return _json({"data": [
        {"id": r.id, "current": r.id == row.id, "client": r.client, "ip": r.ip, "userAgent": r.user_agent, "createdAt": r.created_at, "lastSeenAt": r.last_seen_at, "expiresAt": r.expires_at, "remember": r.remember}
        for r in rows
    ]})


@router.delete("/sessions/{session_id}", tags=["Auth"], status_code=204, summary="Sign out one device")
def revoke_session(session_id: str, request: Request, uow: UnitOfWork = Depends(get_uow)):
    row = _any_session(request, uow)
    if row is None:
        raise Unauthorized()
    if not SessionService(uow.session).revoke(session_id, subject_id=row.subject_id):
        raise SessionNotFound()
    return Response(status_code=204)


# ───────────── staff ─────────────
@router.post("/staff/login", tags=["Auth"], summary="Staff: company email + password (roles come from the database)", dependencies=[Depends(limit)], response_model=StaffLoginOut)
def staff_login(dto: LoginIn, request: Request, uow: UnitOfWork = Depends(get_uow)):
    meta = meta_from(request)
    return session_response(StaffAuthService(uow).login(dto.email, dto.password, meta), meta)


@router.post("/staff/setup", tags=["Auth"], summary="Accept an invitation: set the password (link valid 72 h)", dependencies=[Depends(limit)], response_model=StaffSetupOut)
def staff_setup(dto: StaffSetupIn, request: Request, uow: UnitOfWork = Depends(get_uow)):
    meta = meta_from(request)
    return session_response(StaffAuthService(uow).setup_password(dto.token, dto.password, meta), meta)


@router.post("/staff/forgot", tags=["Auth"], status_code=202, dependencies=[Depends(limit)])
def staff_forgot(dto: EmailIn, uow: UnitOfWork = Depends(get_uow)):
    StaffAuthService(uow).forgot_password(dto.email)
    return Response(status_code=202)


@router.post("/staff/reset", tags=["Auth"], status_code=204, dependencies=[Depends(limit)])
def staff_reset(dto: ResetIn, uow: UnitOfWork = Depends(get_uow)):
    StaffAuthService(uow).reset_password(dto.token, dto.new_password)
    return Response(status_code=204)


@router.post("/staff/password/change", tags=["Auth"], status_code=204)
def staff_change_password(dto: ChangePasswordIn, uow: UnitOfWork = Depends(get_uow), staff: StaffContext = Depends(get_staff)):
    if not dto.current_password:
        raise ValidationFailed("Current password is required.", details=[{"field": "currentPassword", "code": "REQUIRED", "message": "Required."}])
    StaffAuthService(uow).change_password(staff.id, dto.current_password, dto.new_password, staff.session_id)
    return Response(status_code=204)
