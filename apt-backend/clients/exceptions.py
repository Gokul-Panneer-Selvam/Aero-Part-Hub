"""Errors of the clients package. Raise these; `utils/exception_handlers.py` turns them into the response envelope."""
from __future__ import annotations

from utils.exceptions import BadRequestError, NotFoundError, ServiceUnavailableError, UnauthorizedError, UnprocessableError, UpstreamError, UpstreamTimeoutError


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


class AssistantProviderTimeout(UpstreamTimeoutError):
    code = "ASSISTANT_PROVIDER_TIMEOUT"
    message = "The product guide took too long to respond. Please try again."


class AssistantProviderUnavailable(UpstreamError):
    code = "ASSISTANT_PROVIDER_UNAVAILABLE"
    message = "The product guide is temporarily unavailable. Please try again."
