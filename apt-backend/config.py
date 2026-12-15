"""Application configuration (Singleton).

`AppConfig.get()` returns the one `Settings` instance for the process. Services never read
environment variables directly; they receive settings through this class or the DI container.
"""
from __future__ import annotations

import json
import threading
from typing import Any

from pydantic import Field
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict


API_PREFIX = "/api/v1"

class SecretsManagerSource(PydanticBaseSettingsSource):
    """Settings found in the AWS secret (when AWS_SECRET_NAME is set) win over the environment; see clients/secrets_client.py."""

    def get_field_value(self, field: Any, field_name: str) -> tuple[Any, str, bool]:
        return None, field_name, False

    def __call__(self) -> dict[str, Any]:
        from clients.secrets_client import load_secret_values

        found = load_secret_values()
        out: dict[str, Any] = {}
        for name, field in self.settings_cls.model_fields.items():
            if name in found:
                value = found[name]
                complex_type = any(x in str(field.annotation) for x in ("list", "dict"))
                out[name] = json.loads(value) if complex_type and isinstance(value, str) else value
        return out


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    @classmethod
    def settings_customise_sources(cls, settings_cls, init_settings, env_settings, dotenv_settings, file_secret_settings):
        return (init_settings, SecretsManagerSource(settings_cls), env_settings, dotenv_settings, file_secret_settings)

    app_env: str = "development"
    database_url: str = "postgresql+psycopg://aeroparthub:aeroparthub@localhost:5433/aeroparthub"
    db_pool_size: int = 10
    db_max_overflow: int = 10
    db_statement_timeout_ms: int = 15000

    # ── auth (M03) ──
    otp_pepper: str = "dev-otp-pepper-change-me"  # HMAC key for OTP hashing; MUST be set in production
    argon2_time_cost: int = 3
    argon2_memory_kib: int = 65536
    cookie_secure: bool = False  # true in production (HTTPS only)
    cookie_domain: str | None = None
    customer_idle_minutes: int = 24 * 60  # session without "remember me"
    customer_remember_idle_minutes: int = 7 * 24 * 60  # FR-025: 7 days with Remember Me
    customer_mobile_idle_minutes: int = 30 * 24 * 60
    customer_absolute_days: int = 90
    staff_idle_minutes: int = 30  # FR-025: 30 minutes for admin
    staff_absolute_hours: int = 12
    login_max_failures: int = 5  # FR-021
    login_lock_minutes: int = 15
    rate_limit_enabled: bool = True
    staff_email_domains: list[str] = Field(default_factory=lambda: ["aeroparthub.co"])
    admin_base_url: str = "http://localhost:3100"
    google_client_id: str = ""
    social_provider: str = "google"  # google | mock (tests)

    # ── commerce (M04) ──
    redis_url: str = ""  # e.g. redis://localhost:6379/0 ; empty = in-process cache
    cache_enabled: bool = True
    cache_prefix: str = "aph"
    jwt_secret: str = "dev-jwt-secret-change-me"  # HS256 key for access tokens; MUST be set in production
    jwt_issuer: str = "aeroparthub"
    access_token_minutes: int = 15
    refresh_reuse_grace_seconds: int = 10  # a second refresh with the just-rotated token inside this window is a double submit, not theft
    signing_secret: str = "dev-signing-secret-change-me"  # HMAC key for preview tokens and cart-offer links
    seller_name: str = "AeroPartHub"
    seller_gstin: str = ""
    seller_state_code: str = "29"  # place of supply is intra-state when the shipping state matches this (owner to confirm)
    seller_address: str = ""
    invoice_prefix: str = "ZP"
    invoice_issue_at: str = "packed"  # processing | packed — the FRD says "on confirmation"; owner/accountant to confirm
    evidence_max_bytes: int = 5 * 1024 * 1024  # replacement photos
    evidence_max_files: int = 5
    review_image_max_bytes: int = 5 * 1024 * 1024  # photos attached to a product review
    review_video_max_bytes: int = 25 * 1024 * 1024  # one short video per upload
    review_max_media: int = 5  # photos + videos per review
    shipping_gst_rate_percent: float = 18.0  # GST on freight; shipping is quoted tax-inclusive
    max_quantity_per_line: int = 50
    preorder_max_quantity: int = 10
    payment_window_minutes: int = 30  # how long stock is held for an unpaid order
    coupon_applies_to_deal_items: bool = False  # business decision: do coupons stack on top of deal prices?
    default_weight_grams: int = 500
    carrier_tracking_url_template: str = ""  # e.g. https://carrier.example/track?awb={awb}; used for manual AWB links
    abandonment_hours_over_10k: int = 24
    abandonment_hours_5k_to_10k: int = 72
    abandonment_hours_under_5k: int = 120
    offer_valid_hours: int = 72

    # ── payments (M06) ──
    payment_provider: str = "mock"  # razorpay | mock (development and tests only)
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""  # separate from the key secret; set in the Razorpay dashboard
    razorpay_base_url: str = "https://api.razorpay.com/v1"
    payment_gateway_timeout_seconds: float = 8.0
    payment_grace_minutes: int = 5  # an attempt the customer is mid-way through keeps the order alive this long past the deadline
    payment_reconcile_after_minutes: int = 2

    # ── assistant and support (M08) ──
    assistant_provider: str = "rules"  # rules | bedrock
    knowledge_indexer: str = "local"  # local | pgvector
    aws_region: str = "ap-south-1"
    bedrock_region: str = ""  # optional override of aws_region
    bedrock_chat_model_id: str = "anthropic.claude-3-haiku-20240307-v1:0"
    bedrock_embed_model_id: str = "amazon.titan-embed-text-v2:0"
    bedrock_embed_dimensions: int = 1024
    bedrock_timeout_seconds: float = 20.0
    bedrock_max_tokens: int = 512
    bedrock_top_k: int = 8
    bedrock_search_max_distance: float = 0.55
    chat_message_max_chars: int = 1000
    chat_max_messages: int = 100  # per conversation
    knowledge_stale_job_minutes: int = 15
    chat_export_max_days: int = 92

    # ── inventory and imports (M09) ──
    adjustment_max_delta: int = 100000
    import_max_csv_bytes: int = 5 * 1024 * 1024
    import_max_rows: int = 500
    import_zip_max_bytes: int = 100 * 1024 * 1024  # FR-064: configurable, default 100 MB
    import_image_max_bytes: int = 5 * 1024 * 1024
    upload_dir: str = "static/uploads"  # local mode: public images; relative to the app root
    private_dir: str = "var/private"  # local mode: generated files and evidence photos (never served directly)
    storage_backend: str = "local"  # local | r2
    r2_account_id: str = ""
    r2_endpoint: str = ""  # optional override of https://<account>.r2.cloudflarestorage.com
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""
    r2_public_bucket: str = ""  # images, served through the CDN
    r2_private_bucket: str = ""  # invoices, exports, labels, evidence photos (signed URLs only)
    cdn_base_url: str = ""  # e.g. https://cdn.aeroparthub.co (custom domain on the public bucket)
    signed_url_ttl_seconds: int = 600

    # ── notifications and messaging (M10) ──
    marketing_default_opt_in: bool = True  # customers with no saved choice receive promotions until they opt out (FRD); set false for opt-in-first. Legal decision
    push_provider: str = "console"  # console | memory | expo | none
    expo_push_url: str = "https://exp.host/--/api/v2/push/send"
    expo_access_token: str = ""
    notification_webhook_secret: str = ""  # HMAC key for delivery receipts from the email provider
    notification_retention_days: int = 90
    notification_dispatch_batch: int = 500
    broadcast_max_audience: int = 20000
    unsubscribe_token_days: int = 400

    # ── mobile apps (M13) ──
    app_scheme: str = "aeroparthub"  # deep links: aeroparthub://orders/ZP-100001

    # ── B2B (M11) ──
    bulk_pricing_audience: str = "business"  # business = tagged Business Buyers or a GSTIN typed at checkout; everyone = any customer. Owner decision
    quote_sla_hours: int = 48  # shown on the quote form and in the acknowledgement; overdue quotes are flagged to staff
    gstin_provider: str = "none"  # none | memory. No GST-portal adapter: needs an API provider account

    # ── email delivery (full notifications arrive with M10) ──
    email_provider: str = "console"  # console | smtp | memory
    email_from: str = "AeroPartHub <no-reply@aeroparthub.co>"
    smtp_host: str = "localhost"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_starttls: bool = True

    cors_origins: list[str] = Field(default_factory=lambda: [
        "http://localhost:3000", "http://127.0.0.1:3000",  # storefront (Next.js)
        "http://localhost:3100", "http://127.0.0.1:3100",  # admin console
        "http://localhost:8081", "http://localhost:19006",  # mobile app in the browser (Expo web)
    ])
    public_base_url: str = "http://localhost:8000"
    store_base_url: str = "http://localhost:3000"
    tax_inclusive_prices: bool = True
    free_shipping_threshold_paise: int = 500000
    replacement_window_days: int = 7
    support_email: str = "support@aeroparthub.co"
    sales_email: str = "sales@aeroparthub.co"
    support_phone: str = "+91 98765 43210"


    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"


class AppConfig:
    """Thread-safe lazy singleton holder for `Settings`."""

    _instance: Settings | None = None
    _lock = threading.Lock()

    @classmethod
    def get(cls) -> Settings:
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = Settings()
        return cls._instance

    @classmethod
    def override(cls, settings: Settings) -> None:
        """Test hook: replace the active settings."""
        with cls._lock:
            cls._instance = settings

    @classmethod
    def reset(cls) -> None:
        with cls._lock:
            cls._instance = None
