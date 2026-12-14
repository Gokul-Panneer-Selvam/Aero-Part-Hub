"""Errors of the inventory package. Raise these; `utils/exception_handlers.py` turns them into the response envelope."""
from __future__ import annotations

from utils.exceptions import ConflictError, NotFoundError, UnprocessableError


class IncomingClosed(ConflictError):
    code = 'INCOMING_CLOSED'
    message = 'This purchase was cancelled.'

class IncomingNotFound(NotFoundError):
    code = 'INCOMING_NOT_FOUND'
    message = 'Incoming purchase not found.'

class InvalidDate(UnprocessableError):
    code = 'INVALID_DATE'
    message = 'The expected arrival date cannot be in the past.'

class InvalidDelta(UnprocessableError):
    code = 'INVALID_DELTA'
    message = 'Enter a non-zero quantity change within the allowed size.'

class ProductAvailable(ConflictError):
    code = 'PRODUCT_AVAILABLE'
    message = 'This product is available now, so there is nothing to wait for.'

class StockUnavailable(ConflictError):
    code = 'STOCK_UNAVAILABLE'
    message = 'Some items no longer have enough stock.'

class WouldGoNegative(UnprocessableError):
    code = 'WOULD_GO_NEGATIVE'
