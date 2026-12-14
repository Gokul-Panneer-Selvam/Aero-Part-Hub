"""Promotional consent, suppression and unsubscribe links (FR-072; backend requirements section 8).

Only promotional messages (broadcasts, cart offers) are subject to consent: order, shipping, payment and support messages always go.
A customer with no saved choice follows MARKETING_DEFAULT_OPT_IN. An address that bounced hard or complained is suppressed for
promotions. Unsubscribe links are signed and expire; the link opens a page (no change), and only a POST changes anything, so mail
scanners that open links cannot unsubscribe people by accident.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from config import AppConfig
from utils.id_util import new_id
from schemas.notification_schema import ConsentEvent, NotificationPreference
from modules.notification.notification_repo import NotificationRepo
from modules.notification.notification_exceptions import LinkExpired, LinkInvalid

CHANNELS = ("email", "push", "whatsapp")


def default_prefs() -> dict[str, bool]:
    on = AppConfig.get().marketing_default_opt_in
    return {c: on for c in CHANNELS}


def _row_prefs(row: NotificationPreference | None) -> dict[str, bool]:
    if row is None:
        return default_prefs()
    return {"email": row.marketing_email, "push": row.marketing_push, "whatsapp": row.marketing_whatsapp}


class ConsentService:
    def __init__(self, session: Session) -> None:
        self.s = session
        self.repo = NotificationRepo(session)

    def prefs(self, customer_id: str) -> dict[str, bool]:
        return _row_prefs(self.repo.get_preferences(customer_id))

    def prefs_for(self, customer_ids: list[str]) -> dict[str, dict[str, bool]]:
        rows = self.repo.preferences_for(customer_ids)
        return {cid: _row_prefs(rows.get(cid)) for cid in customer_ids}

    def allowed(self, customer_id: str, channel: str) -> bool:
        return self.prefs(customer_id)[channel]

    def set_prefs(self, customer_id: str, changes: dict[str, bool], source: str) -> dict[str, bool]:
        """Save the channels that changed and write one consent event for each change."""
        row = self.repo.get_preferences(customer_id)
        current = _row_prefs(row)
        if row is None:
            row = NotificationPreference(customer_id=customer_id, marketing_email=current["email"], marketing_push=current["push"], marketing_whatsapp=current["whatsapp"])
            self.repo.add_preferences(row)
        for channel, granted in changes.items():
            if current[channel] != granted:  # saving an unchanged value records nothing
                setattr(row, f"marketing_{channel}", granted)
                self.repo.add_consent_event(ConsentEvent(id=new_id("consent"), customer_id=customer_id, channel=channel, granted=granted, source=source))
        self.repo.flush()
        return _row_prefs(row)

    def history(self, customer_id: str) -> list[dict[str, Any]]:
        return [{"channel": r.channel, "granted": r.granted, "source": r.source, "at": r.at} for r in self.repo.consent_history(customer_id)]

    # ── suppression ──────────────────────────────────────────────────────────
    def is_suppressed(self, email: str) -> bool:
        return self.repo.is_suppressed(email.strip().lower())

    def suppress(self, email: str, reason: str) -> None:
        self.repo.add_suppression(email.strip().lower(), reason)


def unsubscribe_token(customer_id: str, channel: str) -> str:
    from modules.checkout.checkout_service import sign_preview

    expires = datetime.now(timezone.utc) + timedelta(days=AppConfig.get().unsubscribe_token_days)
    return sign_preview({"k": "unsub", "u": customer_id, "ch": channel, "exp": expires.timestamp()})


def read_unsubscribe_token(token: str) -> tuple[str, str]:
    from modules.checkout.checkout_service import read_preview

    data = read_preview(token, LinkExpired, LinkInvalid)
    if data.get("k") != "unsub" or data.get("ch") not in CHANNELS or not data.get("u"):
        raise LinkInvalid()
    return data["u"], data["ch"]


def unsubscribe_url(customer_id: str, channel: str = "email") -> str:
    return f"{AppConfig.get().store_base_url.rstrip('/')}/unsubscribe?token={unsubscribe_token(customer_id, channel)}"


def one_click_url(customer_id: str, channel: str = "email") -> str:
    return f"{AppConfig.get().public_base_url.rstrip('/')}/api/v1/notifications/unsubscribe/one-click?token={unsubscribe_token(customer_id, channel)}"

