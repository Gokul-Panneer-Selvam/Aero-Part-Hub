"""Public delivery checks on the product page and in the cart (FR-050, FR-052)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from clients.db_client import UnitOfWork, get_uow
from utils.ratelimit_util import rate_limit
from utils.security_util import CustomerContext, get_optional_customer
from utils.india_util import PIN_RE
from modules.checkout.checkout_cart_service import CartService
from modules.shipping.shipping_tracking_service import handle_carrier_webhook
from modules.shipping.shipping_service import cart_weight_grams, product_delivery, quote_view
from utils.route_util import TypedRoute
from modules.shipping.shipping_dto import CarrierWebhookOut, CartDeliveryCheckOut, ProductDeliveryCheckOut
from modules.shipping.shipping_exceptions import InvalidPincode
from utils.exceptions import PayloadTooLarge

router = APIRouter(route_class=TypedRoute)
POSTAL = Query(alias="postalCode", min_length=6, max_length=6)


def _json(data) -> JSONResponse:
    resp = JSONResponse(jsonable_encoder(data, by_alias=True))
    resp.headers["Cache-Control"] = "no-store"
    return resp


def _pin(postal_code: str) -> str:
    if not PIN_RE.match(postal_code):
        raise InvalidPincode(details=[{"field": "postalCode", "code": "INVALID", "message": "Enter a valid 6-digit PIN code."}])
    return postal_code


@router.get("/products/{id_or_slug}/delivery", tags=["Shipping"], summary="Can we deliver this product to a PIN code, when, and for how much?",
            dependencies=[Depends(rate_limit("delivery_check", 60, 60))], response_model=ProductDeliveryCheckOut)
def product_delivery_check(id_or_slug: str, postal_code: str = POSTAL, quantity: int = 1, uow: UnitOfWork = Depends(get_uow)):
    return _json(product_delivery(uow.session, id_or_slug, _pin(postal_code), quantity))


@router.get("/cart/delivery", tags=["Shipping"], summary="Delivery estimate and shipping cost for the current cart", dependencies=[Depends(rate_limit("delivery_check", 60, 60))], response_model=CartDeliveryCheckOut)
def cart_delivery_check(request: Request, postal_code: str = POSTAL, uow: UnitOfWork = Depends(get_uow), me: CustomerContext | None = Depends(get_optional_customer)):
    postal_code = _pin(postal_code)
    carts = CartService(uow.session)
    token = request.headers.get("x-cart-token") or request.cookies.get("zp_cart")
    cart = carts.find(customer_id=me.id) if me else (carts.find(guest_token=token) if token else None)
    if cart is None:
        return _json({**quote_view(uow.session, postal_code, 0, 0), "shippingPaise": None, "weightGrams": 0, "cartEmpty": True})
    comp = carts.compute(cart, me.id if me else None, adjust=False)
    weight = cart_weight_grams(uow.session, comp.active_lines)
    return _json({**quote_view(uow.session, postal_code, weight, comp.subtotal_paise - comp.discount_paise), "cartEmpty": not comp.active_lines})


# ───────────── courier webhook (authenticated by a shared key, not a session) ─────────────
MAX_WEBHOOK_BYTES = 1024 * 1024


@router.post("/webhooks/courier", tags=["Webhooks"], summary="Courier tracking updates. The adapter for the configured courier parses the body; duplicates are ignored", response_model=CarrierWebhookOut)
async def carrier_webhook(request: Request, x_aeroparthub_webhook_key: str | None = Header(default=None)):
    from starlette.concurrency import run_in_threadpool

    raw = bytearray()
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > MAX_WEBHOOK_BYTES:
            raise PayloadTooLarge()

    def work() -> dict:
        with UnitOfWork() as uow:  # one transaction: every scan in the call is stored together or retried together
            return handle_carrier_webhook(uow.session, uow, bytes(raw), x_aeroparthub_webhook_key or "")

    return _json(await run_in_threadpool(work))
