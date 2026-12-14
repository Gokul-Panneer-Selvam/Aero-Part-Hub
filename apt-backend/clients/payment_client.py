"""Payment gateway behind an interface (Factory + Adapter). Razorpay is the only real provider; `mock` exists for development
and tests and is refused in production. Business code never talks to Razorpay directly.

Card, UPI and wallet details never reach this server: the customer pays inside Razorpay Checkout and we only keep ids,
amounts and statuses (PCI DSS SAQ-A).
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
import threading
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

from config import AppConfig
from utils.logger_util import OUTBOUND_HOOKS
from clients.exceptions import PaymentProviderTimeout, PaymentProviderUnavailable

log = logging.getLogger("aeroparthub.payments")


@dataclass
class GatewayOrder:
    id: str


@dataclass
class GatewayPayment:
    id: str
    order_id: str
    amount_paise: int
    currency: str
    status: str  # created | authorized | captured | failed | refunded  (Razorpay vocabulary)
    method: str | None = None
    error_code: str | None = None
    error_description: str | None = None


class PaymentGateway(Protocol):
    code: str
    public_key: str

    def create_order(self, *, amount_paise: int, currency: str, receipt: str, notes: dict[str, str]) -> GatewayOrder: ...

    def fetch_payment(self, payment_id: str) -> GatewayPayment: ...

    def list_order_payments(self, order_id: str) -> list[GatewayPayment]: ...

    def verify_checkout_signature(self, order_id: str, payment_id: str, signature: str) -> bool: ...

    def verify_webhook_signature(self, raw_body: bytes, signature: str) -> bool: ...


def _hmac(secret: str, message: bytes) -> str:
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def _same(expected: str, given: str) -> bool:
    return bool(given) and hmac.compare_digest(expected, given)


def _payment(data: dict[str, Any]) -> GatewayPayment:
    return GatewayPayment(
        id=data["id"], order_id=data.get("order_id") or "", amount_paise=int(data.get("amount", 0)), currency=data.get("currency", "INR"), status=data.get("status", ""),
        method=data.get("method"), error_code=data.get("error_code"), error_description=data.get("error_description"),
    )


class RazorpayGateway:
    code = "razorpay"

    def __init__(self, key_id: str, key_secret: str, webhook_secret: str, base_url: str, timeout: float, transport: httpx.BaseTransport | None = None) -> None:
        self.public_key = key_id
        self._key_secret, self._webhook_secret = key_secret, webhook_secret
        self._http = httpx.Client(base_url=base_url.rstrip("/"), auth=(key_id, key_secret), timeout=timeout, transport=transport, event_hooks=OUTBOUND_HOOKS)

    def _call(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        try:
            response = self._http.request(method, path, **kwargs)
        except httpx.TimeoutException as exc:
            raise PaymentProviderTimeout() from exc
        except httpx.HTTPError as exc:
            raise PaymentProviderUnavailable() from exc
        if response.status_code >= 400:
            # the body can echo request details, so only the status and Razorpay's error code are logged
            code = ""
            try:
                code = response.json().get("error", {}).get("code", "")
            except ValueError:
                pass
            log.error("Razorpay %s %s -> %s %s", method, path, response.status_code, code)
            raise PaymentProviderUnavailable("The payment provider rejected the request. Please try again.")
        return response.json()

    def create_order(self, *, amount_paise: int, currency: str, receipt: str, notes: dict[str, str]) -> GatewayOrder:
        data = self._call("POST", "/orders", json={"amount": amount_paise, "currency": currency, "receipt": receipt[:40], "notes": notes})
        return GatewayOrder(id=data["id"])

    def fetch_payment(self, payment_id: str) -> GatewayPayment:
        return _payment(self._call("GET", f"/payments/{payment_id}"))

    def list_order_payments(self, order_id: str) -> list[GatewayPayment]:
        return [_payment(p) for p in self._call("GET", f"/orders/{order_id}/payments").get("items", [])]

    def verify_checkout_signature(self, order_id: str, payment_id: str, signature: str) -> bool:
        return _same(_hmac(self._key_secret, f"{order_id}|{payment_id}".encode()), signature)

    def verify_webhook_signature(self, raw_body: bytes, signature: str) -> bool:
        return bool(self._webhook_secret) and _same(_hmac(self._webhook_secret, raw_body), signature)


class MockGateway:
    """Deterministic stand-in. Tests (or a developer) register what 'the provider' reports with `simulate`."""

    code = "mock"
    public_key = "rzp_test_mock"
    KEY_SECRET = "mock-key-secret"
    WEBHOOK_SECRET = "mock-webhook-secret"
    payments: dict[str, GatewayPayment] = {}
    fail_next_create = False
    _lock = threading.Lock()

    def create_order(self, *, amount_paise: int, currency: str, receipt: str, notes: dict[str, str]) -> GatewayOrder:
        if MockGateway.fail_next_create:
            MockGateway.fail_next_create = False
            raise PaymentProviderUnavailable()
        return GatewayOrder(id=f"order_mock_{secrets.token_hex(8)}")

    def fetch_payment(self, payment_id: str) -> GatewayPayment:
        try:
            return MockGateway.payments[payment_id]
        except KeyError:
            raise PaymentProviderUnavailable("The payment provider does not know this payment.")

    def list_order_payments(self, order_id: str) -> list[GatewayPayment]:
        return [p for p in MockGateway.payments.values() if p.order_id == order_id]

    def verify_checkout_signature(self, order_id: str, payment_id: str, signature: str) -> bool:
        return _same(_hmac(self.KEY_SECRET, f"{order_id}|{payment_id}".encode()), signature)

    def verify_webhook_signature(self, raw_body: bytes, signature: str) -> bool:
        return _same(_hmac(self.WEBHOOK_SECRET, raw_body), signature)

    @classmethod
    def simulate(cls, order_id: str, status: str, *, payment_id: str | None = None, amount_paise: int, currency: str = "INR", method: str = "upi", error_code: str | None = None) -> GatewayPayment:
        payment = GatewayPayment(payment_id or f"pay_mock_{secrets.token_hex(6)}", order_id, amount_paise, currency, status, method, error_code, "Payment failed" if error_code else None)
        with cls._lock:
            cls.payments[payment.id] = payment
        return payment

    @classmethod
    def reset(cls) -> None:
        with cls._lock:
            cls.payments.clear()
        cls.fail_next_create = False

    @classmethod
    def checkout_signature(cls, order_id: str, payment_id: str) -> str:
        return _hmac(cls.KEY_SECRET, f"{order_id}|{payment_id}".encode())

    @classmethod
    def webhook_signature(cls, raw_body: bytes) -> str:
        return _hmac(cls.WEBHOOK_SECRET, raw_body)


class PaymentGatewayFactory:
    _registry = {
        "razorpay": lambda s: RazorpayGateway(s.razorpay_key_id, s.razorpay_key_secret, s.razorpay_webhook_secret, s.razorpay_base_url, s.payment_gateway_timeout_seconds),
        "mock": lambda s: MockGateway(),
    }
    _cache: dict[str, PaymentGateway] = {}

    @classmethod
    def create(cls) -> PaymentGateway:
        settings = AppConfig.get()
        key = settings.payment_provider.lower()
        if key not in cls._registry:
            raise RuntimeError(f"Unknown PAYMENT_PROVIDER '{key}'. Use one of: {', '.join(cls._registry)}.")
        if key == "mock" and settings.is_production:
            raise RuntimeError("PAYMENT_PROVIDER 'mock' is not allowed in production.")
        if key == "razorpay" and not (settings.razorpay_key_id and settings.razorpay_key_secret):
            raise RuntimeError("Set RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET to use Razorpay.")
        if key not in cls._cache:
            cls._cache[key] = cls._registry[key](settings)
        return cls._cache[key]

    @classmethod
    def register(cls, key: str, creator) -> None:
        cls._registry[key] = creator
        cls._cache.pop(key, None)

    @classmethod
    def reset(cls) -> None:
        cls._cache.clear()
