"""Push notifications (Expo) and WhatsApp behind channel interfaces (Factory + Adapter), like email.

Push goes to the customer's or staff member's registered devices through Expo's push service. WhatsApp has no real adapter yet: it
needs a WhatsApp Business account, approved message templates and API access, so its provider is `none` and the channel is reported
as not configured. `memory` and `console` providers exist for tests and development.
"""
from __future__ import annotations

import logging
import threading
from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx

from utils.logger_util import OUTBOUND_HOOKS

from config import AppConfig

log = logging.getLogger("aeroparthub.push")


@dataclass
class PushMessage:
    title: str
    body: str
    data: dict[str, Any] = field(default_factory=dict)


@dataclass
class PushResult:
    token: str
    ok: bool
    invalid: bool = False  # the device is gone: stop sending to it
    error: str | None = None


class PushChannel(Protocol):
    code: str
    configured: bool

    def send(self, tokens: list[str], message: PushMessage) -> list[PushResult]: ...


class ConsolePushChannel:
    code, configured = "console", True

    def send(self, tokens: list[str], message: PushMessage) -> list[PushResult]:
        log.info("PUSH to %d device(s): %s - %s", len(tokens), message.title, message.body)
        return [PushResult(t, True) for t in tokens]


class MemoryPushChannel:
    """Test double. `sent` is process-wide; tokens in `gone` come back as invalid devices and `down` makes every send fail."""

    code, configured = "memory", True
    sent: list[tuple[list[str], PushMessage]] = []
    gone: set[str] = set()
    down = False
    _lock = threading.Lock()

    def send(self, tokens: list[str], message: PushMessage) -> list[PushResult]:
        if MemoryPushChannel.down:
            raise ConnectionError("push provider down")
        with self._lock:
            MemoryPushChannel.sent.append((list(tokens), message))
        return [PushResult(t, t not in self.gone, t in self.gone) for t in tokens]

    @classmethod
    def reset(cls) -> None:
        with cls._lock:
            cls.sent.clear()
        cls.gone, cls.down = set(), False


class NoPushChannel:
    code, configured = "none", False

    def send(self, tokens: list[str], message: PushMessage) -> list[PushResult]:
        raise RuntimeError("Push notifications are not configured (PUSH_PROVIDER=none).")


class ExpoPushChannel:
    """Expo push service: POST a batch of messages, read one ticket per message back."""

    code, configured = "expo", True
    BATCH = 100

    def __init__(self, url: str, access_token: str, timeout: float = 10.0, transport: httpx.BaseTransport | None = None) -> None:
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        if access_token:
            headers["Authorization"] = f"Bearer {access_token}"
        self._http = httpx.Client(base_url="", headers=headers, timeout=timeout, transport=transport, event_hooks=OUTBOUND_HOOKS)
        self._url = url

    def send(self, tokens: list[str], message: PushMessage) -> list[PushResult]:
        results: list[PushResult] = []
        for i in range(0, len(tokens), self.BATCH):
            chunk = tokens[i : i + self.BATCH]
            response = self._http.post(self._url, json=[{"to": t, "title": message.title, "body": message.body, "data": message.data, "sound": "default"} for t in chunk])
            if response.status_code >= 400:
                raise RuntimeError(f"Expo push returned HTTP {response.status_code}")
            tickets = response.json().get("data", [])
            for token, ticket in zip(chunk, tickets):
                if ticket.get("status") == "ok":
                    results.append(PushResult(token, True))
                else:
                    gone = (ticket.get("details") or {}).get("error") == "DeviceNotRegistered"
                    results.append(PushResult(token, False, gone, ticket.get("message", "rejected")[:200]))
            results += [PushResult(t, False, False, "no ticket returned") for t in chunk[len(tickets):]]
        return results


class PushChannelFactory:
    _registry = {
        "console": lambda s: ConsolePushChannel(),
        "memory": lambda s: MemoryPushChannel(),
        "none": lambda s: NoPushChannel(),
        "expo": lambda s: ExpoPushChannel(s.expo_push_url, s.expo_access_token),
    }
    _cache: dict[str, PushChannel] = {}

    @classmethod
    def create(cls) -> PushChannel:
        s = AppConfig.get()
        key = s.push_provider.lower()
        if key not in cls._registry:
            raise RuntimeError(f"Unknown PUSH_PROVIDER '{key}'. Use one of: {', '.join(cls._registry)}.")
        if key in ("console", "memory") and s.is_production:
            raise RuntimeError(f"PUSH_PROVIDER '{key}' is not allowed in production (use expo or none).")
        if key not in cls._cache:
            cls._cache[key] = cls._registry[key](s)
        return cls._cache[key]

    @classmethod
    def reset(cls) -> None:
        cls._cache.clear()


# ───────────── WhatsApp ─────────────
@dataclass
class WhatsAppMessage:
    template: str  # a template approved in the WhatsApp Business account
    params: list[str]
    link: str = ""


class WhatsAppChannel(Protocol):
    code: str
    configured: bool

    def send(self, phone: str, message: WhatsAppMessage) -> str | None: ...


class ConsoleWhatsAppChannel:
    code, configured = "console", True

    def send(self, phone: str, message: WhatsAppMessage) -> str | None:
        log.info("WHATSAPP to %s template=%s params=%s", phone, message.template, message.params)
        return "console"


class MemoryWhatsAppChannel:
    code, configured = "memory", True
    sent: list[tuple[str, WhatsAppMessage]] = []
    _lock = threading.Lock()

    def send(self, phone: str, message: WhatsAppMessage) -> str | None:
        with self._lock:
            MemoryWhatsAppChannel.sent.append((phone, message))
        return f"wa-{len(MemoryWhatsAppChannel.sent)}"

    @classmethod
    def reset(cls) -> None:
        with cls._lock:
            cls.sent.clear()


class NoWhatsAppChannel:
    code, configured = "none", False

    def send(self, phone: str, message: WhatsAppMessage) -> str | None:
        raise RuntimeError("WhatsApp is not configured (WHATSAPP_PROVIDER=none).")


class WhatsAppChannelFactory:
    _registry = {"none": lambda: NoWhatsAppChannel(), "console": lambda: ConsoleWhatsAppChannel(), "memory": lambda: MemoryWhatsAppChannel()}

    @classmethod
    def create(cls) -> WhatsAppChannel:
        s = AppConfig.get()
        key = s.whatsapp_provider.lower()
        if key not in cls._registry:
            raise RuntimeError(f"Unknown WHATSAPP_PROVIDER '{key}'. Use one of: {', '.join(cls._registry)}.")
        if key in ("console", "memory") and s.is_production:
            raise RuntimeError(f"WHATSAPP_PROVIDER '{key}' is not allowed in production.")
        return cls._registry[key]()
