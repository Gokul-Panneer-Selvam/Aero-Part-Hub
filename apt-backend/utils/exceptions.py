"""Base exceptions and the errors shared by every module.

Code never builds an error response. It raises one of these; the handlers in `utils/exception_handlers.py` (installed once on the app)
turn it into the common response envelope with the right HTTP status. Each module keeps its own errors in `modules/<module>/<module>_exceptions.py`
as small subclasses of the bases below (fixed `code`, default `message`), e.g. `class ProductNotFound(NotFoundError)`.
"""
from __future__ import annotations

from typing import Any

Details = list[dict[str, Any]] | dict[str, Any]


class AppException(Exception):
    """Anything the application raises on purpose. Subclasses fix `status_code`, `code` and a default `message`."""

    status_code: int = 500
    code: str = "INTERNAL_ERROR"
    message: str = "Something went wrong."

    def __init__(self, message: str | None = None, *, code: str | None = None, details: Details | None = None, headers: dict[str, str] | None = None, **extra: Any) -> None:
        self.message = message or type(self).message
        self.code = code or type(self).code
        self.details: Details = details or []
        self.headers = headers or {}
        self.extra = extra  # additional machine-readable fields returned inside `error`
        super().__init__(self.message)

    @property
    def status(self) -> int:  # older call sites and tests read .status
        return self.status_code


class BadRequestError(AppException):
    status_code, code, message = 400, "BAD_REQUEST", "The request is not valid."


class UnauthorizedError(AppException):
    status_code, code, message = 401, "UNAUTHORIZED", "Authentication is required."


class ForbiddenError(AppException):
    status_code, code, message = 403, "FORBIDDEN", "You do not have permission to do this."


class NotFoundError(AppException):
    status_code, code, message = 404, "NOT_FOUND", "The resource was not found."


class ConflictError(AppException):
    status_code, code, message = 409, "CONFLICT", "The request conflicts with the current state."


class GoneError(AppException):
    status_code, code, message = 410, "GONE", "This is no longer available."


class PreconditionFailedError(AppException):
    status_code, code, message = 412, "PRECONDITION_FAILED", "This record was changed by someone else. Reload and try again."


class PayloadTooLargeError(AppException):
    status_code, code, message = 413, "PAYLOAD_TOO_LARGE", "The upload is too large."


class UnprocessableError(AppException):
    """Business-rule and validation failures: the request is well formed but cannot be accepted."""

    status_code, code, message = 422, "UNPROCESSABLE", "The request cannot be processed."


class PreconditionRequiredError(AppException):
    status_code, code, message = 428, "PRECONDITION_REQUIRED", "A precondition header is required."


class TooManyRequestsError(AppException):
    status_code, code, message = 429, "RATE_LIMITED", "Too many requests. Please slow down."


class UpstreamError(AppException):
    status_code, code, message = 502, "UPSTREAM_UNAVAILABLE", "A service we depend on is unavailable. Please try again."


class ServiceUnavailableError(AppException):
    status_code, code, message = 503, "SERVICE_UNAVAILABLE", "The service is temporarily unavailable."


class UpstreamTimeoutError(AppException):
    status_code, code, message = 504, "UPSTREAM_TIMEOUT", "A service we depend on took too long to respond."


# ───────────── errors shared by several modules ─────────────

class CouponNotFound(NotFoundError):
    code = 'COUPON_NOT_FOUND'
    message = 'Coupon not found.'

class CustomerNotFound(NotFoundError):
    code = 'CUSTOMER_NOT_FOUND'
    message = 'The account no longer exists.'

class DealNotFound(NotFoundError):
    code = 'DEAL_NOT_FOUND'
    message = 'Deal not found.'

class EmailTaken(ConflictError):
    code = 'EMAIL_TAKEN'
    message = 'An account with this email already exists.'

class FileTooLarge(PayloadTooLargeError):
    code = 'FILE_TOO_LARGE'

class Forbidden(ForbiddenError):
    code = 'FORBIDDEN'
    message = 'You do not have permission to do this.'

class GstinInvalid(UnprocessableError):
    code = 'GSTIN_INVALID'
    message = 'Enter a valid 15-character GSTIN.'

class IdempotencyKeyRequired(BadRequestError):
    code = 'IDEMPOTENCY_KEY_REQUIRED'
    message = 'Send an Idempotency-Key header (8-128 characters).'

class InvalidCursor(BadRequestError):
    code = 'INVALID_CURSOR'
    message = 'The cursor is invalid or expired.'

class InvalidPayload(BadRequestError):
    code = 'INVALID_PAYLOAD'
    message = 'The request body is not valid.'

class InvalidQuantity(UnprocessableError):
    code = 'INVALID_QUANTITY'
    message = 'Enter a valid quantity.'

class InvalidRange(UnprocessableError):
    code = 'INVALID_RANGE'
    message = 'The date range is not valid.'

class NoDraft(NotFoundError):
    code = 'NO_DRAFT'
    message = 'There is no draft.'

class NoteRequired(UnprocessableError):
    code = 'NOTE_REQUIRED'
    message = 'A note is required.'

class OfferExpired(ConflictError):
    code = 'OFFER_EXPIRED'
    message = 'This offer has expired.'

class OrderNotPayable(ConflictError):
    code = 'ORDER_NOT_PAYABLE'
    message = 'This order cannot be paid.'

class OtpInvalid(BadRequestError):
    code = 'OTP_INVALID'
    message = 'That code is not correct.'

class PayloadTooLarge(PayloadTooLargeError):
    code = 'PAYLOAD_TOO_LARGE'
    message = 'The request body is too large.'

class PaymentInProgress(ConflictError):
    code = 'PAYMENT_IN_PROGRESS'
    message = 'A payment for this order is being processed. Please wait a moment.'

class ProductNotFound(NotFoundError):
    code = 'PRODUCT_NOT_FOUND'
    message = 'Product not found.'

class ReferencedProductNotFound(UnprocessableError):
    code = 'PRODUCT_NOT_FOUND'
    message = 'Product does not exist.'

class RangeTooLarge(UnprocessableError):
    code = 'RANGE_TOO_LARGE'
    message = 'The range is too large. Choose a shorter one.'

class RateLimited(TooManyRequestsError):
    code = 'RATE_LIMITED'
    message = 'Too many requests. Please slow down.'

class Unauthorized(UnauthorizedError):
    code = 'UNAUTHORIZED'
    message = 'Authentication required.'

class ValidationFailed(UnprocessableError):
    code = 'VALIDATION_FAILED'
    message = 'The request is invalid.'

class WeakPassword(UnprocessableError):
    code = 'WEAK_PASSWORD'
    message = 'Choose a stronger password.'


class TokenExpired(UnauthorizedError):
    code = "TOKEN_EXPIRED"
    message = "Your access token has expired. Refresh it and try again."


class TokenInvalid(UnauthorizedError):
    code = "TOKEN_INVALID"
    message = "The access token is not valid. Sign in again."


class ForbiddenOrigin(ForbiddenError):
    code = "FORBIDDEN_ORIGIN"
    message = "This origin is not allowed to call the API."
