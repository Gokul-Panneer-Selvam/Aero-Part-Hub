"""AeroPartHub API entry point: `uvicorn main:app --reload`."""
from __future__ import annotations

import json
import logging
import re
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from config import API_PREFIX, AppConfig
from clients.db_client import Database
from clients.cache_client import get_cache
from utils.exceptions import ForbiddenOrigin
from modules.mobile.mobile_exceptions import AppUpdateRequired, MaintenanceMode
from utils.exception_handlers import error_response, install_exception_handlers
from utils.openapi_util import envelope_openapi
from dto.system_dto import HealthOut, ReadyOut
from utils.logger_util import request_id_var, setup_logging
from utils.response_util import wrap
from modules.catalogue import catalogue_admin_router as admin_router
from modules.marketing import marketing_deal_router
from modules.shipping import shipping_admin_router
from modules.storefront import storefront_admin_router
from modules.user import user_router as accounts_router
from modules.auth import auth_router
from modules.marketing import marketing_admin_router as commerce_admin_router
from modules.analytics import analytics_router
from modules.assistant import assistant_router
from modules.catalogue import catalogue_import_router
from modules.catalogue import catalogue_review_router
from modules.catalogue import catalogue_router
from modules.file import file_router
from modules.b2b import b2b_router
from modules.checkout import checkout_router
from modules.mobile import mobile_router
from modules.compliance import compliance_router
from modules.inventory import inventory_router
from modules.order import order_admin_router as orders_admin_router
from modules.order import order_router as orders_router
from modules.payment import payment_router as payments_router
from modules.shipping import shipping_router
from modules.support import support_router
from modules.quote import quote_router as quotes_router
from modules.notification import notification_router as notifications_router
from clients.email_client import EmailChannelFactory
from clients.push_client import PushChannelFactory, WhatsAppChannelFactory
from clients.payment_client import PaymentGatewayFactory
from modules.user import user_admin_router as customers_router
from modules.staff import staff_router

ORIGIN_EXEMPT = (f"{API_PREFIX}/health", f"{API_PREFIX}/ready", f"{API_PREFIX}/webhooks/", f"{API_PREFIX}/files/", f"{API_PREFIX}/notifications/unsubscribe/one-click")
REQUEST_ID_OK = re.compile(r"[A-Za-z0-9._-]{8,64}")
access_log = logging.getLogger("aeroparthub.access")


async def _enveloped(response, status: int, rid: str):
    """Wrap one JSON response in the common envelope. The HTTP status and headers are kept as they were."""
    raw = b"".join([chunk async for chunk in response.body_iterator])
    if not raw:
        return Response(content=raw, status_code=status, headers={k: v for k, v in response.headers.items() if k.lower() != "content-length"}, media_type="application/json")
    headers = {k: v for k, v in response.headers.items() if k.lower() not in ("content-length", "content-type")}
    body = json.loads(raw)
    return JSONResponse(wrap(body, status, rid), status_code=status, headers=headers)
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    Database.get_instance()  # build the pool once at startup
    yield
    Database.get_instance().close()


def _check_production_config(settings) -> None:
    """Fail fast on unsafe production configuration."""
    if not settings.is_production:
        return
    problems = []
    if settings.otp_pepper.startswith("dev-"):
        problems.append("OTP_PEPPER must be set to a long random secret")
    if not settings.cookie_secure:
        problems.append("COOKIE_SECURE must be true (HTTPS only)")
    if settings.jwt_secret.startswith("dev-"):
        problems.append("JWT_SECRET must be set to a long random secret")
    if not settings.redis_url:
        problems.append("REDIS_URL must be set (shared cache and rate limiter)")
    if settings.storage_backend != "r2":
        problems.append("STORAGE_BACKEND must be 'r2'")
    elif not (settings.r2_account_id and settings.r2_access_key_id and settings.r2_secret_access_key and settings.r2_public_bucket and settings.r2_private_bucket and settings.cdn_base_url):
        problems.append("R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_PUBLIC_BUCKET, R2_PRIVATE_BUCKET and CDN_BASE_URL must be set")
    if settings.signing_secret.startswith("dev-"):
        problems.append("SIGNING_SECRET must be set to a long random secret")
    if not settings.seller_gstin or not settings.seller_address:
        problems.append("SELLER_GSTIN and SELLER_ADDRESS must be set (they are printed on GST invoices)")
    if settings.payment_provider != "razorpay":
        problems.append("PAYMENT_PROVIDER must be 'razorpay'")
    elif not (settings.razorpay_key_id and settings.razorpay_key_secret and settings.razorpay_webhook_secret):
        problems.append("RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET and RAZORPAY_WEBHOOK_SECRET must be set")
    if settings.social_provider == "mock":
        problems.append("SOCIAL_PROVIDER must not be 'mock'")
    if problems:
        raise RuntimeError("Unsafe production configuration: " + "; ".join(problems))


def create_app() -> FastAPI:
    settings = AppConfig.get()
    _check_production_config(settings)
    PaymentGatewayFactory.create()  # an unknown or unsafe payment provider fails at start-up
    PushChannelFactory.create()
    WhatsAppChannelFactory.create()
    EmailChannelFactory.create()  # unknown / disallowed email provider -> fail at start-up, not on first signup
    app = FastAPI(
        title="AeroPartHub API", version="1.0.0", lifespan=lifespan,
        docs_url=None if settings.is_production else f"{API_PREFIX}/docs",
        redoc_url=None, openapi_url=f"{API_PREFIX}/openapi.json",
    )
    app.openapi = lambda: envelope_openapi(app)  # type: ignore[method-assign]
    app.add_middleware(
        CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "If-Match", "Idempotency-Key", "X-Request-Id", "X-Client", "X-App-Platform", "X-App-Version"],
        expose_headers=["ETag", "X-Request-Id", "Retry-After"],
    )

    @app.middleware("http")
    async def app_gate(request: Request, call_next):
        """Apps identify themselves with X-App-Platform / X-App-Version. A too-old app (when the owner has switched enforcement on) or a shop in maintenance gets a clear answer instead of a broken screen."""
        platform = request.headers.get("x-app-platform", "").lower()
        path = request.url.path
        if platform in ("ios", "android") and path.startswith(API_PREFIX) and path not in (f"{API_PREFIX}/app/config", f"{API_PREFIX}/health", f"{API_PREFIX}/ready") and not path.startswith(f"{API_PREFIX}/admin"):
            from starlette.concurrency import run_in_threadpool

            from modules.mobile import mobile_service as appconfig

            cfg = await run_in_threadpool(appconfig.cached)
            st = appconfig.status_for(cfg, platform, request.headers.get("x-app-version"))
            if cfg["maintenance"]["enabled"]:
                raise MaintenanceMode(cfg["maintenance"]["message"], headers={"Retry-After": "300"})
            if cfg["enforceMinVersion"] and st["updateRequired"]:
                raise AppUpdateRequired(minVersion=st["minVersion"], storeUrl=st["storeUrl"])
        return await call_next(request)

    @app.middleware("http")
    async def origin_gate(request: Request, call_next):
        """Only our front ends may call the API from a browser: a request that names an Origin must name one of ours (CORS_ORIGINS), and
        a browser write (cookie-less, but sent with an Origin or Sec-Fetch-Site header) from anywhere else is refused before any work.
        Native apps and servers send no Origin; they are identified by X-Client / X-App-Version and protected by tokens and rate limits.
        This stops other websites from using our API on behalf of visitors; it cannot stop a script that forges headers, which is why
        every private call also needs a valid access token. Webhooks (signed by the provider) are exempt."""
        path = request.url.path
        if request.method != "OPTIONS" and path.startswith(API_PREFIX) and not path.startswith(ORIGIN_EXEMPT):
            origin = request.headers.get("origin")
            allowed = set(AppConfig.get().cors_origins)
            if origin and origin not in allowed:
                raise ForbiddenOrigin()
            if not origin and request.headers.get("sec-fetch-site") in ("cross-site", "same-site") and request.method in ("POST", "PUT", "PATCH", "DELETE"):
                raise ForbiddenOrigin()  # a browser always sends Origin on writes; a missing one with Sec-Fetch headers is a forged request
            if origin:
                request.state.api_app = "browser"
            elif request.headers.get("x-client", "").lower() == "mobile":
                request.state.api_app = "mobile"
        return await call_next(request)

    @app.middleware("http")
    async def request_id(request: Request, call_next):
        """Every request gets one id: the one the front end sent in X-Request-Id (if it is a sane value) or a fresh one.
        It is put on every log line, in the response header, and in meta.requestId of the JSON envelope."""
        sent = request.headers.get("x-request-id", "")
        rid = sent if REQUEST_ID_OK.fullmatch(sent) else f"req_{uuid.uuid4().hex[:20]}"
        request.state.request_id = rid
        token = request_id_var.set(rid)
        started = time.perf_counter()
        status = 500
        try:
            try:
                response = await call_next(request)
            except Exception as exc:  # anything no handler claimed (the outermost layer would answer without our headers)
                response, already = error_response(request, exc), True  # already in the envelope
            else:
                already = False
            status = response.status_code
            if request.method in ("POST", "PUT", "PATCH", "DELETE") and status < 400 and request.url.path.startswith(f"{API_PREFIX}/admin/"):
                get_cache().bump("public")  # an admin change (product, price, deal, category, homepage...) drops every cached public read
            response.headers["X-Request-Id"] = rid
            response.headers.setdefault("X-Content-Type-Options", "nosniff")
            if not already and request.url.path.startswith(API_PREFIX) and not request.url.path.startswith(f"{API_PREFIX}/files/") and response.headers.get("content-type", "").startswith("application/json") and status != 204:
                response = await _enveloped(response, status, rid)
            return response
        finally:
            access_log.info("request", extra={"method": request.method, "path": request.url.path, "status": status, "duration_ms": round((time.perf_counter() - started) * 1000, 1), "client": request.client.host if request.client else None, "api_app": getattr(request.state, "api_app", None)})
            request_id_var.reset(token)

    install_exception_handlers(app)

    @app.get(f"{API_PREFIX}/health", tags=["System"], response_model=HealthOut)
    def health():
        return {"status": "ok"}

    @app.get(f"{API_PREFIX}/ready", tags=["System"], response_model=ReadyOut)
    def ready():
        ok = Database.get_instance().health_check()
        cache = get_cache()
        redis_ok = cache.ping() if cache.backend.kind == "redis" else None  # None: not configured (in-process cache)
        ready = ok and redis_ok is not False
        return JSONResponse({"status": "ready" if ready else "unavailable", "database": ok, "redis": redis_ok}, status_code=200 if ready else 503)

    app.include_router(file_router.router, prefix=API_PREFIX)
    app.include_router(catalogue_router.router, prefix=API_PREFIX)
    app.include_router(catalogue_review_router.router, prefix=API_PREFIX)
    app.include_router(auth_router.router, prefix=API_PREFIX)
    app.include_router(accounts_router.router, prefix=API_PREFIX)
    app.include_router(catalogue_import_router.router, prefix=API_PREFIX)  # before admin_router: /admin/products/import/* must not be read as a product id
    app.include_router(admin_router.router, prefix=API_PREFIX)
    app.include_router(marketing_deal_router.router, prefix=API_PREFIX)
    app.include_router(storefront_admin_router.router, prefix=API_PREFIX)
    app.include_router(shipping_admin_router.router, prefix=API_PREFIX)
    app.include_router(staff_router.router, prefix=API_PREFIX)
    app.include_router(customers_router.router, prefix=API_PREFIX)
    app.include_router(checkout_router.router, prefix=API_PREFIX)
    app.include_router(orders_router.router, prefix=API_PREFIX)
    app.include_router(orders_admin_router.router, prefix=API_PREFIX)
    app.include_router(payments_router.router, prefix=API_PREFIX)
    app.include_router(shipping_router.router, prefix=API_PREFIX)
    app.include_router(inventory_router.router, prefix=API_PREFIX)
    app.include_router(notifications_router.router, prefix=API_PREFIX)
    app.include_router(analytics_router.router, prefix=API_PREFIX)
    app.include_router(assistant_router.router, prefix=API_PREFIX)
    app.include_router(support_router.router, prefix=API_PREFIX)
    app.include_router(quotes_router.router, prefix=API_PREFIX)
    app.include_router(b2b_router.router, prefix=API_PREFIX)
    app.include_router(compliance_router.router, prefix=API_PREFIX)
    app.include_router(mobile_router.router, prefix=API_PREFIX)
    app.include_router(commerce_admin_router.router, prefix=API_PREFIX)
    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    return app


app = create_app()
