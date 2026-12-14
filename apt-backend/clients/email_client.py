"""Outbound email channels (Factory + Adapter). Business code only talks to `EmailChannel`.

Providers: `console` (dev: logs the message), `smtp` (production), `memory` (tests: captured in `MemoryEmailChannel.sent`).
Push notifications have their own factory in clients/push_client.py.
"""
from __future__ import annotations

import logging
import smtplib
import threading
from dataclasses import dataclass, field
from email.message import EmailMessage
from typing import Protocol

from config import AppConfig

log = logging.getLogger("aeroparthub.email")


@dataclass
class OutboundEmail:
    to: str
    subject: str
    text: str
    html: str | None = None
    template: str = ""
    params: dict = field(default_factory=dict)
    headers: dict = field(default_factory=dict)  # e.g. List-Unsubscribe on promotional mail


@dataclass
class SendResult:
    message_id: str | None = None


class EmailChannel(Protocol):
    def send(self, message: OutboundEmail) -> SendResult: ...


class ConsoleEmailChannel:
    def send(self, message: OutboundEmail) -> SendResult:
        log.info("EMAIL to=%s subject=%r\n%s", message.to, message.subject, message.text)
        return SendResult("console")


class MemoryEmailChannel:
    """Test double. `sent` is process-wide so tests can read OTP codes / links from delivered mail."""

    sent: list[OutboundEmail] = []
    _lock = threading.Lock()

    def send(self, message: OutboundEmail) -> SendResult:
        with self._lock:
            MemoryEmailChannel.sent.append(message)
        return SendResult(f"memory-{len(MemoryEmailChannel.sent)}")

    @classmethod
    def clear(cls) -> None:
        with cls._lock:
            cls.sent.clear()

    @classmethod
    def to(cls, address: str, template: str | None = None) -> list[OutboundEmail]:
        return [m for m in cls.sent if m.to.lower() == address.lower() and (template is None or m.template == template)]


class SmtpEmailChannel:
    def __init__(self, host: str, port: int, user: str, password: str, sender: str, starttls: bool) -> None:
        self.host, self.port, self.user, self.password, self.sender, self.starttls = host, port, user, password, sender, starttls

    def send(self, message: OutboundEmail) -> SendResult:
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = self.sender, message.to, message.subject
        for name, value in message.headers.items():
            msg[name] = value
        msg.set_content(message.text)
        if message.html:
            msg.add_alternative(message.html, subtype="html")
        with smtplib.SMTP(self.host, self.port, timeout=20) as smtp:
            if self.starttls:
                smtp.starttls()
            if self.user:
                smtp.login(self.user, self.password)
            smtp.send_message(msg)
        return SendResult(msg.get("Message-ID"))


class EmailChannelFactory:
    """Chooses the provider from configuration; unknown providers fail fast at start-up."""

    _registry = {
        "console": lambda s: ConsoleEmailChannel(),
        "memory": lambda s: MemoryEmailChannel(),
        "smtp": lambda s: SmtpEmailChannel(s.smtp_host, s.smtp_port, s.smtp_user, s.smtp_password, s.email_from, s.smtp_starttls),
    }
    _cache: dict[str, EmailChannel] = {}

    @classmethod
    def create(cls, provider: str | None = None) -> EmailChannel:
        settings = AppConfig.get()
        key = (provider or settings.email_provider).lower()
        if key not in cls._registry:
            raise RuntimeError(f"Unknown EMAIL_PROVIDER '{key}'. Use one of: {', '.join(cls._registry)}.")
        if key in ("console", "memory") and settings.is_production:
            raise RuntimeError(f"EMAIL_PROVIDER '{key}' is not allowed in production.")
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
