"""Auth request and response models."""
from __future__ import annotations

from typing import Any

from pydantic import Field

from dto.base_dto import CamelModel
from pydantic import EmailStr


# ───────────── request models ─────────────
class EmailIn(CamelModel):
    email: EmailStr


class RegisterCompleteIn(CamelModel):
    registration_token: str
    full_name: str = Field(min_length=1, max_length=100)
    password: str = Field(max_length=128)
    remember: bool = False


class OtpVerifyIn(CamelModel):
    challenge_id: str
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class OtpResendIn(CamelModel):
    challenge_id: str


class LoginIn(CamelModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    remember: bool = False


class LoginOtpIn(CamelModel):
    email: EmailStr
    remember: bool = False


class GoogleIn(CamelModel):
    credential: str = Field(min_length=1, max_length=4096)
    remember: bool = False


class ResetIn(CamelModel):
    token: str
    new_password: str = Field(max_length=128)


class ChangePasswordIn(CamelModel):
    current_password: str | None = Field(default=None, max_length=128)
    new_password: str = Field(max_length=128)


class StaffSetupIn(CamelModel):
    token: str
    password: str = Field(max_length=128)


# ───────────── generated response models ─────────────
class CurrentSessionOut(CamelModel):
    realm: str
    expires_at: str
    user: CurrentSessionOutUser


class CurrentSessionOutUser(CamelModel):
    id: str
    full_name: str
    email: str
    email_verified: bool | None = None
    phone: Any = None
    alternate_phone: Any = None
    account_type: str | None = None
    gstin: Any = None
    member_since: str | None = None
    has_password: bool | None = None
    preferences: CurrentSessionOutUserPreferences | None = None
    roles: list[str] | None = None
    permissions: list[str] | None = None
    navigation: list[CurrentSessionOutUserNavigationItem] | None = None


class CurrentSessionOutUserPreferences(CamelModel):
    notification_channel: str


class CurrentSessionOutUserNavigationItem(CamelModel):
    key: str
    label: str


class GoogleOut(CamelModel):
    realm: str | None = None
    expires_at: str | None = None
    user: GoogleOutUser | None = None
    token: str | None = None
    access_token: str | None = None
    refresh_token: str | None = None
    token_type: str | None = None
    expires_in: int | None = None
    requires_link_confirmation: bool | None = None
    challenge: GoogleOutChallenge | None = None


class GoogleOutUser(CamelModel):
    id: str
    full_name: str
    email: str
    email_verified: bool
    phone: Any = None
    alternate_phone: Any = None
    account_type: str
    gstin: Any = None
    member_since: str
    has_password: bool
    preferences: GoogleOutUserPreferences


class GoogleOutUserPreferences(CamelModel):
    notification_channel: str


class GoogleOutChallenge(CamelModel):
    challenge_id: str
    channel: str
    masked_recipient: str
    expires_at: str
    resend_available_at: str


class ListSessionsOut(CamelModel):
    data: list[ListSessionsOutDataItem]


class ListSessionsOutDataItem(CamelModel):
    id: str
    current: bool
    client: str
    ip: str
    user_agent: str
    created_at: str
    last_seen_at: str
    expires_at: str
    remember: bool


class LoginOut(CamelModel):
    realm: str
    expires_at: str
    user: LoginOutUser
    token: str | None = None
    access_token: str | None = None
    refresh_token: str | None = None
    token_type: str | None = None
    expires_in: int | None = None


class LoginOutUser(CamelModel):
    id: str
    full_name: str
    email: str
    email_verified: bool
    phone: Any = None
    alternate_phone: Any = None
    account_type: str
    gstin: Any = None
    member_since: str
    has_password: bool
    preferences: LoginOutUserPreferences


class LoginOutUserPreferences(CamelModel):
    notification_channel: str


class LoginOtpOut(CamelModel):
    challenge: LoginOtpOutChallenge


class LoginOtpOutChallenge(CamelModel):
    challenge_id: str
    channel: str
    masked_recipient: str
    expires_at: str
    resend_available_at: str


class OtpResendOut(CamelModel):
    challenge: OtpResendOutChallenge


class OtpResendOutChallenge(CamelModel):
    challenge_id: str
    channel: str
    masked_recipient: str
    expires_at: str
    resend_available_at: str


class RegisterOut(CamelModel):
    challenge: RegisterOutChallenge


class RegisterOutChallenge(CamelModel):
    challenge_id: str
    channel: str
    masked_recipient: str
    expires_at: str
    resend_available_at: str


class RegisterCompleteOut(CamelModel):
    realm: str
    expires_at: str
    user: RegisterCompleteOutUser
    token: str | None = None
    access_token: str | None = None
    refresh_token: str | None = None
    token_type: str | None = None
    expires_in: int | None = None


class RegisterCompleteOutUser(CamelModel):
    id: str
    full_name: str
    email: str
    email_verified: bool
    phone: Any = None
    alternate_phone: Any = None
    account_type: str
    gstin: Any = None
    member_since: str
    has_password: bool
    preferences: RegisterCompleteOutUserPreferences


class RegisterCompleteOutUserPreferences(CamelModel):
    notification_channel: str


class StaffLoginOut(CamelModel):
    realm: str
    expires_at: str
    user: StaffLoginOutUser
    token: str | None = None
    access_token: str | None = None
    refresh_token: str | None = None
    token_type: str | None = None
    expires_in: int | None = None


class StaffLoginOutUser(CamelModel):
    id: str
    full_name: str
    email: str
    roles: list[str]
    permissions: list[str]
    navigation: list[StaffLoginOutUserNavigationItem]


class StaffLoginOutUserNavigationItem(CamelModel):
    key: str
    label: str


class StaffSetupOut(CamelModel):
    realm: str
    expires_at: str
    user: StaffSetupOutUser
    token: str
    access_token: str | None = None
    refresh_token: str | None = None
    token_type: str | None = None
    expires_in: int | None = None


class StaffSetupOutUser(CamelModel):
    id: str
    full_name: str
    email: str
    roles: list[str]
    permissions: list[str]
    navigation: list[StaffSetupOutUserNavigationItem]


class StaffSetupOutUserNavigationItem(CamelModel):
    key: str
    label: str


class RefreshIn(CamelModel):
    refresh_token: str | None = None


class RefreshOut(CamelModel):
    realm: str
    expires_at: str
    token: str
    access_token: str
    refresh_token: str
    token_type: str
    expires_in: int


class RegistrationTokenOut(CamelModel):
    registration_token: str
    email: str


class EmailChangeOut(CamelModel):
    user: dict[str, Any]


OtpVerifyOut = RegistrationTokenOut | LoginOut | EmailChangeOut  # which one depends on what the code was for (register | login | google_link | email_change)
