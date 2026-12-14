"""Mobile request and response models."""
from __future__ import annotations



from dto.base_dto import CamelModel


# ───────────── generated response models ─────────────
class AppConfigOut(CamelModel):
    platform: str | None = None
    version: str | None = None
    min_version: str | None = None
    latest_version: str | None = None
    store_url: str | None = None
    update_required: bool
    update_available: bool
    enforced: bool
    maintenance: AppConfigOutMaintenance
    deep_link_scheme: str
    api_version: str
    web_url: str
    features: AppConfigOutFeatures
    policies: AppConfigOutPolicies


class AppConfigOutMaintenance(CamelModel):
    enabled: bool
    message: str


class AppConfigOutFeatures(CamelModel):
    push: bool
    chat_assistant: bool
    bulk_quotes: bool
    guest_cart: bool


class AppConfigOutPolicies(CamelModel):
    privacy: str
    returns: str
    shipping: str


class GetAppSettingsOut(CamelModel):
    ios: GetAppSettingsOutIos
    android: GetAppSettingsOutAndroid
    enforce_min_version: bool
    maintenance: GetAppSettingsOutMaintenance


class GetAppSettingsOutIos(CamelModel):
    min_version: str
    latest_version: str
    store_url: str


class GetAppSettingsOutAndroid(CamelModel):
    min_version: str
    latest_version: str
    store_url: str


class GetAppSettingsOutMaintenance(CamelModel):
    enabled: bool
    message: str


class PutAppSettingsOut(CamelModel):
    ios: PutAppSettingsOutIos
    android: PutAppSettingsOutAndroid
    enforce_min_version: bool
    maintenance: PutAppSettingsOutMaintenance


class PutAppSettingsOutIos(CamelModel):
    min_version: str
    latest_version: str
    store_url: str


class PutAppSettingsOutAndroid(CamelModel):
    min_version: str
    latest_version: str
    store_url: str


class PutAppSettingsOutMaintenance(CamelModel):
    enabled: bool
    message: str
