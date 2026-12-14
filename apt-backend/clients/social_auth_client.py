"""Social sign-in providers (FR-024). Factory + Adapter: the auth service only sees `SocialIdentityProvider`."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import httpx

from config import AppConfig
from utils.logger_util import correlation_headers
from clients.exceptions import SocialLoginUnavailable, SocialProviderTimeout, SocialProviderUnreachable, SocialTokenInvalid


@dataclass
class SocialProfile:
    provider: str
    subject: str
    email: str
    name: str
    email_verified: bool


class SocialIdentityProvider(Protocol):
    name: str

    def verify(self, credential: str) -> SocialProfile: ...


class GoogleProvider:
    """Verifies a Google ID token (from Google Identity Services / expo-auth-session) through Google's tokeninfo endpoint.

    Only the `email` and `profile` scopes are needed. The token's audience must equal GOOGLE_CLIENT_ID.
    """

    name = "google"
    TOKENINFO = "https://oauth2.googleapis.com/tokeninfo"

    def verify(self, credential: str) -> SocialProfile:
        s = AppConfig.get()
        if not s.google_client_id:
            raise SocialLoginUnavailable()
        try:
            r = httpx.get(self.TOKENINFO, params={"id_token": credential}, headers=correlation_headers(), timeout=8)
        except httpx.TimeoutException as exc:
            raise SocialProviderTimeout() from exc
        except httpx.HTTPError as exc:
            raise SocialProviderUnreachable() from exc
        if r.status_code != 200:
            raise SocialTokenInvalid()
        d = r.json()
        if d.get("aud") != s.google_client_id or d.get("iss") not in ("accounts.google.com", "https://accounts.google.com"):
            raise SocialTokenInvalid()
        return SocialProfile("google", d["sub"], d.get("email", "").lower(), d.get("name") or d.get("email", "").split("@")[0], str(d.get("email_verified")).lower() == "true")


class MockProvider:
    """Tests only. credential = 'mock|<subject>|<email>|<name>[|unverified]'."""

    name = "google"

    def verify(self, credential: str) -> SocialProfile:
        if AppConfig.get().is_production:
            raise SocialLoginUnavailable("Not available.")
        parts = credential.split("|")
        if len(parts) < 4 or parts[0] != "mock":
            raise SocialTokenInvalid()
        return SocialProfile("google", parts[1], parts[2].lower(), parts[3], "unverified" not in parts[4:])


class SocialProviderFactory:
    _registry = {"google": lambda: GoogleProvider(), "mock": lambda: MockProvider()}

    @classmethod
    def create(cls) -> SocialIdentityProvider:
        key = AppConfig.get().social_provider.lower()
        if key not in cls._registry:
            raise RuntimeError(f"Unknown SOCIAL_PROVIDER '{key}'.")
        if key == "mock" and AppConfig.get().is_production:
            raise RuntimeError("SOCIAL_PROVIDER 'mock' is not allowed in production.")
        return cls._registry[key]()
