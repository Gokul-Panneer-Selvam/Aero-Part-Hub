"""Errors of the notification package. Raise these; `utils/exception_handlers.py` turns them into the response envelope."""
from __future__ import annotations

from utils.exceptions import BadRequestError, ConflictError, NotFoundError, UnprocessableError


class AudienceTooLarge(UnprocessableError):
    code = 'AUDIENCE_TOO_LARGE'

class BroadcastNotFound(NotFoundError):
    code = 'BROADCAST_NOT_FOUND'
    message = 'Broadcast not found.'

class ChannelNotConfigured(UnprocessableError):
    code = 'CHANNEL_NOT_CONFIGURED'

class EmptyAudience(UnprocessableError):
    code = 'EMPTY_AUDIENCE'
    message = 'Nobody in this audience can receive the message on the chosen channels.'

class InvalidIdempotencyKey(BadRequestError):
    code = 'INVALID_IDEMPOTENCY_KEY'
    message = 'Idempotency-Key must be 8-128 characters.'

class InvalidLink(UnprocessableError):
    code = 'INVALID_LINK'
    message = 'The link must point to the AeroPartHub storefront.'

class InvalidPushToken(UnprocessableError):
    code = 'INVALID_PUSH_TOKEN'
    message = 'That is not an Expo push token.'

class InvalidSchedule(UnprocessableError):
    code = 'INVALID_SCHEDULE'
    message = 'Schedule the broadcast for a time in the next 30 days.'

class LinkInvalid(BadRequestError):
    code = 'LINK_INVALID'
    message = 'This link or token is not valid.'

class NotCancellable(ConflictError):
    code = 'NOT_CANCELLABLE'

class NotFailed(ConflictError):
    code = 'NOT_FAILED'
    message = 'Only a failed notification can be retried.'

class NotificationNotFound(NotFoundError):
    code = 'NOTIFICATION_NOT_FOUND'
    message = 'Notification not found.'

class ProviderNotSupported(NotFoundError):
    code = 'PROVIDER_NOT_SUPPORTED'
    message = 'No adapter exists for this provider.'

class TitleRequired(UnprocessableError):
    code = 'TITLE_REQUIRED'
    message = 'Give the offer a title, or link a deal or coupon.'


class LinkExpired(ConflictError):
    code = "LINK_EXPIRED"
    message = "This unsubscribe link has expired. Change your preferences in your account instead."
