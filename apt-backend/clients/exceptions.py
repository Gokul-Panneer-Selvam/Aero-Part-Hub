"""Errors of the clients package. Raise these; `utils/exception_handlers.py` turns them into the response envelope."""
from __future__ import annotations

from utils.exceptions import BadRequestError, NotFoundError, ServiceUnavailableError, UnauthorizedError, UnprocessableError, UpstreamError, UpstreamTimeoutError


class CarrierWebhookUnavailable(NotFoundError):
    code = 'CARRIER_WEBHOOK_UNAVAILABLE'
    message = 'No courier integration is configured.'

class InvalidShippingSettings(UnprocessableError):
    code = 'INVALID_SHIPPING_SETTINGS'
    message = 'The shipping settings are not valid.'

class SocialLoginUnavailable(ServiceUnavailableError):
    code = 'SOCIAL_LOGIN_UNAVAILABLE'
    message = 'Google sign-in is not configured.'

class SocialProviderTimeout(UpstreamTimeoutError):
    code = 'SOCIAL_PROVIDER_TIMEOUT'
    message = 'Google took too long to respond. Try again.'

class SocialProviderUnreachable(UpstreamError):
    code = 'SOCIAL_PROVIDER_UNREACHABLE'
    message = 'Could not reach Google. Try again.'

class SocialTokenInvalid(UnauthorizedError):
    code = 'SOCIAL_TOKEN_INVALID'
    message = 'Google sign-in failed. Try again.'

class PaymentProviderTimeout(UpstreamTimeoutError):
    code = 'PAYMENT_PROVIDER_TIMEOUT'
    message = 'The payment provider took too long to respond. Please try again.'

class PaymentProviderUnavailable(UpstreamError):
    code = 'PAYMENT_PROVIDER_UNAVAILABLE'
    message = 'The payment provider is unavailable. Please try again.'


class CarrierBookingUnavailable(UnprocessableError):
    code = "CARRIER_BOOKING_UNAVAILABLE"
    message = "No courier integration is configured, so the tracking number must be entered by hand."


class CarrierUnavailable(UpstreamError):
    code = 'CARRIER_UNAVAILABLE'
    message = 'The courier is unavailable. Please try again.'

class CarrierPayloadInvalid(BadRequestError):
    code = 'CARRIER_PAYLOAD_INVALID'
    message = 'The courier event body is not valid.'
