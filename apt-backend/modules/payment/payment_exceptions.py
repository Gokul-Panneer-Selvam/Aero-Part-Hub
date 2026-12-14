"""Errors of the payment package. Raise these; `utils/exception_handlers.py` turns them into the response envelope."""
from __future__ import annotations

from utils.exceptions import BadRequestError, NotFoundError, PaymentInProgress, UnprocessableError


class EventIdRequired(BadRequestError):
    code = 'EVENT_ID_REQUIRED'
    message = 'Missing event id.'

class NothingToPay(UnprocessableError):
    code = 'NOTHING_TO_PAY'
    message = 'This order has no amount to pay. Please contact support.'

class PaymentMismatch(BadRequestError):
    code = 'PAYMENT_MISMATCH'
    message = 'This payment does not belong to this order.'

class PaymentNotFound(NotFoundError):
    code = 'PAYMENT_NOT_FOUND'
    message = 'Payment not found.'

class PaymentSignatureInvalid(BadRequestError):
    code = 'PAYMENT_SIGNATURE_INVALID'
    message = 'The payment could not be verified.'

class PaymentWindowClosed(UnprocessableError):
    code = 'PAYMENT_WINDOW_CLOSED'
    message = 'The time to pay for this order has passed.'


CONSTRAINT_ERRORS = {"uq_payments_order_attempt": (PaymentInProgress, None)}
