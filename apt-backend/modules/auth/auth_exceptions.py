"""Errors of the auth package. Raise these; `utils/exception_handlers.py` turns them into the response envelope."""
from __future__ import annotations

from utils.exceptions import EmailTaken, BadRequestError, ForbiddenError, GoneError, NotFoundError, TooManyRequestsError, UnauthorizedError, UnprocessableError


class AccountDeactivated(ForbiddenError):
    code = 'ACCOUNT_DEACTIVATED'
    message = 'This account has been deactivated. Contact an administrator.'

class InvalidCurrentPassword(BadRequestError):
    code = 'INVALID_CURRENT_PASSWORD'
    message = 'Your current password is not correct.'

class OtpCooldown(TooManyRequestsError):
    code = 'OTP_COOLDOWN'

class OtpExpired(GoneError):
    code = 'OTP_EXPIRED'
    message = 'This code has expired. Request a new one.'

class OtpLocked(GoneError):
    code = 'OTP_LOCKED'
    message = 'Too many incorrect attempts. Request a new code.'

class SameEmail(UnprocessableError):
    code = 'SAME_EMAIL'
    message = 'That is already your email address.'

class SessionNotFound(NotFoundError):
    code = 'SESSION_NOT_FOUND'
    message = 'Session not found.'

class SocialEmailUnverified(UnauthorizedError):
    code = 'SOCIAL_EMAIL_UNVERIFIED'
    message = 'Your Google email address is not verified.'

class TokenExpired(GoneError):
    code = 'TOKEN_EXPIRED'
    message = 'This link has expired. Request a new one.'

class TokenInvalid(BadRequestError):
    code = 'TOKEN_INVALID'
    message = 'This link is invalid or has already been used.'

class TooManyAttempts(TooManyRequestsError):
    code = 'TOO_MANY_ATTEMPTS'
    message = 'Too many failed attempts. Please try again later.'

class InvalidCredentials(UnauthorizedError):
    code = "INVALID_CREDENTIALS"
    message = "Invalid email or password."


class OtpRateLimited(TooManyRequestsError):
    code = "OTP_RATE_LIMITED"
    message = "Too many codes requested. Please try again later."


class OtpResendTooSoon(TooManyRequestsError):
    code = "OTP_RESEND_TOO_SOON"
    message = "You can request a new code shortly."


CONSTRAINT_ERRORS = {"uq_customers_lower_email": (EmailTaken, "email")}


class RefreshTokenInvalid(UnauthorizedError):
    code = "REFRESH_TOKEN_INVALID"
    message = "Your session has ended. Sign in again."


class RefreshTokenReused(UnauthorizedError):
    code = "REFRESH_TOKEN_REUSED"
    message = "This refresh token was already used, so the session was closed for safety. Sign in again."
